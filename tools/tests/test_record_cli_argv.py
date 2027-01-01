# test_record_cli_argv.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""The recorder is the evidence, so it gets checked before it is trusted."""

import contextlib
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "record_cli_argv",
    Path(__file__).resolve().parent.parent / "record_cli_argv.py")
_REC = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_REC)

@contextlib.contextmanager
def _installed_stubs():
    """Install the recorder's stubs and guarantee every one is undone.

    ``_install_stubs()`` patches four different things (subprocess.run/Popen,
    shutil.rmtree/copy2, Path.write_text/write_bytes). A test that only reloads
    the module it cares about leaves the rest patched on the class/module object
    for the remainder of the process -- ``importlib.reload`` cannot undo a
    ``Path.write_text`` patch at all, since every other module's already-bound
    reference to :class:`Path` keeps pointing at the same (patched) class. So
    everything is captured and put back here, in one place, regardless of which
    single stub the calling test means to exercise.
    """
    real_run = subprocess.run
    real_popen = subprocess.Popen
    real_rmtree = shutil.rmtree
    real_copy2 = shutil.copy2
    real_write_text = Path.write_text
    real_write_bytes = Path.write_bytes

    _REC._RECORDS.clear()
    _REC._install_stubs()
    try:
        yield _REC._RECORDS
    finally:
        subprocess.run = real_run
        subprocess.Popen = real_popen
        shutil.rmtree = real_rmtree
        shutil.copy2 = real_copy2
        Path.write_text = real_write_text
        Path.write_bytes = real_write_bytes


class RecordCLIArgvTest(unittest.TestCase):
    K_TEST_SIZE = "small"

    def _scratch(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Path(directory.name)

    def test_a_list_command_is_recorded_and_not_run(self):
        with _installed_stubs() as records:
            result = subprocess.run(["definitely-not-a-real-binary", "--flag"], cwd=".")
            self.assertEqual(result.returncode, 0)
            self.assertEqual(records, [
                {"kind": "run", "argv": ["definitely-not-a-real-binary", "--flag"],
                 "cwd": "."}])

    def test_rmtree_is_recorded_and_deletes_nothing(self):
        tmp_path = self._scratch()
        victim = tmp_path / "build"
        victim.mkdir()
        with _installed_stubs() as records:
            shutil.rmtree(victim)
            self.assertTrue(victim.is_dir(), "the stub must not delete anything")
            self.assertEqual(records[0]["kind"], "rmtree")

    def test_copy2_is_recorded_and_copies_nothing(self):
        tmp_path = self._scratch()
        # Stands in for the shutil.copy2 DLL deploy of sushiblas and sushiai; see tools/README.md.
        src = tmp_path / "source.dll"
        src.write_bytes(b"binary-payload")
        dst = tmp_path / "dest.dll"
        with _installed_stubs() as records:
            shutil.copy2(src, dst)
            self.assertFalse(dst.exists(), "the stub must not copy anything")
            self.assertEqual(records[0]["kind"], "copy")

    def test_write_text_is_recorded_and_writes_nothing(self):
        tmp_path = self._scratch()
        # Stands in for SushiRuntime's Path.write_text configure stamp; see tools/README.md.
        target = tmp_path / "stamp.txt"
        with _installed_stubs() as records:
            target.write_text("hello")
            self.assertFalse(target.exists(), "the stub must not write anything")
            self.assertEqual(records[0]["kind"], "write")

    def test_write_bytes_is_recorded_and_writes_nothing(self):
        tmp_path = self._scratch()
        target = tmp_path / "stamp.bin"
        with _installed_stubs() as records:
            target.write_bytes(b"hello")
            self.assertFalse(target.exists(), "the stub must not write anything")
            self.assertEqual(records[0]["kind"], "write")
