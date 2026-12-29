"""Ishga tushirish: python3 -m unittest discover -s .claude/hooks"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent


def run(script, tool, **tool_input):
    return subprocess.run(
        [sys.executable, HERE / script], text=True, capture_output=True,
        input=json.dumps({"tool_name": tool, "tool_input": tool_input}))


class GuardSecrets(unittest.TestCase):
    def denied(self, tool, **kw):
        done = run("guard_secrets.py", tool, **kw)
        self.assertEqual(done.returncode, 0, done.stderr)
        return '"deny"' in done.stdout

    def test_blocks_secret_files(self):
        for path in ("/x/.env", "/x/.env.local", "/x/agent/me.session",
                     "/x/.tgcloud/credentials", "/x/projects.toml"):
            self.assertTrue(self.denied("Read", file_path=path), path)

    def test_allows_examples_and_code(self):
        for path in ("/x/.env.example", "/x/projects.example.toml", "/x/agent/session.py"):
            self.assertFalse(self.denied("Write", file_path=path), path)

    def test_bash(self):
        for command in ("cat .env", "cp a.session /tmp", "git add -f .", "grep X <.env"):
            self.assertTrue(self.denied("Bash", command=command), command)
        for command in ("git add docs", "cp .env.example x", "npx tgcloud push", "git add -A"):
            self.assertFalse(self.denied("Bash", command=command), command)


class CheckServerless(unittest.TestCase):
    def check(self, rel, source):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source)
            return run("check_serverless.py", "Write", file_path=str(path))

    def test_good_module(self):
        done = self.check("tgcloud/tasks/a.js",
                          "import { db } from 'sdk';\nimport { eq } from 'sdk/db';\n"
                          "// import x from 'zod'\nimport { t } from '../schema.js';\n")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_bad_modules(self):
        for source, word in (("import { z } from 'zod';", "npm"),
                             ("import { t } from '../schema';", ".js"),
                             ("import c from '../../x.js';", "tashqariga"),
                             ("setTimeout(() => 1, 5);", "setTimeout"),
                             ("a.references(() => b.id)", "foreign")):
            done = self.check("tgcloud/tasks/a.js", source)
            self.assertEqual(done.returncode, 2, source)
            self.assertIn(word, done.stderr)

    def test_wrong_place_and_other_files(self):
        self.assertEqual(self.check("tgcloud/helpers/a.js", "").returncode, 2)
        self.assertEqual(self.check("app/src/a.js", "import 'react'").returncode, 0)


if __name__ == "__main__":
    unittest.main()
