"""Patch application is idempotent and preserves conflicting local edits."""

from pathlib import Path
import tempfile
import unittest

from tools.apply_patches import apply_patch


class PatchSetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="chip-patch-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "example.txt"
        self.source.write_text("before\n")
        self.patch = self.root / "fix.patch"
        self.patch.write_text("diff --git a/example.txt b/example.txt\n"
                              "--- a/example.txt\n+++ b/example.txt\n"
                              "@@ -1 +1 @@\n-before\n+after\n")

    def test_check_does_not_change_source(self):
        self.assertEqual(apply_patch(self.root, self.patch, True), "applicable")
        self.assertEqual(self.source.read_text(), "before\n")

    def test_apply_twice_is_safe(self):
        self.assertEqual(apply_patch(self.root, self.patch), "applied")
        self.assertEqual(apply_patch(self.root, self.patch), "already applied")
        self.assertEqual(self.source.read_text(), "after\n")

    def test_conflicting_local_edit_is_preserved(self):
        self.source.write_text("user change\n")
        with self.assertRaisesRegex(RuntimeError, "preserving files"):
            apply_patch(self.root, self.patch)
        self.assertEqual(self.source.read_text(), "user change\n")

    def test_exported_sources_under_project_git_are_not_skipped(self):
        # git apply otherwise exits successfully while skipping all paths in
        # a non-repository source export nested inside another repository.
        build = Path(__file__).resolve().parents[1] / "build"
        build.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="patch-export-", dir=build) as temporary:
            exported = Path(temporary)
            source = exported / "example.txt"
            source.write_text("before\n")
            self.assertEqual(apply_patch(exported, self.patch), "applied")
            self.assertEqual(source.read_text(), "after\n")
            self.assertEqual(apply_patch(exported, self.patch), "already applied")
