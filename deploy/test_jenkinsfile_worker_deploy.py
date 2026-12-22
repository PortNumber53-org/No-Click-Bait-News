#!/usr/bin/env python3
"""Checks for the Cloudflare Worker deploy shell in Jenkinsfile."""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

JENKINSFILE = Path(__file__).resolve().parent.parent / "Jenkinsfile"


class JenkinsfileWorkerDeployTests(unittest.TestCase):
    def setUp(self) -> None:
        text = JENKINSFILE.read_text(encoding="utf-8")
        marker = "sh label: 'Deploy Cloudflare Worker', script: '''"
        start = text.index(marker) + len(marker)
        end = text.index("'''", start)
        self.script = text[start:end]

    def test_worker_deploy_script_syntax(self) -> None:
        proc = subprocess.run(
            ["bash", "-n"],
            input=self.script,
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_worker_deploy_uses_var_for_backend_origin(self) -> None:
        self.assertIn(
            'npx wrangler deploy --var BACKEND_ORIGIN:"$BACKEND_ORIGIN"',
            self.script,
        )
        self.assertNotIn("wrangler secret bulk", self.script)
        self.assertNotIn('BACKEND_ORIGIN:s("BACKEND_ORIGIN")', self.script)


if __name__ == "__main__":
    unittest.main()
