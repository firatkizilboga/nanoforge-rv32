"""Inspect actual reference ELF files and flat application ROMFS images."""

import hashlib
from pathlib import Path
import struct

from elftools.elf.elffile import ELFFile


def elf_report(path):
    path = Path(path)
    with path.open("rb") as stream:
        elf = ELFFile(stream)
        if elf.elfclass != 32 or not elf.little_endian or elf["e_machine"] != "EM_RISCV":
            raise ValueError(f"Not a little-endian RV32 ELF: {path}")
        if int(elf["e_flags"]) & 0x6:
            raise ValueError(f"Unexpected floating-point ABI: {path}")
        segments = [dict(virtual_address=int(segment["p_vaddr"]),
                         load_address=int(segment["p_paddr"]),
                         file_bytes=int(segment["p_filesz"]),
                         memory_bytes=int(segment["p_memsz"]),
                         flags=int(segment["p_flags"]))
                    for segment in elf.iter_segments() if segment["p_type"] == "PT_LOAD"]
        report = {"entry": int(elf["e_entry"]),
                  "rvc": bool(int(elf["e_flags"]) & 1),
                  "load_segments": segments,
                  "segment_memory_bytes": sum(segment["memory_bytes"] for segment in segments)}
    content = path.read_bytes()
    return dict(report, file_bytes=len(content), sha256=hashlib.sha256(content).hexdigest())


def romfs_files(content):
    """Read a flat genromfs image; reject corrupt bounds, cycles and nested files.

    This checks packaging, not the target's filesystem driver or ELF loader.
    """
    if len(content) < 32 or content[:8] != b"-rom1fs-":
        raise ValueError("Invalid ROMFS magic/header")
    size = struct.unpack_from(">I", content, 8)[0]
    if size < 32 or size > len(content):
        raise ValueError("ROMFS declared size exceeds available data")
    check_length = min(512, size)
    if check_length % 4 or sum(struct.unpack(f">{check_length // 4}I", content[:check_length])) & 0xffffffff:
        raise ValueError("Invalid ROMFS superblock checksum")
    volume_end = content.find(b"\0", 16, size)
    if volume_end < 0:
        raise ValueError("Unterminated ROMFS volume name")
    root = (volume_end + 16) & ~15
    if root + 16 > size:
        raise ValueError("Missing ROMFS root")
    root_flags, root_child = struct.unpack_from(">II", content, root)
    if root_flags & 7 != 1:
        raise ValueError("ROMFS root is not a directory")
    offset = root_child
    seen = set()
    files = {}
    while offset:
        if offset in seen or offset % 16 or offset + 16 > size:
            raise ValueError("Invalid/cyclic ROMFS entry")
        seen.add(offset)
        flags, _, length, _ = struct.unpack_from(">IIII", content, offset)
        name_end = content.find(b"\0", offset + 16, size)
        if name_end < 0:
            raise ValueError("Unterminated ROMFS entry name")
        name = content[offset + 16:name_end].decode("utf-8")
        data_start = (name_end + 16) & ~15
        if name not in (".", ".."):
            if flags & 7 != 2 or "/" in name or not name or name in files:
                raise ValueError("Expected unique flat ROMFS regular files")
            if data_start + length > size:
                raise ValueError("ROMFS file exceeds image bounds")
            files[name] = {"content": content[data_start:data_start + length],
                           "executable": bool(flags & 8)}
        offset = flags & ~15
    return files


def verify_romfs(image, directory):
    image = Path(image)
    content = image.read_bytes()
    files = romfs_files(content)
    source = {path.name: path for path in Path(directory).iterdir() if path.is_file()}
    if set(files) != set(source):
        raise ValueError("ROMFS file list differs from application directory")
    for name, path in source.items():
        if files[name]["content"] != path.read_bytes():
            raise ValueError(f"ROMFS contents differ for {name}")
    for name in ("init", "hello"):
        if name not in files or not files[name]["executable"]:
            raise ValueError(f"Missing/non-executable required application: {name}")
    return {"file_bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
            "files": {name: {"bytes": len(entry["content"]), "executable": entry["executable"]}
                      for name, entry in sorted(files.items())}}
