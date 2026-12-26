"""Adversarial v0.4 cases; candidates are not compiler verdicts."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mudafy.cli import main
from mudafy.lean import diagnose_source
from mudafy.source import scan_repository
from mudafy.providers.csharp import CSharpProvider
from mudafy.providers.python import PythonProvider
from mudafy.resolution.csharp import generic_key

class V04Tests(unittest.TestCase):
    def fixture(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for path, data in files.items():
            p = root / path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(data,encoding="utf-8")
        return root

    def edges(self, snapshot, relation):
        return [e for e in snapshot.graph.edges if e.relation==relation]

    def test_literal_project_and_solution_references(self):
        root = self.fixture({
            "App/App.csproj":'<Project><ItemGroup><ProjectReference Include="..\\Lib\\Lib.csproj"/></ItemGroup></Project>',
            "Lib/Lib.csproj":"<Project/>",
            "App/Go.cs":"using N; class Go { void Run(Service svc){ svc.Execute(); } }",
            "Lib/S.cs":"namespace N; public class Service { public void Execute(){} }",
            "App.sln":'Project("{11111111-1111-1111-1111-111111111111}") = "App", "App\\App.csproj", "{22222222-2222-2222-2222-222222222222}"',
            "App.slnx":'<Solution><Project Path="Lib/Lib.csproj"/></Solution>'})
        s = scan_repository(root)
        self.assertEqual(len(self.edges(s,"project_reference")),1)
        self.assertEqual(len(self.edges(s,"solution_contains")),2)
        self.assertEqual(s.inventory["csharp_inferred_calls"],1)
        self.assertEqual(s.graph.nodes[self.edges(s,"calls")[0].target].label,"N.Service.Execute()")
        self.assertEqual(len(s.inventory["dotnet_metadata_files"]),4)

    def test_conditional_expression_external_project_not_followed(self):
        root = self.fixture({
            "A/A.csproj":'''<Project><ItemGroup Condition="'x'=='y'"><ProjectReference Include="../B/B.csproj"/></ItemGroup>
                <ItemGroup><ProjectReference Include="../B/B.csproj" Condition="'a'=='b'"/><ProjectReference Include="$(Missing)/B.csproj"/>
                <ProjectReference Include="../../Outside.csproj"/></ItemGroup></Project>''',
            "B/B.csproj":"<Project/>","A/App.cs":"using N; class A { void Run(B b){ b.M(); } }",
            "B/B.cs":"namespace N; public class B{ public void M(){} }"})
        s=scan_repository(root)
        self.assertEqual(s.inventory["dotnet_unresolved_metadata"],4)
        self.assertEqual(self.edges(s,"project_reference"),[])
        self.assertEqual(self.edges(s,"calls"),[])

    def test_same_name_across_visible_projects_is_ambiguous(self):
        root=self.fixture({"A/A.csproj":'<Project><ItemGroup><ProjectReference Include="../B/B.csproj"/></ItemGroup></Project>',
            "B/B.csproj":"<Project/>","A/A.cs":"namespace N; class T{ public void M(){} } class A{void Run(T x){ x.M(); }}",
            "B/B.cs":"namespace N; public class T{public void M(){}}"})
        self.assertEqual(self.edges(scan_repository(root),"calls"),[])

    def test_no_transitive_project_guess(self):
        root=self.fixture({"A/A.csproj":'<Project><ItemGroup><ProjectReference Include="../B/B.csproj"/></ItemGroup></Project>',
            "B/B.csproj":'<Project><ItemGroup><ProjectReference Include="../C/C.csproj"/></ItemGroup></Project>',
            "C/C.csproj":"<Project/>","A/A.cs":"using N; class A{void Run(T x){ x.M(); }}",
            "C/C.cs":"namespace N; public class T{public void M(){}}"})
        self.assertEqual(self.edges(scan_repository(root),"calls"),[])

    def test_xml_dtd_rejected(self):
        s=scan_repository(self.fixture({"A.csproj":'<!DOCTYPE x [<!ENTITY test "secret">]><Project>&test;</Project>'}))
        self.assertTrue(s.inventory["errors"])
        self.assertEqual(self.edges(s,"project_reference"),[])

    def test_typed_parameter_local_field_and_static(self):
        s=scan_repository(self.fixture({"A.cs":'''class T { public void M(){} public static void S(){} }
            class A{ T field; void Run(T arg){ T loc = new T(); arg.M(); loc.M(); field.M(); T.S(); }}'''}))
        self.assertEqual(s.inventory["csharp_inferred_calls"],4)
        self.assertEqual(s.inventory["csharp_creation_candidates"],1)
        self.assertEqual(s.inventory["csharp_constructor_call_candidates"],0)

    def test_no_var_or_nested_or_shadowed_receiver(self):
        s=scan_repository(self.fixture({"A.cs":'''class T { public void M(){} public static void S(){} }
            class A { void Run(T T){ T.S(); var a = new T(); a.M(); { T b = new T(); b.M(); } }}'''}))
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)

    def test_private_cross_type_and_static_mismatch(self):
        s=scan_repository(self.fixture({"A.cs":'''class T { private void M(){} public static void S(){} public void N(){} }
            class A { void Run(T t){ t.M(); t.S(); T.N(); }}'''}))
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)

    def test_nested_partial_in_merged_parent(self):
        s=scan_repository(self.fixture({"A.csproj":"<Project/>",
            "A.cs":"partial class Outer { partial class Inner { void Run(){ Go(); } }}",
            "B.cs":"partial class Outer { partial class Inner { void Go(){} }}"}))
        nested=[n for n in s.graph.nodes.values() if n.kind=="type" and n.label=="Outer.Inner"]
        self.assertEqual(len(nested),1)
        self.assertEqual(len(nested[0].metadata["declarations"]),2)
        self.assertEqual(s.inventory["csharp_inferred_calls"],1)

    def test_partial_field_uses_declaration_scope(self):
        s=scan_repository(self.fixture({"A.csproj":"<Project/>",
            "A.cs":"using First; partial class A { T field; } namespace First { public class T { public void Go(){} }}",
            "B.cs":"using Second; partial class A { void Run(){ this.field.Go(); }} namespace Second { public class T{public void Go(){}}}"}))
        calls=self.edges(s,"calls")
        self.assertEqual(len(calls),1)
        self.assertEqual(s.graph.nodes[calls[0].target].label,"First.T.Go()")

    def test_constructor_and_generic_arity(self):
        s=scan_repository(self.fixture({"A.cs":'''class T<X> { public T(int x){} public void M<U>(U x){} public void M(int x){} }
            class A { void Run(T<int> t){ var x = new T<int>(1); t.M<string>("x"); t.M(1); }}'''}))
        self.assertEqual(s.inventory["csharp_constructor_call_candidates"],1)
        self.assertEqual(s.inventory["csharp_explicit_generic_call_candidates"],1)
        self.assertEqual(s.inventory["csharp_unresolved_calls"],1)
        self.assertEqual(generic_key("N.Outer<A<B,C>>.Inner<D,E>"),"N.Outer`1.Inner`2")

    def test_generic_type_parameter_not_a_repository_type(self):
        s=scan_repository(self.fixture({"A.cs":'''class T { public void M(){} }
            class A<T> { void Run(T x) { x.M(); } }'''}))
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)

    def test_extension_candidate_and_ambiguity(self):
        text='''namespace N; public class T{} static class E { public static void Ext(this T t){} }
            class A { void Run(T t){ t.Ext(); } }'''
        root=self.fixture({"A.cs":text})
        s=scan_repository(root)
        self.assertEqual(s.inventory["csharp_extension_call_candidates"],1)
        self.assertEqual(self.edges(s,"extension_call_candidate")[0].confidence,"INFERRED")
        (root/"B.cs").write_text("namespace N; static class E2 { public static void Ext(this T t){} }")
        self.assertEqual(scan_repository(root).inventory["csharp_extension_call_candidates"],0)

    def test_extension_does_not_override_member_candidate(self):
        s=scan_repository(self.fixture({"A.cs":'''class T{public void Ext(int x){}}
            static class E { public static void Ext(this T t){} } class A { void Run(T t){ t.Ext(); }}'''}))
        self.assertEqual(s.inventory["csharp_extension_call_candidates"],0)

    def test_global_using_disables_type_guess(self):
        s=scan_repository(self.fixture({"A.cs":"namespace N; class T { public void M(){} } class A{void Run(T t){ t.M(); }}",
                                        "B.cs":"global using N;"}))
        self.assertEqual(s.inventory["csharp_inferred_calls"],0)

    def test_razor_and_di_candidate(self):
        s=scan_repository(self.fixture({"A.csproj":"<Project/>",
            "A.cs":'''namespace N; public interface I {} public class T:I {} class A{ void Wire(object services){ services.AddScoped<I,T>(); }}''',
            "Page.razor":"@inject N.I Service\n@inherits N.T\n@model Unknown\n",
            "Comment.razor":"@*\n@inject N.I Service\n*@\n"}))
        self.assertEqual(s.inventory["csharp_razor_candidates"],2)
        self.assertEqual(s.inventory["csharp_razor_directives"],3)
        self.assertEqual(s.inventory["csharp_registration_candidates"],1)
        self.assertTrue(all(e.confidence=="INFERRED" for e in s.graph.edges if e.relation.endswith("_candidate")))

    def test_configuration_candidates_do_not_disclose_secrets(self):
        root=self.fixture({"A.csproj":"<Project/>","A.cs":"namespace N; class Model{}",
                           "appsettings.Production.json":'{"Type":"N.Model","Password":"not-for-report"}',
                           "web.config":'<configuration><add type="N.Model" password="also-secret"/></configuration>',
                           "package.json":'{"Type":"N.Model"}'})
        s=scan_repository(root)
        self.assertEqual(s.inventory["csharp_config_type_candidates"],2)
        self.assertFalse(any(n.file=="package.json" for n in s.graph.nodes.values()))
        out=root/"out"
        self.assertEqual(main(["scan",str(root),"--out",str(out),"--cache"]),0)
        for p in (out/"evidence.json",out/"findings.json",out/".cache"/"csharp.json"):
            self.assertNotIn("not-for-report",p.read_text())
            self.assertNotIn("also-secret",p.read_text())

    def test_reference_output_assembly_does_not_create_visibility(self):
        root=self.fixture({"A/A.csproj":'<Project><ItemGroup><ProjectReference Include="../B/B.csproj" ReferenceOutputAssembly="false"/></ItemGroup></Project>',
            "B/B.csproj":"<Project/>","A/A.cs":"using N; class A{void Run(T x){ x.M(); }}",
            "B/B.cs":"namespace N; public class T{public void M(){}}"})
        s=scan_repository(root)
        self.assertEqual(len(self.edges(s,"project_reference")),1)
        self.assertEqual(s.inventory["dotnet_project_visibility_links"],0)
        self.assertEqual(self.edges(s,"calls"),[])

    def test_metadata_only_blocks_python_nonuse(self):
        s=scan_repository(self.fixture({"a.py":"def _hidden():\n return 1\n","Page.razor":"@model N.Model"}))
        findings,unavailable=diagnose_source(s)
        self.assertFalse(any(f.detector=="MUDA-002" for f in findings))
        self.assertIn("MUDA-002",unavailable)

    def test_cache_hits_and_invalidation(self):
        root=self.fixture({"a.py":"pass","A.cs":"class A {void M(){}}","A.csproj":"<Project/>"})
        cache=root/".cache"
        a=scan_repository(root,cache_dir=cache)
        self.assertEqual(a.cache_stats["misses"],["csharp","python"])
        with patch.object(CSharpProvider,"extract",side_effect=AssertionError("should reuse")), patch.object(PythonProvider,"extract",side_effect=AssertionError("should reuse")):
            b=scan_repository(root,cache_dir=cache)
        self.assertEqual(b.cache_stats["hits"],["csharp","python"])
        self.assertEqual(a.digest,b.digest)
        self.assertEqual(a.graph,b.graph)
        self.assertEqual(a.functions,b.functions)
        (root/"A.csproj").write_text("<Project><!-- edit --></Project>")
        c=scan_repository(root,cache_dir=cache)
        self.assertEqual(c.cache_stats["hits"],["python"])
        self.assertEqual(c.cache_stats["misses"],["csharp"])
        self.assertNotEqual(c.digest,b.digest)
        (root/"A.cs").unlink()
        d=scan_repository(root,cache_dir=cache)
        self.assertEqual(d.cache_stats["misses"],["csharp"])
        self.assertEqual(d.inventory["csharp_parsed"],0)
        self.assertFalse(any(n.kind=="method" for n in d.graph.nodes.values()))

    def test_cache_corruption_and_root_isolation(self):
        root=self.fixture({"a.py":"pass"})
        another=self.fixture({"a.py":"pass"})
        cache=root/".cache"
        scan_repository(root,cache_dir=cache)
        (cache/"python.json").write_text("{corrupt")
        self.assertEqual(scan_repository(root,cache_dir=cache).cache_stats["misses"],["python"])
        self.assertEqual(scan_repository(another,cache_dir=cache).cache_stats["misses"],["python"])

    def test_cache_cli_byte_identical(self):
        root=self.fixture({"a.py":"def f():\n return 1","A.cs":"class A{void M(){}}"})
        out=root/"out"
        args=["scan",str(root),"--out",str(out),"--cache"]
        self.assertEqual(main(args),0)
        before={p.name:p.read_bytes() for p in out.iterdir() if p.is_file()}
        self.assertEqual(main(args),0)
        self.assertEqual(before,{p.name:p.read_bytes() for p in out.iterdir() if p.is_file()})

if __name__=="__main__":
    unittest.main()
