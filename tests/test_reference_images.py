"""Read back real upstream genromfs output, including negative cases."""

from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.reference_images import romfs_files, verify_romfs


GENROMFS = Path(__file__).resolve().parents[1] / "toolchains/host/bin/genromfs"


@unittest.skipUnless(GENROMFS.is_file(), "Run tools/setup_romfs.py first")
class RomfsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.binaries = self.root / "apps"
        self.binaries.mkdir()
        for name in ("init", "hello"):
            path = self.binaries / name
            path.write_bytes(b"sample executable payload: " + name.encode())
            path.chmod(0o755)
        self.image = self.root / "romfs.img"
        subprocess.run([str(GENROMFS), "-f", str(self.image), "-d", str(self.binaries),
                        "-V", "TestVolume"], check=True)

    def test_round_trip_contents_and_execute_bit(self):
        report = verify_romfs(self.image, self.binaries)
        self.assertEqual(set(report["files"]), {"init", "hello"})
        self.assertTrue(report["files"]["init"]["executable"])

    def test_corrupt_checksum_is_rejected(self):
        content = bytearray(self.image.read_bytes())
        content[12] ^= 1
        with self.assertRaisesRegex(ValueError, "checksum"):
            romfs_files(bytes(content))

    def test_truncated_image_is_rejected(self):
        with self.assertRaises(ValueError):
            romfs_files(self.image.read_bytes()[:64])

    def test_changed_application_is_rejected(self):
        (self.binaries / "hello").write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "contents differ"):
            verify_romfs(self.image, self.binaries)

    def test_non_executable_python_asset_is_supported(self):
        (self.binaries / "hello.py").write_text('print("hello")\n')
        (self.binaries / "hello.py").chmod(0o644)
        subprocess.run([str(GENROMFS), "-f", str(self.image), "-d", str(self.binaries),
                        "-V", "TestVolume"], check=True)
        report = verify_romfs(self.image, self.binaries)
        self.assertFalse(report["files"]["hello.py"]["executable"])


if __name__ == "__main__":
    unittest.main()
