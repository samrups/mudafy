"""Real grammar tests: AST extraction, uncertainty, project isolation."""
import json
from pathlib import Path
import tempfile
import unittest

from mudafy.cli import main
from mudafy.csharp_analysis import diagnose_csharp
from mudafy.source import scan_repository
from mudafy.lean import diagnose_source
from mudafy.identity import symbol_id
from mudafy.providers.registry import ProviderRegistry
from mudafy.providers.python import PythonProvider
from mudafy.graph_validation import validate_graph
from mudafy.model import Graph, Edge

class CSharpTests(unittest.TestCase):
    def fixture(self, files):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name, body in files.items():
            p = root / name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(body,encoding="utf-8")
        return root

    def test_types_namespaces_overloads_and_branches(self):
        root = self.fixture({"A.cs":"namespace App; class C { int M(int x) { if(x>0 && x<3) return 1; return 0; } int M(string s) => 2; }"})
        s = scan_repository(root)
        self.assertEqual(s.inventory["csharp_parsed"],1)
        methods = [n for n in s.graph.nodes.values() if n.kind=="method"]
        self.assertEqual(len(methods),2)
        self.assertEqual(len({n.id for n in methods}),2)
        self.assertEqual({n.label for n in methods},{"App.C.M(int)","App.C.M(string)"})
        self.assertEqual(max(f.branch_score for f in s.functions),3)

    def test_cross_file_partial_and_dispatch(self):
        root = self.fixture({"App.csproj":"<Project/>",
            "A.cs":"namespace N; interface I { void Run(); } partial class C : I { public void Run(){ Helper(); } }",
            "B.cs":"namespace N; partial class C { void Helper() {} void Other(){ this.Helper(); } }"})
        s = scan_repository(root)
        types = [n for n in s.graph.nodes.values() if n.kind=="type" and n.label=="N.C"]
        self.assertEqual(len(types),1)
        self.assertEqual(len(types[0].metadata["declarations"]),2)
        self.assertEqual(s.inventory["csharp_inferred_calls"],2)
        self.assertEqual(s.inventory["csharp_inferred_dispatch"],1)
        self.assertTrue(all(e.confidence=="INFERRED" for e in s.graph.edges if e.relation in {"calls","dispatches_to","implements"}))

    def test_projects_isolate_same_name(self):
        root = self.fixture({"a/A.csproj":"<Project/>","b/B.csproj":"<Project/>",
                             "a/X.cs":"namespace N; partial class C { void A(){ B(); } }",
                             "b/X.cs":"namespace N; partial class C { void B(){} }"})
        s = scan_repository(root)
        self.assertEqual(s.inventory["csharp_types"],2)
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)

    def test_ambiguous_overload_is_unresolved(self):
        root = self.fixture({"A.cs":"class C { void Run(){ M(1); } void M(int x){} void M(string x){} }"})
        s=scan_repository(root)
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)
        self.assertEqual(s.inventory["csharp_unresolved_calls"],1)

    def test_explicit_receiver_field_interface(self):
        root = self.fixture({"App.csproj":"<Project/>",
             "A.cs":"namespace N; interface I { void Run(); } class A : I { public void Run(){} }",
             "B.cs":"namespace N; class B { private I svc; void Go(){ this.svc.Run(); } }"})
        s=scan_repository(root)
        calls=[e for e in s.graph.edges if e.relation=="calls"]
        self.assertEqual(len(calls),1)
        self.assertEqual(s.graph.nodes[calls[0].target].label,"N.I.Run()")
        self.assertEqual(s.inventory["csharp_inferred_dispatch"],1)

    def test_alias_scope_not_guessed(self):
        s=scan_repository(self.fixture({"A.cs":"using I = N.Other; namespace N; interface I {} interface Other {} class A : I {}"}))
        self.assertEqual(s.inventory["csharp_inferred_type_edges"],0)

    def test_wrong_argument_count_not_guessed(self):
        s=scan_repository(self.fixture({"A.cs":"class C { void Go(){ M(1); } void M(int a,int b){} }"}))
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)

    def test_delegate_shadow_does_not_bind_to_method(self):
        root = self.fixture({"A.cs":"class C { void Go(System.Action Run) { Run(); } void Run(){} }"})
        s=scan_repository(root)
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)

    def test_nonpublic_method_not_interface_dispatch(self):
        s=scan_repository(self.fixture({"A.cs":"interface I { void Run(); } class A:I { private void Run(){} }"}))
        self.assertEqual(s.inventory["csharp_inferred_dispatch"],0)

    def test_inferred_csharp_coupling_and_cycle(self):
        s=scan_repository(self.fixture({"A.cs":"class A { B b; public void Go(){ this.b.Go(); } } class B { A a; public void Go(){ this.a.Go(); } }"}))
        fs,_=diagnose_csharp(s.graph, fan_threshold=1)
        self.assertEqual(len([f for f in fs if f.detector=="MURI-005"]),2)
        self.assertEqual(len([f for f in fs if f.detector=="MURI-006"]),1)
        self.assertTrue(all(f.evidence["confidence"]=="INFERRED" for f in fs))

    def test_same_type_names_not_casefolded(self):
        root = self.fixture({"A.cs":"class Foo {} class foo {}"})
        s=scan_repository(root)
        self.assertEqual(s.inventory["csharp_types"],2)
        self.assertNotEqual(symbol_id("cs","type","Foo"),symbol_id("cs","type","foo"))

    def test_generated_source_excludes_metrics(self):
        root = self.fixture({"Generated.g.cs":"class C { void Go(){ if(true) {} } }"})
        s=scan_repository(root)
        self.assertEqual(s.inventory["csharp_parsed"],1)
        self.assertEqual(s.functions,[])
        self.assertTrue(any(n.metadata.get("generated") for n in s.graph.nodes.values()))

    def test_conditional_source_disclosed_and_regions_supported(self):
        root = self.fixture({"A.cs":"#if DEBUG\nclass A {}\n#endif\n",
                             "B.cs":"#region Types\nclass B {}\n#endregion\n"})
        s=scan_repository(root)
        self.assertEqual(s.inventory["csharp_parsed"],1)
        self.assertEqual(s.inventory["errors"][0]["file"],"A.cs")

    def test_syntax_error_excluded(self):
        s=scan_repository(self.fixture({"Bad.cs":"class C { void A( }"}))
        self.assertEqual(s.inventory["csharp_parsed"],0)
        self.assertTrue(s.inventory["errors"])

    def test_duplicates_and_no_csharp_negative_use(self):
        s=scan_repository(self.fixture({"A.cs":"class A { int X(int x) { int y=x+1; y*=2; return y; } int Y(int x) { int y=x+1; y*=2; return y; } }"}))
        fs,unavailable=diagnose_source(s)
        self.assertTrue(any(f.detector=="MUDA-003" and f.evidence["language"]=="csharp" for f in fs))
        self.assertIn("MUDA-002",unavailable)
        self.assertFalse(any(f.detector=="MUDA-002" for f in fs))

    def test_mixed_language_inventory(self):
        s=scan_repository(self.fixture({"A.cs":"class A { void Go(){} }","app.py":"def _unused():\n return 0\n","thing.ts":"export {}"}))
        self.assertEqual(s.inventory["providers"],["csharp","python"])
        self.assertEqual(s.inventory["unsupported_source_counts"],{".ts":1})
        fs,unavailable=diagnose_source(s)
        self.assertIn("MUDA-002",unavailable)

    def test_stable_cli_manifest(self):
        root=self.fixture({"A.cs":"class C { void Go(){ if(true) {} } }"})
        out=root/"results"
        args=["scan",str(root),"--out",str(out),"--complexity-threshold","2"]
        self.assertEqual(main(args),0)
        previous=(out/"evidence.json").read_bytes()
        self.assertEqual(main(args),0)
        self.assertEqual(previous,(out/"evidence.json").read_bytes())
        report=json.loads((out/"findings.json").read_text())
        self.assertTrue(any(f["detector"]=="MURI-004" for f in report["findings"]))
        self.assertTrue((out/"manifest.json").is_file())

    def test_registry_duplicate_and_graph_validation(self):
        registry=ProviderRegistry()
        registry.register(PythonProvider())
        with self.assertRaises(ValueError):
            registry.register(PythonProvider())
        with self.assertRaises(ValueError):
            validate_graph(Graph({},[Edge("missing","missing","calls","INFERRED",directed=True)],"test"))

if __name__=="__main__":
    unittest.main()
