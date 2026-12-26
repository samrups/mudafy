import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from mudafy.analysis import components, diagnose, reach
from mudafy.cli import main
from mudafy.diagnosis import correlate
from mudafy.economics import blocked_time
from mudafy.git_evidence import churn
from mudafy.lean import diagnose_source
from mudafy.source import scan_repository


class Tests(unittest.TestCase):
    def fixture(self, files):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name, body in files.items():
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body, encoding="utf-8")
        return root

    def test_native_unused_private_function(self):
        root = self.fixture({"app.py": "def main():\n    return _used()\n\ndef _used():\n    return 1\n\ndef _unused():\n    return 2\n\ndef public():\n    return 3\n"})
        snapshot = scan_repository(root)
        findings, _ = diagnose_source(snapshot)
        subjects = [snapshot.graph.nodes[f.subject[0]].label for f in findings if f.detector == "MUDA-002"]
        self.assertEqual(subjects, ["_unused"])

    def test_configuration_string_and_decorators_protect(self):
        root = self.fixture({"app.py": 'def _configured():\n    return 1\n\nname = "_configured"\n\n@register\ndef _plugin():\n    return 2\n'})
        fs, _ = diagnose_source(scan_repository(root))
        self.assertFalse(any(f.detector == "MUDA-002" for f in fs))

    def test_dynamic_lookup_blocks_negative_usage(self):
        root = self.fixture({"app.py":"def _hidden():\n    return 1\n\nfunc = globals()[key]\n"})
        fs, missing = diagnose_source(scan_repository(root))
        self.assertIn("MUDA-002", missing)
        self.assertFalse(any(f.detector == "MUDA-002" for f in fs))

    def test_incomplete_parse_blocks_negative_usage(self):
        root = self.fixture({"good.py":"def _hidden():\n    return 1\n","bad.py":"def broken(:"})
        scan = scan_repository(root)
        self.assertEqual(scan.inventory["python_parsed"], 1)
        self.assertEqual(scan.inventory["errors"][0]["file"], "bad.py")
        fs, missing = diagnose_source(scan)
        self.assertIn("MUDA-002", missing)
        self.assertFalse(any(f.detector == "MUDA-002" for f in fs))

    def test_unsupported_sources_disclosed(self):
        root = self.fixture({"app.py":"def _hidden():\n    return 1\n","src/Foo.cs":"class Foo {}"})
        scan = scan_repository(root)
        self.assertEqual(scan.inventory["unsupported_source_counts"], {".cs":1})
        fs, missing = diagnose_source(scan)
        self.assertIn("MUDA-002", missing)

    def test_unsupported_only_no_findings(self):
        root = self.fixture({"Foo.cs":"class Foo {}"})
        scan = scan_repository(root)
        fs, missing = diagnose_source(scan)
        self.assertFalse(fs)
        self.assertIn("MURI-004", missing)
        self.assertEqual(scan.inventory["python_parsed"], 0)

    def test_duplicate_ast(self):
        root = self.fixture({"a.py": "def one(x):\n    y=x+1\n    z=y*2\n    return z\n",
                             "b.py": "def two(x):\n    y=x+1\n    z=y*2\n    return z\n",
                             "c.py": "def three(x):\n    y=x+2\n    z=y*2\n    return z\n"})
        fs, _ = diagnose_source(scan_repository(root))
        duplicate = [f for f in fs if f.detector == "MUDA-003"]
        self.assertEqual(len(duplicate), 1)
        self.assertEqual(len(duplicate[0].subject), 2)

    def test_complexity_counts(self):
        root = self.fixture({"app.py":"def f(x):\n    if x and x>1:\n        for y in x:\n            if y:\n                return y\n    return 0\n"})
        scan = scan_repository(root)
        self.assertEqual(scan.functions[0].branch_score, 5)
        fs, _ = diagnose_source(scan, complexity_threshold=5)
        self.assertTrue(any(f.detector == "MURI-004" for f in fs))

    def test_native_import_cycles(self):
        root = self.fixture({"src/pkg/__init__.py":"", "src/pkg/a.py":"from . import b\n",
                             "src/pkg/b.py":"from . import a\n"})
        scan = scan_repository(root)
        fs, _ = diagnose(scan.graph, fan_threshold=2)
        cycles = [f.subject for f in fs if f.detector == "MURI-003"]
        self.assertIn(("module:src/pkg/a.py","module:src/pkg/b.py"), cycles)

    def test_ambiguous_module_names_not_guessed(self):
        root = self.fixture({"a.py":"pass\n","src/a.py":"pass\n","b.py":"import a\n"})
        scan = scan_repository(root)
        self.assertIn("a", scan.inventory["ambiguous_modules"])
        self.assertFalse(any(e.relation == "imports" for e in scan.graph.edges))

    def test_mura_module_cohorts(self):
        root = self.fixture({"a.py":"def a():\n    return 0\n",
                             "b.py":"def b():\n    return 0\n",
                             "c.py":"def c():\n    return 0\n",
                             "d.py":"def big(x):\n" + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(12))})
        snapshot = scan_repository(root)
        fs, _ = diagnose_source(snapshot)
        self.assertTrue(any(f.detector == "MURA-002" for f in fs))

    def test_symlink_not_scanned(self):
        root = self.fixture({"app.py":"pass\n"})
        outside = self.fixture({"secret.py":"pass\n"})
        try:
            (root/"link.py").symlink_to(outside/"secret.py")
            (root/"linked").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        snapshot = scan_repository(root)
        self.assertEqual(snapshot.inventory["python_parsed"], 1)
        self.assertEqual(snapshot.inventory["skipped"][0]["file"], "link.py")

    def test_deep_graph(self):
        a = {str(n): {str(n+1)} if n < 4999 else set() for n in range(5000)}
        self.assertEqual(len(list(components(a))), 5000)
        self.assertEqual(len(reach(a, {"0"})), 5000)

    def test_skips_generated_environment(self):
        root = self.fixture({"app.py":"pass\n",".venv/fake.py":"raise RuntimeError()\n",
                             "node_modules/fake.py":"pass\n","dist/fake.py":"pass\n"})
        scan = scan_repository(root)
        self.assertEqual([i["path"] for i in scan.inventory["python_files"]], ["app.py"])

    def test_size_limit(self):
        root = self.fixture({"app.py":"# bigger than the limit\n"})
        scan = scan_repository(root, max_file_bytes=3)
        self.assertEqual(scan.inventory["skipped"], [{"file":"app.py","reason":"file size limit"}])

    def test_no_execution(self):
        root = self.fixture({"app.py": "raise RuntimeError('must not execute')\n"})
        self.assertEqual(scan_repository(root).inventory["python_parsed"], 1)

    def test_source_hash_changes(self):
        root = self.fixture({"app.py":"pass\n"})
        first = scan_repository(root).digest
        (root/"app.py").write_text("x=1\n")
        self.assertNotEqual(first, scan_repository(root).digest)

    def test_cost(self):
        result = blocked_time(10, 15, 3, 22, 1500, "INR")
        self.assertEqual(result["person_hours"], 165)
        self.assertEqual(result["estimated_capacity_cost"], 247500)
        with self.assertRaises(ValueError):
            blocked_time(math.nan, 1, 1, 1, 1, "INR")

    def test_correlations_not_causality(self):
        root = self.fixture({"a.py":"import b\n","b.py":"import a\n"})
        g = scan_repository(root).graph
        fs, _ = diagnose(g, fan_threshold=1)
        result = correlate(g, fs, {"changed_files":{"a.py":3}})
        self.assertTrue(result)
        self.assertEqual(result[0]["causality"], "unestablished")

    @unittest.skipUnless(shutil.which("git"), "git required")
    def test_git_history(self):
        root = self.fixture({})
        def git(*args):
            return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
        git("init")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.invalid")
        path = root / "source file.py"
        for value in ("x=1", "x=2"):
            path.write_text(value)
            git("add", ".")
            git("commit", "-m", "fixture")
        result = churn(root, 2)
        self.assertEqual(result["commit_count"], 2)
        self.assertEqual(result["changed_files"], {"source file.py":2})

    def test_cli_output_and_stable_input(self):
        root = self.fixture({"a.py":"def _unused():\n    return 1\n"})
        before = (root/"a.py").read_bytes()
        with tempfile.TemporaryDirectory() as td:
            args = ["scan",str(root),"--out",td,"--fan-threshold","2"]
            self.assertEqual(main(args),0)
            p = Path(td,"findings.json")
            first = p.read_bytes()
            self.assertEqual(main(args),0)
            self.assertEqual(first,p.read_bytes())
            self.assertTrue(Path(td,"LEAN_REPORT.md").exists())
            self.assertTrue(Path(td,"evidence.json").exists())
            self.assertEqual(json.loads(first)["schema_version"], "2.0")
            self.assertEqual((root/"a.py").read_bytes(),before)

if __name__ == "__main__":
    unittest.main()
