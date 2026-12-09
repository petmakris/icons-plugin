"""Runs the picker page's tests (`icons_page.test.mjs`) under pytest; skips without node.

They hold the page to the worker's real items (`contract/samples/worker-status.json` and `worker-stats.json`), so a
field the worker renames, or one the page starts reading, fails the suite and the pre-push hook."""
import os
import shutil
import subprocess

import pytest

SUITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons_page.test.mjs")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_page_tests_pass_under_node():
    proc = subprocess.run(["node", "--test", SUITE], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout[-4000:] + proc.stderr[-2000:]
