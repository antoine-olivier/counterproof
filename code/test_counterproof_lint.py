#!/usr/bin/env python3
"""Unit test suite for counterproof_lint.py (Python 3.13 stdlib unittest only)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import counterproof_lint as cpl


class TestLeanLexer(unittest.TestCase):
    def test_line_comments_and_nested_block_comments(self) -> None:
        src = (
            "-- admit sorry axiom unsafe native_decide @[csimp]\n"
            "/- outer comment\n"
            "   /- nested admit sorry -/\n"
            "   still inside outer comment: axiom bad : False\n"
            "   /-- nested doc with @[extern \"x\"] -/\n"
            "   end outer -/\n"
            "def clean : Nat := 42\n"
        )
        toks = cpl.tokenize_lean(src)
        vals = [t.value for t in toks]
        self.assertEqual(vals, ["def", "clean", ":", "Nat", ":=", "42"])

    def test_comment_delimiter_edge_cases(self) -> None:
        # /-/ must NOT self-close; /--/ opens and immediately closes; /-! ... -/ is module docstring
        src = (
            "/-/ admit inside comment -/\n"
            "/--/ def ok1 : Nat := 1\n"
            "/-- docstring mentioning admit, sorry, axiom, @[csimp] -/\n"
            "/-! module docstring mentioning native_decide, unsafe, @[extern \"f\"] -/\n"
            "def ok2 : Nat := 2\n"
        )
        toks = cpl.tokenize_lean(src)
        vals = [t.value for t in toks]
        self.assertEqual(vals, ["def", "ok1", ":", "Nat", ":=", "1", "def", "ok2", ":", "Nat", ":=", "2"])

    def test_strings_chars_primes_guillemets_and_name_literals(self) -> None:
        src = (
            'def s1 := "sorry admit \\"admit\\" axiom @[csimp]"\n'
            'def s2 := r#"raw sorry admit"#\n'
            'def s3 := s!"interp admit"\n'
            "def c1 := 'a'\n"
            "def c2 := '\\''\n"
            "def c3 := '\\n'\n"
            "def c4 := '\\x41'\n"
            "def c5 := '\\u03b1'\n"
            "def «admit» := 1\n"
            "def «sorry axiom» := 2\n"
            "def n1 := `admit\n"
            "def n2 := ``Foo.sorry\n"
            "def primed (x' y' : Nat) : Nat := x' + y'\n"
            "theorem caught : True := by sorry\n"
        )
        lines = src.splitlines()
        toks = cpl.tokenize_lean(src)
        findings = cpl.audit_cp002(toks, lines, "sample.lean")
        # Only the final real `sorry` after `x' + y'` must trigger!
        self.assertEqual([(f.symbol, f.line) for f in findings], [("sorry", 14)])


class TestCP001EnableNanoda(unittest.TestCase):
    def test_json_and_toml_true_false_absent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cdir = root / "ComparatorChallenges"
            cdir.mkdir()
            (cdir / "A_True.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "ComparatorChallenges.A",
                        "solution_module": "OAI.A",
                        "enable_nanoda": True,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (cdir / "B_False.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "ComparatorChallenges.B",
                        "solution_module": "OAI.B",
                        "enable_nanoda": False,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (cdir / "C_Absent.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "ComparatorChallenges.C",
                        "solution_module": "OAI.C",
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (cdir / "D_Null.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "ComparatorChallenges.D",
                        "solution_module": "OAI.D",
                        "enable_nanoda": None,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (cdir / "E_True.toml").write_text(
                'challenge_module = "ComparatorChallenges.E"\n'
                'solution_module = "OAI.E"\n'
                "enable_nanoda = true\n",
                encoding="utf-8",
            )
            (cdir / "F_False.toml").write_text(
                "[comparator]\n"
                'challenge_module = "ComparatorChallenges.F"\n'
                'solution_module = "OAI.F"\n'
                "enable_nanoda = false\n",
                encoding="utf-8",
            )
            (cdir / "G_Absent.toml").write_text(
                'challenge_module = "ComparatorChallenges.G"\n'
                'solution_module = "OAI.G"\n',
                encoding="utf-8",
            )

            report = cpl.run_audit(root)
            st = report["stats"]
            self.assertEqual(st["comparator_configs"], 7)
            self.assertEqual(st["CP001_TRUE"], 2)
            self.assertEqual(st["CP001_FALSE"], 2)
            self.assertEqual(st["CP001_ABSENT"], 3)

            by_file = {f["file"]: f for f in report["findings"]}
            self.assertEqual(by_file["ComparatorChallenges/B_False.json"]["rule_id"], "CP001_FALSE")
            self.assertEqual(by_file["ComparatorChallenges/B_False.json"]["line"], 4)
            self.assertEqual(by_file["ComparatorChallenges/C_Absent.json"]["rule_id"], "CP001_ABSENT")
            self.assertEqual(by_file["ComparatorChallenges/D_Null.json"]["rule_id"], "CP001_ABSENT")
            self.assertEqual(by_file["ComparatorChallenges/F_False.toml"]["rule_id"], "CP001_FALSE")
            self.assertEqual(by_file["ComparatorChallenges/F_False.toml"]["line"], 4)
            self.assertEqual(by_file["ComparatorChallenges/G_Absent.toml"]["rule_id"], "CP001_ABSENT")


class TestCP002TrustEscapes(unittest.TestCase):
    def test_no_false_positives_on_comments_identifiers_local_vars(self) -> None:
        src = (
            "-- admit sorry axiom unsafe implemented_by native_decide extern csimp\n"
            "/- nested /- admit -/ axiom bad : False -/\n"
            "/-- docstring admit sorry @[csimp] @[implemented_by f] @[extern \"c\"] -/\n"
            "/-! module doc native_decide unsafe -/\n"
            'def msg := "admit sorry axiom unsafe native_decide @[csimp]"\n'
            "def admit_foo (x : Nat) : Nat := x\n"
            "def admit_step (admit_bar : Nat) : Nat := admit_bar + 1\n"
            "def sorry_free : Bool := true\n"
            "def unsafeCastLike : Nat := 0\n"
            "def «admit» : Nat := 1\n"
            "structure Rec where\n"
            "  admit : Bool\n"
            "  axiom : Nat\n"
            "def mkRec : Rec := { admit := true, axiom := 1 }\n"
            "def useProj (r : Rec) : Bool := r.admit\n"
            "def localAx1 (axiom : Nat) : Nat :=\n"
            "  axiom + 1\n"
            "theorem localAx2 (axiom : Prop) (h : axiom) : axiom := by\n"
            "  exact h\n"
            "def localAdmit1 (admit : Bool) : Bool := admit\n"
            "theorem localAdmit2 (admit : True) : True := by\n"
            "  exact admit\n"
            "def localUnsafe (unsafe : Bool) : Bool := unsafe\n"
            "def localAxDo (axiom : Nat → Nat) (x : Nat) : Nat :=\n"
            "  let y := x\n"
            "  axiom y\n"
            "@[-csimp]\n"
            "theorem removed_attr : True := trivial\n"
        )
        toks = cpl.tokenize_lean(src)
        findings = cpl.audit_cp002(toks, src.splitlines(), "clean.lean")
        self.assertEqual(findings, [])

    def test_all_eight_trust_escapes_detected(self) -> None:
        src = (
            "theorem t_sorry : False := sorry\n"                           # L1
            "theorem t_admit : False := by\n"                              # L2
            "  admit\n"                                                    # L3
            "theorem t_admit_shadow (admit : True) : False := by admit\n"  # L4
            "axiom ax_plain : False\n"                                     # L5
            "private axiom ax_priv : False\n"                              # L6
            "noncomputable axiom ax_nc (x : Nat) : x = x\n"                # L7
            "@[simp] private noncomputable axiom ax_attr.{u} : Type u\n"   # L8
            "namespace Inner\n"                                            # L9
            "  axiom ax_ns : False\n"                                      # L10
            "end Inner\n"                                                  # L11
            "unsafe def u_fn : Nat := 0\n"                                 # L12
            "private unsafe opaque u_op : Nat\n"                           # L13
            "theorem t_nd : 1 + 1 = 2 := by native_decide\n"               # L14
            "@[csimp]\n"                                                   # L15
            "theorem fast_eq : 1 = 1 := rfl\n"                             # L16
            "@[simp, local csimp]\n"                                       # L17
            "theorem fast_eq2 : 2 = 2 := rfl\n"                            # L18
            "attribute [csimp] fast_eq\n"                                  # L19
            "@[implemented_by fast_impl]\n"                                # L20
            "def slow_fn : Nat := 0\n"                                     # L21
            '@[extern "c_fast_fn"]\n'                                      # L22
            "opaque ext_fn : Nat -> Nat\n"                                 # L23
            'attribute [extern 2 "c_fn2"] ext_fn\n'                        # L24
        )
        toks = cpl.tokenize_lean(src)
        findings = cpl.audit_cp002(toks, src.splitlines(), "escapes.lean")
        got = [(f.symbol, f.line) for f in findings]
        expected = [
            ("sorry", 1),
            ("admit", 3),
            ("admit", 4),
            ("axiom", 5),
            ("axiom", 6),
            ("axiom", 7),
            ("axiom", 8),
            ("axiom", 10),
            ("unsafe", 12),
            ("unsafe", 13),
            ("native_decide", 14),
            ("csimp", 15),
            ("csimp", 17),
            ("csimp", 19),
            ("implemented_by", 20),
            ("extern", 22),
            ("extern", 24),
        ]
        self.assertEqual(sorted(got, key=lambda x: (x[1], x[0])), expected)
        # Verify csimp severity vs kernel escape severity
        for f in findings:
            self.assertEqual(f.rule_id, "CP002")
            if f.symbol == "csimp":
                self.assertEqual(f.severity, "warning")
            else:
                self.assertEqual(f.severity, "error")


class TestCP003CircularChallengeImport(unittest.TestCase):
    def test_detects_oai_and_custom_solution_imports_ignores_comments(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cdir = root / "ComparatorChallenges"
            cdir.mkdir()
            (cdir / "Cartier.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "ComparatorChallenges.Cartier",
                        "solution_module": "OAI.AlgebraicGeometry.CartierSections.Main",
                        "enable_nanoda": True,
                    }
                ),
                encoding="utf-8",
            )
            (cdir / "Cartier.lean").write_text(
                "import Mathlib\n"
                "import ComparatorChallenges.Shared\n"
                "-- import OAI.FakeCommentedImport\n"
                "/- import OAI.BlockCommented -/\n"
                "import OAI.AlgebraicGeometry.CartierSections.FieldTopology\n"
                "public import CustomSol.SecretHelper\n"
                "import all CustomSol.Deep\n"
                "theorem main_thm : True := trivial\n",
                encoding="utf-8",
            )
            (cdir / "Shared.lean").write_text(
                "import Mathlib\n"
                "theorem helper_ok : True := trivial\n",
                encoding="utf-8",
            )
            # Solution file importing another solution module must NOT trigger CP003
            sol_dir = root / "OAI" / "AlgebraicGeometry" / "CartierSections"
            sol_dir.mkdir(parents=True)
            (sol_dir / "Main.lean").write_text(
                "import OAI.AlgebraicGeometry.CartierSections.FieldTopology\n"
                "theorem main_thm : True := trivial\n",
                encoding="utf-8",
            )

            report = cpl.run_audit(root, solution_prefixes=["CustomSol"])
            cp003 = [f for f in report["findings"] if f["rule_id"] == "CP003"]
            self.assertEqual(
                [(f["file"], f["symbol"], f["line"]) for f in cp003],
                [
                    ("ComparatorChallenges/Cartier.lean", "OAI.AlgebraicGeometry.CartierSections.FieldTopology", 5),
                    ("ComparatorChallenges/Cartier.lean", "CustomSol.SecretHelper", 6),
                    ("ComparatorChallenges/Cartier.lean", "CustomSol.Deep", 7),
                ],
            )

    def test_shared_root_generic_solution_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Proj" / "Challenges").mkdir(parents=True)
            (root / "Proj" / "Solutions").mkdir(parents=True)
            (root / "Proj" / "Challenges" / "Task.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "Proj.Challenges.Task",
                        "solution_module": "Proj.Solutions.TaskProof",
                        "enable_nanoda": True,
                    }
                ),
                encoding="utf-8",
            )
            (root / "Proj" / "Challenges" / "Task.lean").write_text(
                "import Proj.Challenges.Base\n"
                "import Proj.Solutions.InternalLemma\n"
                "theorem goal : True := trivial\n",
                encoding="utf-8",
            )
            report = cpl.run_audit(root, comparator_dir=root / "Proj" / "Challenges")
            cp003 = [f for f in report["findings"] if f["rule_id"] == "CP003"]
            self.assertEqual(
                [(f["symbol"], f["line"]) for f in cp003],
                [("Proj.Solutions.InternalLemma", 2)],
            )


class TestCP004UnusedChallengeDef(unittest.TestCase):
    def test_planar_anderson_pure_point_and_transitive_reachability(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cdir = root / "ComparatorChallenges"
            cdir.mkdir()
            (cdir / "PlanarAndersonSpectrum.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "ComparatorChallenges.PlanarAndersonSpectrum",
                        "solution_module": "OAI.Spectral.PlanarAnderson.Main",
                        "enable_nanoda": True,
                    }
                ),
                encoding="utf-8",
            )
            (cdir / "PlanarAndersonSpectrum.lean").write_text(
                "import Mathlib\n"
                "namespace PlanarAnderson\n"
                "abbrev LatticePoint := Int\n"
                "structure Model where\n"
                "  origin : LatticePoint\n"
                "  coupling : Int\n"
                "def hamiltonian (m : Model) : Int := m.coupling\n"
                "def PurePoint (m : Model) : Prop := m.coupling > 0\n"
                "abbrev DeadAlias := Nat\n"
                "structure DeadConfig where\n"
                "  flag : Bool\n"
                "inductive UsedPhase\n"
                "  | bulk\n"
                "  | edge\n"
                "inductive DeadPhase\n"
                "  | localized\n"
                "  | extended\n"
                "theorem spectrum_bounds (m : Model) (p : UsedPhase) : hamiltonian m = m.coupling := by\n"
                "  rfl\n"
                "end PlanarAnderson\n",
                encoding="utf-8",
            )
            # Non-challenge solution file with unused def must NOT trigger CP004
            sol_dir = root / "OAI"
            sol_dir.mkdir()
            (sol_dir / "Helper.lean").write_text(
                "def internalScratch : Nat := 1\n"
                "theorem ok : True := trivial\n",
                encoding="utf-8",
            )

            report = cpl.run_audit(root)
            cp004 = [f for f in report["findings"] if f["rule_id"] == "CP004"]
            dead_symbols = sorted(f["symbol"] for f in cp004)
            self.assertEqual(
                dead_symbols,
                [
                    "PlanarAnderson.DeadAlias",
                    "PlanarAnderson.DeadConfig",
                    "PlanarAnderson.DeadPhase",
                    "PlanarAnderson.PurePoint",
                ],
            )
            # Transitively used defs (LatticePoint via Model via hamiltonian, and UsedPhase) must NOT be flagged
            for used in ("LatticePoint", "Model", "hamiltonian", "UsedPhase"):
                self.assertFalse(any(used in s for s in dead_symbols))

    def test_cross_file_challenge_helper_and_definition_names_root(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cdir = root / "ComparatorChallenges"
            cdir.mkdir()
            (cdir / "Spec.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "ComparatorChallenges.Spec",
                        "solution_module": "OAI.Spec.Main",
                        "definition_names": ["ExplicitTarget"],
                        "enable_nanoda": True,
                    }
                ),
                encoding="utf-8",
            )
            (cdir / "Spectrum.lean").write_text(
                "def ActiveSpec : Nat := 4\n"
                "def PurePoint : Prop := True\n",
                encoding="utf-8",
            )
            (cdir / "Spec.lean").write_text(
                "import ComparatorChallenges.Spectrum\n"
                "def ExplicitTarget : Nat := 7\n"
                "theorem main_spec : ActiveSpec = 4 := rfl\n",
                encoding="utf-8",
            )
            report = cpl.run_audit(root)
            cp004 = [f for f in report["findings"] if f["rule_id"] == "CP004"]
            self.assertEqual([(f["file"], f["symbol"]) for f in cp004], [("ComparatorChallenges/Spectrum.lean", "PurePoint")])

    def test_nested_namespace_and_lemma_root(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cdir = root / "ComparatorChallenges"
            cdir.mkdir()
            (cdir / "Nested.lean").write_text(
                "namespace A.B\n"
                "def usedHelper : Nat := 1\n"
                "def deadHelper : Nat := 2\n"
                "end A.B\n"
                "lemma uses_qualified : A.B.usedHelper = 1 := rfl\n",
                encoding="utf-8",
            )
            report = cpl.run_audit(root)
            cp004 = [f for f in report["findings"] if f["rule_id"] == "CP004"]
            self.assertEqual([f["symbol"] for f in cp004], ["A.B.deadHelper"])


class TestCLIAndSarif210(unittest.TestCase):
    def test_cli_json_and_valid_sarif_210_output(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cdir = root / "CustomComparator"
            cdir.mkdir()
            (cdir / "Demo.json").write_text(
                json.dumps(
                    {
                        "challenge_module": "CustomComparator.Demo",
                        "solution_module": "OAI.Demo.Main",
                        "enable_nanoda": False,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (cdir / "Demo.lean").write_text(
                "import OAI.Demo.Secret\n"
                "def PurePoint : Prop := True\n"
                "@[csimp]\n"
                "theorem t : True := by admit\n",
                encoding="utf-8",
            )
            json_out = root / "out" / "report.json"
            sarif_out = root / "out" / "report.sarif"
            script = Path(__file__).resolve().parent / "counterproof_lint.py"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    str(root),
                    "--comparator-dir",
                    str(cdir),
                    "--json",
                    str(json_out),
                    "--sarif",
                    str(sarif_out),
                    "--fail-on-findings",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertTrue(json_out.is_file())
            self.assertTrue(sarif_out.is_file())

            report = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(
                set(report["counts_by_rule"].keys()),
                {"CP001_FALSE", "CP001_ABSENT", "CP002", "CP003", "CP004"},
            )
            self.assertEqual(report["counts_by_rule"]["CP001_FALSE"], 1)
            self.assertEqual(report["counts_by_rule"]["CP002"], 2)  # csimp + admit
            self.assertEqual(report["counts_by_rule"]["CP003"], 1)  # OAI.Demo.Secret
            self.assertEqual(report["counts_by_rule"]["CP004"], 1)  # PurePoint

            required_keys = {"rule_id", "severity", "file", "line", "col", "symbol", "snippet"}
            for f in report["findings"]:
                self.assertTrue(required_keys.issubset(f.keys()))
                self.assertGreaterEqual(f["line"], 1)
                self.assertGreaterEqual(f["col"], 1)

            sarif = json.loads(sarif_out.read_text(encoding="utf-8"))
            self.assertEqual(sarif["version"], "2.1.0")
            self.assertEqual(sarif["$schema"], "https://json.schemastore.org/sarif-2.1.0.json")
            self.assertEqual(len(sarif["runs"]), 1)
            run = sarif["runs"][0]
            driver = run["tool"]["driver"]
            self.assertEqual(driver["name"], "counterproof-lint")
            rule_ids = {r["id"] for r in driver["rules"]}
            self.assertTrue({"CP001_FALSE", "CP001_ABSENT", "CP002", "CP003", "CP004"}.issubset(rule_ids))

            self.assertEqual(len(run["results"]), len(report["findings"]))
            for res in run["results"]:
                self.assertIn(res["ruleId"], rule_ids)
                self.assertIn(res["level"], {"error", "warning", "note"})
                self.assertIn("text", res["message"])
                self.assertEqual(len(res["locations"]), 1)
                phys = res["locations"][0]["physicalLocation"]
                uri = phys["artifactLocation"]["uri"]
                self.assertNotIn("\\", uri)
                region = phys["region"]
                self.assertGreaterEqual(region["startLine"], 1)
                self.assertGreaterEqual(region["startColumn"], 1)
                self.assertIn("text", region["snippet"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
