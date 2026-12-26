import json
import math
from pathlib import Path
import tempfile
import unittest
from mudafy.graphify import load_graph
from mudafy.analysis import diagnose, components, reach
from mudafy.model import Graph, Node, Edge
from mudafy.economics import blocked_time
from mudafy.cli import main
from mudafy.diagnosis import correlate
from mudafy.git_evidence import churn
import subprocess
import shutil

def fixture(directed=True):
    nodes = {n: Node(n, n, "src.py", kind="function") for n in ("root", "live", "unused", "runtime", "a", "b", "c")}
    nodes["public"] = Node("public", "public", "api.py", kind="function", protected=True)
    edges = [Edge("root", "live", "calls", "EXTRACTED", directed=directed),
             Edge("a", "b", "calls", "EXTRACTED", directed=directed),
             Edge("b", "a", "calls", "EXTRACTED", directed=directed),
             Edge("root", "runtime", "calls", "INFERRED", directed=directed),
             Edge("root", "c", "calls", "EXTRACTED", directed=directed)]
    return Graph(nodes, edges, "fixture", roots={"root"})

class Tests(unittest.TestCase):
    def test_reachability_conservative(self):
        fs, _ = diagnose(fixture(), fan_threshold=2)
        subjects = {n for f in fs if f.detector == "MUDA-001" for n in f.subject}
        self.assertIn("unused", subjects)
        self.assertNotIn("live", subjects)
        self.assertNotIn("runtime", subjects)
        self.assertNotIn("public", subjects)
        self.assertTrue(all(f.status == "hypothesis" and f.action == "investigate" for f in fs))

    def test_uncertain_dispatch_protects_transitive_callees(self):
        g = fixture()
        g.edges.append(Edge("runtime", "unused", "calls", "EXTRACTED", directed=True))
        fs, _ = diagnose(g)
        self.assertFalse(any(f.detector == "MUDA-001" and "unused" in f.subject for f in fs))

    def test_cycles(self):
        fs, _ = diagnose(fixture(), fan_threshold=2)
        self.assertIn(("a", "b"), [f.subject for f in fs if f.detector == "MURI-003"])

    def test_no_direction(self):
        fs, missing = diagnose(fixture(False))
        self.assertEqual(fs, [])
        self.assertIn("MUDA-001", missing)
        self.assertIn("MURI-003", missing)

    def test_no_roots(self):
        g = fixture()
        g.roots.clear()
        fs, missing = diagnose(g)
        self.assertIn("MUDA-001", missing)
        self.assertFalse(any(f.principle == "muda" for f in fs))

    def test_no_calls(self):
        g = fixture()
        g.edges = [Edge("root", "live", "imports", "EXTRACTED", directed=True)]
        fs, missing = diagnose(g)
        self.assertIn("MUDA-001", missing)

    def test_unknown_roots(self):
        g = fixture()
        g.roots = {"absent"}
        with self.assertRaises(ValueError):
            diagnose(g)

    def test_deep_graph(self):
        a = {str(n): {str(n+1)} if n < 4999 else set() for n in range(5000)}
        self.assertEqual(len(list(components(a))), 5000)
        self.assertEqual(len(reach(a, {"0"})), 5000)

    def test_finding_ids_stable(self):
        g = fixture()
        one, _ = diagnose(g, fan_threshold=2)
        g.edges.reverse()
        two, _ = diagnose(g, fan_threshold=2)
        self.assertEqual(one, two)

    def test_adapter_edges_and_links(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td, "g.json")
            for key in ("edges", "links"):
                path.write_text(json.dumps({"directed": True, "nodes": [{"id":"x"}, {"id":"y"}],
                    key:[{"source":"x","target":"y","relation":"calls","confidence":"EXTRACTED"}]}))
                g = load_graph(path)
                self.assertTrue(g.edges[0].directed)
                self.assertEqual(g.edges[0].source, "x")

    def test_malformed(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td, "g.json")
            path.write_text(json.dumps({"nodes":[{"id":"x"},{"id":"x"}],"edges":[]}))
            with self.assertRaises(ValueError):
                load_graph(path)
            path.write_text(json.dumps({"nodes":[{"id":"x"}],"edges":[{"source":"x","target":"missing","relation":"calls"}]}))
            with self.assertRaises(ValueError):
                load_graph(path)

    def test_cost(self):
        result = blocked_time(10, 15, 3, 22, 1500, "INR")
        self.assertEqual(result["person_hours"], 165)
        self.assertEqual(result["estimated_capacity_cost"], 247500)
        with self.assertRaises(ValueError):
            blocked_time(math.nan, 1, 1, 1, 1, "INR")

    def test_correlations_not_causality(self):
        g = fixture()
        fs, _ = diagnose(g, fan_threshold=2)
        result = correlate(g, fs, {"changed_files":{"src.py":3}})
        self.assertTrue(result)
        self.assertEqual(result[0]["causality"], "unestablished")

    @unittest.skipUnless(shutil.which("git"), "git required")
    def test_git_history(self):
        with tempfile.TemporaryDirectory() as td:
            def git(*args):
                return subprocess.run(["git", "-C", td, *args], check=True, capture_output=True)
            git("init")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            path = Path(td, "source file.py")
            for value in ("x=1", "x=2"):
                path.write_text(value)
                git("add", ".")
                git("commit", "-m", "fixture")
            result = churn(Path(td), 2)
            self.assertEqual(result["commit_count"], 2)
            self.assertEqual(result["changed_files"], {"source file.py":2})

    def test_cli_output_and_stable_input(self):
        graph = Path(__file__).resolve().parents[1] / "examples" / "graph.json"
        before = graph.read_bytes()
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(main(["scan","--graph",str(graph),"--out",td,"--root","root","--fan-threshold","2"]),0)
            p = Path(td, "findings.json")
            initial = p.read_bytes()
            self.assertEqual(main(["scan","--graph",str(graph),"--out",td,"--root","root","--fan-threshold","2"]),0)
            self.assertEqual(initial, p.read_bytes())
            self.assertTrue(Path(td,"LEAN_REPORT.md").exists())
            self.assertEqual(graph.read_bytes(), before)
