# Reference NuttX and OpenSBI builds

These builds measure upstream software and validate the compiler. They do not
produce a Nano-ready boot package and must not be loaded onto the Nano as-is.

## Commands

From the project root:

```sh
source tools/activate.sh
python3 tools/build_reference.py --component opensbi
python3 tools/build_reference.py --component nuttx
```

The helper uses the existing `os/nuttx` working directory, refuses a different
board/kernel configuration, and never cleans it automatically. It configures
`arty_a7:knsh` for macOS if no configuration exists. Do not run another NuttX
configure/build command concurrently against that same directory. Existing
configuration changes are retained, so this is not yet a clean-build proof.

Logs, copied firmware and size/ISA reports are stored in `build/reference/`.
The NuttX configuration snapshot is saved there as `nuttx.config`, including
when later source preflight/build steps fail. No FPGA programming is performed.

## Verified on 2026-10-21

- The resolved reference configuration selects RV32, M/A/C, supervisor mode,
  Sv32 support and the NuttX kernel/application build.
- OpenSBI jump firmware compiled and linked with xPack GCC 14.2.0, using
  `rv32ima_zicsr_zifencei` and ILP32. The binary is 53,640 bytes.
- ELF sections total 51,008 bytes text, 392 bytes data and 1,744 bytes BSS,
  excluding section gaps/padding and dynamically reserved hart stacks.
- `_fw_end - _fw_start` is 61,440 bytes; this upstream platform adds eight
  8,192-byte hart stack/scratch regions after that. Its firmware reservation
  is therefore 126,976 bytes, not merely the raw binary's size.
- The unchanged reference still starts at `0x40f00000`, advertises eight harts,
  and assumes the old UART mapping. These are NOT our Nano settings.
- The linker warns about a firmware LOAD segment with RWX permissions; retain
  and review that warning as part of the actual platform/security work.
- NuttX configuration succeeds; kernel compilation is not complete because its
  required DTC/libfdt source checkout has not been downloaded.

## Missing source dependency

NuttX selects DTC/libfdt 1.7.0. The source lock now pins its upstream tag's commit
`039a99414e778332d8f9c04cbd3072e1dcc62798`, verified from the
[upstream tag](https://github.com/dgibson/dtc/releases/tag/v1.7.0).
It is installed at `os/nuttx/libs/libc/fdt/dtc`, after the NuttX checkout itself.
NuttX's existing Makefile recognizes a real Git checkout there and does not
redownload the archive on each build.

Run in a regular terminal with GitHub access:

```sh
python3 tools/setup_environment.py --sources-only
```

Then rerun the NuttX reference build. The session's shell still cannot resolve
GitHub or Maven hosts. Metadata reads through the connected GitHub service
work separately; they do not enable build-tool network access. sbt dependency
resolution for the intended RV32IMAC CPU remains a separate blocker.

## Host integration fixes

`tools/compat/kconfig-tweak` supplies only the boolean enable/disable operations
used by NuttX's host-selection script. Unsupported operations fail. It is last
on the activated PATH so an existing full implementation takes priority.
Kconfiglib then resolves the complete configuration with `make olddefconfig`.

The helper passes `KCONFIG_WARNING=` to configuration commands because this
sandbox denies the upstream Bash warning filter's `/dev/fd` process-substitution
access. Warnings are still retained in the log, not discarded. Review them.

For OpenSBI, an explicit absolute `build_dir` avoids its macOS default of
calling unavailable `greadlink`. Do not use `O=` without resolving that tool:
the pinned Makefile can otherwise derive an empty build directory.

Unit checks:

```sh
python3 -m unittest discover -s tests -v
```

Next: complete the NuttX reference kernel/application build, measure ROMFS,
then choose and validate the 8 MiB Nano memory layout before board-specific
linker or boot-address changes.
