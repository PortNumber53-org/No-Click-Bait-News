#!/usr/bin/env python3
"""Checks for the backend deploy shell in Jenkinsfile."""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

JENKINSFILE = Path(__file__).resolve().parent.parent / "Jenkinsfile"


class JenkinsfileDeployTests(unittest.TestCase):
    def setUp(self) -> None:
        text = JENKINSFILE.read_text(encoding="utf-8")
        marker = "sh label: 'Upload & install', script: '''"
        start = text.index(marker) + len(marker)
        end = text.index("'''", start)
        self.script = text[start:end]

    def test_deploy_script_syntax(self) -> None:
        proc = subprocess.run(
            ["bash", "-n"],
            input=self.script,
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_remote_block_uses_quoted_heredoc_and_quotes_env_path(self) -> None:
        self.assertIn("<<'REMOTE_EOF'", self.script)
        self.assertIn('if [ "$healthy" != true ]; then', self.script)
        self.assertIn('test -r "$RUNTIME_ENV_FILE"', self.script)
        self.assertIn('source "$RUNTIME_ENV_FILE"', self.script)
        self.assertNotIn('\\"\\$healthy\\"', self.script)

    def test_deploy_options_serialize_master_builds(self) -> None:
        text = JENKINSFILE.read_text(encoding="utf-8")
        self.assertIn("disableConcurrentBuilds()", text)
        for stage_name in ("Deploy & Migrate (amd64 \u2192 web1)", "Deploy Worker (Cloudflare)"):
            marker = f"stage('{stage_name}') {{"
            start = text.index(marker)
            next_stage = text.find("\n    stage(", start + len(marker))
            block = text[start : next_stage if next_stage != -1 else len(text)]
            self.assertIn("when { branch 'master' }", block, stage_name)

    def test_remote_temp_path_is_unique_per_build_and_cleaned_up(self) -> None:
        self.assertIn(
            "ssh -o LogLevel=ERROR \"grimlock@$TARGET_HOST\" 'mktemp -d /tmp/ncbnews-deploy.XXXXXX'",
            self.script,
        )
        self.assertIn("/tmp/ncbnews-deploy." + "[A-Za-z0-9]" * 6 + ") ;;", self.script)
        self.assertIn('echo "Unexpected remote temp path: $REMOTE_TMP" >&2', self.script)

    def test_remote_temp_path_validation_rejects_bad_values(self) -> None:
        start = self.script.index('case "$REMOTE_TMP" in')
        end = self.script.index("esac", start) + len("esac")
        check = self.script[start:end]
        valid = "/tmp/ncbnews-deploy.Ab12Cd"
        proc = subprocess.run(
            ["sh", "-c", f'REMOTE_TMP="$1"\n{check}\nprintf %s "$REMOTE_TMP"', "sh", valid],
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, valid)
        for bad in (
            "/tmp/ncbnews-deploy.Ab12Cd extra",
            "/tmp/ncbnews-deploy.Ab12Cd\nWelcome",
            "/tmp/ncbnews-deploy.foo'bar",
            "",
        ):
            proc = subprocess.run(
                ["sh", "-c", f'REMOTE_TMP="$1"\n{check}', "sh", bad],
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(proc.returncode, 0, repr(bad))
        self.assertIn("trap cleanup_remote_tmp EXIT", self.script)
        self.assertIn("trap 'rm -rf \"$REMOTE_TMP\"' EXIT", self.script)
        self.assertNotIn(":/tmp/api-ncbnews-backend", self.script)
        self.assertNotIn('mv /tmp/api-ncbnews-backend', self.script)
        self.assertNotIn('chmod 0755 /tmp/api-ncbnews-backend', self.script)
        self.assertNotIn("/tmp/ncbnews-news-crawler.cron", self.script)
        self.assertNotIn("/tmp/run-news-crawler.sh", self.script)

    def test_secret_sync_cleans_up_on_failure(self) -> None:
        line = next(
            line
            for line in self.script.splitlines()
            if "ncbnews-set-env-value.py" in line and line.lstrip().startswith("printf ")
        )
        self.assertIn("printf '%s\\n' \"$STRIPE_WEBHOOK_SECRET_THIN\"", line)
        self.assertIn("trap 'rm -f $REMOTE_TMP/ncbnews-set-env-value.py' 0", line)
        self.assertIn("sudo python3 $REMOTE_TMP/ncbnews-set-env-value.py", line)
        self.assertNotIn("&& rm -f", line)

    def test_quality_gates_run_deploy_tests(self) -> None:
        text = JENKINSFILE.read_text(encoding="utf-8")
        self.assertIn("python3 -m unittest discover -s deploy -v", text)


if __name__ == "__main__":
    unittest.main()
