"""Local acceptance tests. No live user data or network access."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest
import sys

APP = Path(__file__).parent / "skills" / "wisdom-tree" / "tree.py"

class PublicTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = work.name

    def cmd(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-I", "-B", str(APP), *map(str, args)],
            env=dict(os.environ, CEVITA_TREE_HOME=self.root), capture_output=True)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)
        return json.loads(proc.stdout) if ok else None

    def save(self, text):
        return self.cmd("save","demo","unit",text,"--source","review","--branch",10)["revision"]

    def test_correction(self):
        r = self.save("Check currency")
        self.assertEqual(r, self.save("Check currency"))
        self.cmd("verify","demo","unit",r,"pass","sample checked")
        self.assertEqual(self.cmd("plan","demo")["unresolved"],0)
        n = self.save("Check unit and currency")
        self.assertNotEqual(n,r)
        self.cmd("verify","demo","unit",r,"pass","stale",ok=False)
        row = self.cmd("plan","demo")["checks"][0]
        self.assertEqual((row["status"],row["evidence"]),("pending",""))
        self.cmd("verify","demo","unit",n,"fail","missing unit")
        self.assertEqual(self.cmd("plan","demo")["unresolved"],1)

    def test_scope_and_removal(self):
        r = self.save("Only one project")
        self.assertFalse(self.cmd("plan","other")["checks"])
        self.cmd("forget","demo","unit",r)
        self.assertFalse(self.cmd("plan","demo")["checks"])
        self.assertGreater(self.save("New rule"),r)

    def test_source_and_private_input(self):
        self.cmd("save","demo","x","no source",ok=False)
        self.cmd("save","demo","x","token=example","--source","test",ok=False)
        self.cmd("save","demo","x","quoted price","--source","review","--branch",3)
        self.assertEqual(self.cmd("plan","demo","--role","sales")["notes"][0]["source"],"review")

    def test_counts_only(self):
        self.save("unique private sample 71654")
        page = Path(self.cmd("tree","demo")["snapshot"]).read_text(encoding="utf-8")
        self.assertNotIn("unique private sample",page)
        self.assertIn("[0, 1, 0, 0]",page)

if __name__ == "__main__":
    unittest.main()
