#!/usr/bin/env python3
"""Regression tests for deploy/set-env-value.py."""

from __future__ import annotations

import importlib.util
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).with_name("set-env-value.py")
SPEC = importlib.util.spec_from_file_location("set_env_value", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SetEnvValueTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "backend.env"
        self.path.write_text("OTHER=keep\nSTRIPE=old\n", encoding="utf-8")
        os.chmod(self.path, 0o640)

    def run_script(self, stdin_text: str, key: str = "STRIPE") -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.path), key],
            input=stdin_text,
            text=True,
            capture_output=True,
        )

    def temp_leftovers(self) -> list[str]:
        return [
            item.name
            for item in Path(self.temporary.name).iterdir()
            if item.name.startswith(".backend.env.")
        ]

    def test_replaces_value_and_keeps_other_lines(self) -> None:
        proc = self.run_script("new-value\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertEqual(self.path.read_text(encoding="utf-8"), "OTHER=keep\nSTRIPE=new-value\n")

    def test_appends_missing_key_and_handles_no_trailing_newline(self) -> None:
        self.path.write_text("OTHER=keep", encoding="utf-8")
        proc = self.run_script("value with spaces=and$chars\n", key="NEW_KEY")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            self.path.read_text(encoding="utf-8"),
            "OTHER=keep\nNEW_KEY=value with spaces=and$chars\n",
        )

    def test_appends_to_empty_file(self) -> None:
        self.path.write_text("", encoding="utf-8")
        proc = self.run_script("value\n", key="EMPTY_FILE_KEY")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            self.path.read_text(encoding="utf-8"), "EMPTY_FILE_KEY=value\n"
        )

    def test_removes_duplicate_key_lines(self) -> None:
        self.path.write_text("STRIPE=one\nOTHER=keep\nSTRIPE=two\n", encoding="utf-8")
        proc = self.run_script("three\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            self.path.read_text(encoding="utf-8"), "STRIPE=three\nOTHER=keep\n"
        )

    def test_bad_keys_are_rejected(self) -> None:
        original = self.path.read_text(encoding="utf-8")
        for key in ["", " STRIPE", "STRIPE ", "BAD=KEY", "BAD KEY", "1BAD", "BAD\nKEY"]:
            with self.subTest(key=key):
                proc = self.run_script("value\n", key=key)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("invalid key", proc.stderr)
                self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_empty_values_are_rejected(self) -> None:
        original = self.path.read_text(encoding="utf-8")
        for value in ["", "\n", "   \n", "\t\n"]:
            with self.subTest(value=value):
                proc = self.run_script(value)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("value must not be empty", proc.stderr)
                self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_multiline_values_are_rejected(self) -> None:
        original = self.path.read_text(encoding="utf-8")
        for value in ["one\ntwo\n", "one\n\n", "one\r\ntwo\r\n"]:
            with self.subTest(value=value):
                proc = self.run_script(value)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("value must be one line", proc.stderr)
                self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_read_value_accepts_one_trailing_newline(self) -> None:
        self.assertEqual(MODULE.read_value(io.StringIO("value\n")), "value")
        self.assertEqual(MODULE.read_value(io.StringIO("value\r\n")), "value")

    def test_preserves_mode_and_owner(self) -> None:
        before = os.stat(self.path)
        proc = self.run_script("new\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        after = os.stat(self.path)
        self.assertEqual(stat.S_IMODE(after.st_mode), stat.S_IMODE(before.st_mode))
        self.assertEqual((after.st_uid, after.st_gid), (before.st_uid, before.st_gid))

    def test_chown_failure_has_clear_error_and_leaves_file(self) -> None:
        original = self.path.read_text(encoding="utf-8")
        before = os.stat(self.path)
        with mock.patch.object(
            MODULE.os, "chown", side_effect=PermissionError("operation not permitted")
        ):
            with self.assertRaises(MODULE.EnvFileError) as caught:
                MODULE.update_env_file(str(self.path), "STRIPE", "new")
        self.assertIn("cannot preserve owner", str(caught.exception))
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
        after = os.stat(self.path)
        self.assertEqual(
            (after.st_uid, after.st_gid, stat.S_IMODE(after.st_mode)),
            (before.st_uid, before.st_gid, stat.S_IMODE(before.st_mode)),
        )
        self.assertEqual(self.temp_leftovers(), [])

    def test_missing_directory_has_clear_error(self) -> None:
        missing = Path(self.temporary.name) / "missing" / "backend.env"
        with self.assertRaises(MODULE.EnvFileError) as caught:
            MODULE.update_env_file(str(missing), "KEY", "value")
        self.assertIn("cannot open directory", str(caught.exception))

    def test_missing_file_has_clear_error(self) -> None:
        missing = Path(self.temporary.name) / "missing.env"
        with self.assertRaises(MODULE.EnvFileError) as caught:
            MODULE.update_env_file(str(missing), "KEY", "value")
        self.assertIn("cannot read", str(caught.exception))

    def test_missing_file_cli_returns_error_status(self) -> None:
        self.path.unlink()
        proc = self.run_script("value\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("error: cannot read", proc.stderr)

    def test_create_temp_failure_leaves_file(self) -> None:
        original = self.path.read_text(encoding="utf-8")
        with mock.patch.object(
            MODULE.tempfile, "mkstemp", side_effect=PermissionError("denied")
        ):
            with self.assertRaises(MODULE.EnvFileError) as caught:
                MODULE.update_env_file(str(self.path), "STRIPE", "new")
        self.assertIn("cannot create temporary file", str(caught.exception))
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_mode_failure_cleans_temp_and_keeps_file(self) -> None:
        original = self.path.read_text(encoding="utf-8")
        with mock.patch.object(
            MODULE.os, "chmod", side_effect=PermissionError("denied")
        ):
            with self.assertRaises(MODULE.EnvFileError) as caught:
                MODULE.update_env_file(str(self.path), "STRIPE", "new")
        self.assertIn("cannot preserve mode", str(caught.exception))
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
        self.assertEqual(self.temp_leftovers(), [])

    def test_replace_failure_cleans_temp_and_keeps_file(self) -> None:
        original = self.path.read_text(encoding="utf-8")
        with mock.patch.object(
            MODULE.os, "replace", side_effect=PermissionError("denied")
        ):
            with self.assertRaises(MODULE.EnvFileError) as caught:
                MODULE.update_env_file(str(self.path), "STRIPE", "new")
        self.assertIn("cannot replace", str(caught.exception))
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
        self.assertEqual(self.temp_leftovers(), [])

    def test_unlink_failure_does_not_hide_replace_error(self) -> None:
        with mock.patch.object(
            MODULE.os, "replace", side_effect=PermissionError("denied")
        ), mock.patch.object(
            MODULE.os, "unlink", side_effect=OSError("cannot unlink")
        ):
            with self.assertRaises(MODULE.EnvFileError) as caught:
                MODULE.update_env_file(str(self.path), "STRIPE", "new")
        self.assertIn("cannot replace", str(caught.exception))
        for leftover in self.temp_leftovers():
            (Path(self.temporary.name) / leftover).unlink()

    def test_directory_sync_failure_has_clear_error(self) -> None:
        calls = {"count": 0}
        real_fsync = MODULE.os.fsync

        def fsync_side_effect(fd: int) -> None:
            calls["count"] += 1
            if calls["count"] == 2:
                raise PermissionError("sync denied")
            real_fsync(fd)

        with mock.patch.object(MODULE.os, "fsync", side_effect=fsync_side_effect):
            with self.assertRaises(MODULE.EnvFileError) as caught:
                MODULE.update_env_file(str(self.path), "STRIPE", "new")
        self.assertIn("cannot sync directory", str(caught.exception))
        self.assertEqual(self.temp_leftovers(), [])

    def test_usage_requires_two_arguments(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.path)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("usage:", proc.stderr)


if __name__ == "__main__":
    unittest.main()
