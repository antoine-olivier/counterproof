#!/usr/bin/env python3
"""Unit tests of the offline verification engine (stdlib unittest, no network).

Most tests copy a real artifact, damage it, and check that the engine refuses it.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verification import agreement, common, deepmind, ecosystems, openai_math, witnesses
from verification.common import VerificationError


class EngineTestCase(unittest.TestCase):
    """Give each test a temporary directory and silence the progress lines."""

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name)
        self.output = io.StringIO()
        redirect = contextlib.redirect_stdout(self.output)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def script(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def copy_data(self) -> Path:
        """Copy the audit files once per test."""
        target = self.tmp / "data"
        shutil.copytree(common.DATA_DIR, target)
        return target

    def assert_damage_detected(
        self,
        check: Callable[[Path], object],
        name: str,
        damage: Callable[[Any], object],
        message: str,
    ) -> None:
        """Apply ``damage`` to one JSON file; ``check`` must then raise ``message``."""
        data_dir = self.copy_data()
        path = data_dir / name
        data = common.read_json(path)
        damage(data)
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(VerificationError, message):
            check(data_dir)


class TestCommon(EngineTestCase):
    def test_checks_survive_optimized_mode(self) -> None:
        """`python -O` removes every `assert`; the engine must still fail."""
        code = "from verification.common import require; require(False, 'still checked')"
        result = subprocess.run(
            [sys.executable, "-O", "-c", code],
            capture_output=True,
            text=True,
            check=False,
            cwd=common.CODE_DIR,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("still checked", result.stderr)

    def test_child_scripts_keep_their_asserts(self) -> None:
        script = self.script("child.py", "assert False, 'kept'\n")
        with mock.patch.dict(os.environ, {"PYTHONOPTIMIZE": "1"}):
            result = common.run_python(script)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("kept", result.stderr)

    def test_child_output_is_utf8(self) -> None:
        script = self.script("child.py", "print('κ ≤ 1 ℕ')\n")
        self.assertEqual(common.run_python(script).stdout, "κ ≤ 1 ℕ\n")

    def test_child_timeout_is_a_failure(self) -> None:
        script = self.script("child.py", "import time\ntime.sleep(60)\n")
        with self.assertRaisesRegex(VerificationError, "no result after 0.5s"):
            common.run_python(script, timeout=0.5)

    def test_load_list_formats(self) -> None:
        path = self.tmp / "rows.json"
        rows = [{"id": 1}]
        for data in (rows, *({key: rows} for key in common.LIST_KEYS)):
            path.write_text(json.dumps(data), encoding="utf-8-sig")
            self.assertEqual(common.load_list(path), rows)
        for data in ({"papers": {}}, {"other": rows}, 3, "text"):
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unsupported JSON list"):
                common.load_list(path)

    def test_expected_sha256_must_be_well_formed(self) -> None:
        path = self.tmp / "expected.sha256"
        path.write_text(f"{'AB' * 32}  file\n", encoding="utf-8")
        self.assertEqual(common.read_expected_sha256(path), "ab" * 32)
        for text in ("", "abc", "g" * 64):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(VerificationError):
                common.read_expected_sha256(path)


class TestWitnesses(EngineTestCase):
    def run_script(self, text: str, passes: int = 2) -> dict[str, Any]:
        self.script("w.py", text)
        return witnesses.run_witness_script("w.py", passes, self.tmp)

    def test_valid_script(self) -> None:
        row = self.run_script("print('[PASS] 1: a')\nprint('[PASS] 2: b')\n")
        self.assertEqual((row["verified_papers"], row["exit_code"]), (2, 0))

    def test_failures_are_not_counted_as_passes(self) -> None:
        cases = {
            "missing pass": "print('[PASS] 1: a')\n",
            "extra pass": "for i in range(3): print(f'[PASS] {i}: a')\n",
            "reported failure": "print('[PASS] 1: a')\nprint('[FAIL] 2: b')\n",
            "exit code": "print('[PASS] 1: a')\nprint('[PASS] 2: b')\nraise SystemExit(1)\n",
            "same paper twice": "print('[PASS] 1: a')\nprint('[PASS] 1: b')\n",
        }
        for label, text in cases.items():
            with self.subTest(label), self.assertRaises(VerificationError):
                self.run_script(text)
        with self.assertRaisesRegex(VerificationError, "missing witness script"):
            witnesses.run_witness_script("absent.py", 1, self.tmp)

    def test_parallel_run_keeps_the_declared_order(self) -> None:
        # The first script finishes last.
        delays = {"a.py": 0.6, "b.py": 0.2, "c.py": 0.0}
        for name, delay in delays.items():
            self.script(name, f"import time\ntime.sleep({delay})\nprint('[PASS] 1: x')\n")
        specs = [(name, 1) for name in delays]
        rows = witnesses.verify_witnesses(specs, self.tmp, expected_total=3)
        self.assertEqual([row["script"] for row in rows], list(delays))
        printed = [line.split()[1] for line in self.output.getvalue().splitlines()]
        self.assertEqual(printed, list(delays))
        with self.assertRaisesRegex(VerificationError, "witness total"):
            witnesses.verify_witnesses(specs, self.tmp, expected_total=4)

    def test_registry_covers_every_witness_script(self) -> None:
        on_disk = {path.name for path in common.CODE_DIR.glob("verify_*.py")}
        self.assertEqual({name for name, _ in witnesses.WITNESS_SCRIPTS}, on_disk)
        total = sum(passes for _, passes in witnesses.WITNESS_SCRIPTS)
        self.assertEqual(total, witnesses.TOTAL_WITNESSES)


class TestAgreement(EngineTestCase):
    def test_kappa_known_values(self) -> None:
        self.assertEqual(agreement.cohen_kappa(["A", "B"], ["A", "B"]), (1.0, 1.0))
        self.assertEqual(agreement.cohen_kappa(["A", "A"], ["A", "A"]), (1.0, 1.0))
        self.assertEqual(agreement.cohen_kappa(["A", "B"], ["B", "A"]), (0.0, -1.0))
        # 20 yes-yes, 5 yes-no, 10 no-yes, 15 no-no: observed 0.7, chance 0.5.
        left = ["yes"] * 25 + ["no"] * 25
        right = ["yes"] * 20 + ["no"] * 5 + ["yes"] * 10 + ["no"] * 15
        observed, kappa = agreement.cohen_kappa(left, right)
        self.assertAlmostEqual(observed, 0.7)
        self.assertAlmostEqual(kappa, 0.4)
        self.assertEqual(agreement.cohen_kappa(right, left), (observed, kappa))

    def test_kappa_rejects_bad_input(self) -> None:
        for left, right in (([], []), (["A"], []), (["A"], ["A", "B"])):
            with self.assertRaises(VerificationError):
                agreement.cohen_kappa(left, right)

    def test_verdict_normalization(self) -> None:
        normalize = agreement.normalize_deepmind_verdict
        for alias in agreement.CENSUS_FP_ALIASES:
            self.assertEqual(normalize(alias, {}), agreement.CENSUS_FP)
        self.assertEqual(normalize("AMBIGUOUS", {}), "AMBIGUOUS")
        self.assertEqual(normalize("AMBIGUOUS", {"notes": "Zero erratum"}), agreement.CENSUS_FP)
        self.assertEqual(
            normalize("TRUE_MAJOR_ERRATUM", {"notes": "lexical"}), "TRUE_MAJOR_ERRATUM"
        )

    def test_pairs_use_shared_items_only(self) -> None:
        left = [{"name": "a", "verdict": "X"}, {"name": "b", "verdict": "Y"}]
        right = [{"challenge": "b", "verdict": "X"}, {"name": "c", "verdict": "X"}]
        stats = agreement.compute_pair_stats("t", left, right, "name", "L", "R")
        self.assertEqual((stats["n"], stats["exact_matches"]), (1, 0))
        self.assertEqual(stats["disagreements"], [{"id": "b", "L": "Y", "R": "X"}])
        with self.assertRaisesRegex(VerificationError, "no overlapping IDs"):
            agreement.compute_pair_stats("t", left[:1], right, "name", "L", "R")

    def test_rows_need_a_unique_identifier(self) -> None:
        row = {"name": "a", "verdict": "X"}
        with self.assertRaisesRegex(VerificationError, "duplicate row 'a'"):
            agreement.index_rows([row, row], "name", "t")
        with self.assertRaisesRegex(ValueError, "without identifier"):
            agreement.index_rows([{"verdict": "X"}], "name", "t")

    def test_changed_blind_verdict_is_detected(self) -> None:
        def damage(data: Any) -> None:
            rows = data if isinstance(data, list) else next(
                data[key] for key in common.LIST_KEYS if key in data
            )
            for row in rows:
                row["verdict"] = "OTHER"

        self.assert_damage_detected(
            agreement.verify_cross_family,
            "dm-quantph-22-opus-blind.json",
            damage,
            "deepmind_quantph_22",
        )

    def test_missing_cohort_file_is_an_error(self) -> None:
        """These files were optional: without them the suite passed on fewer pairs."""
        data_dir = self.copy_data()
        (data_dir / "oai-wave2-30-mixed-opus-blind.json").unlink()
        with self.assertRaises(FileNotFoundError):
            agreement.verify_cross_family(data_dir)


class TestCorpora(EngineTestCase):
    def test_real_data_passes(self) -> None:
        deepmind.verify_deepmind_corpus()
        openai_math.verify_openai_corpus()
        agreement.verify_cross_family()

    def test_deepmind_damage(self) -> None:
        name = "fp26-570-refuted-census.json"
        check = deepmind.verify_deepmind_corpus
        self.assert_damage_detected(
            check, name, lambda d: d["papers"].pop(), "distinct census papers"
        )

    def test_deepmind_unknown_verdict(self) -> None:
        self.assert_damage_detected(
            deepmind.verify_deepmind_corpus,
            "deepmind-6strata-plus-pilot-complete-audit.json",
            lambda d: d["six_strata_verdict_counts"].update(GEMINI_FALSE_REFUTATION=1),
            "six-strata verdicts",
        )

    def test_openai_row_contradicting_the_published_counts(self) -> None:
        def damage(data: Any) -> None:
            row = next(r for r in data["challenges"] if r["verdict"] == "STRENGTH_DROP")
            row["verdict"] = "FAITHFUL_STATEMENT"

        self.assert_damage_detected(
            openai_math.verify_openai_corpus,
            "openai-math-456-complete-audit.json",
            damage,
            "statement verdict counts",
        )

    def test_openai_sorry_in_navier_stokes(self) -> None:
        def damage(data: Any) -> None:
            row = next(r for r in data["results"] if r["cfg"] == openai_math.NAVIER_STOKES)
            row["print_axioms"]["stdout"] += " sorryAx"

        self.assert_damage_detected(
            openai_math.verify_openai_corpus,
            "openai-math-real-nanoda-results.json",
            damage,
            "unexpected axioms",
        )

    def test_openai_flagship_with_extra_axiom(self) -> None:
        self.assert_damage_detected(
            openai_math.verify_openai_corpus,
            "openai-math-dec12-flagships-nanoda-receipt.json",
            lambda d: d["flagship_challenges"][0]["axioms_observed"].append("sorryAx"),
            "axioms",
        )


class TestLeanWitnesses(EngineTestCase):
    SOURCE = "-- never uses sorry\ntheorem t : True := by\n  trivial\n\n#print axioms t\n"

    def check(self, source: str = SOURCE, **changes: Any) -> None:
        receipt = {
            "file": "t.lean",
            "rc": 0,
            "ok": True,
            "output": "'N.t' depends on axioms: [propext, Quot.sound]",
        }
        ecosystems.check_lean_witness(source, receipt | changes)

    def test_valid_witness(self) -> None:
        self.check()
        self.check(output="'t' does not depend on any axioms")

    def test_escapes_are_rejected(self) -> None:
        """The previous check ended in ``or True`` and accepted all of these."""
        for tactic in ("sorry", "native_decide", "admit"):
            with self.subTest(tactic), self.assertRaisesRegex(VerificationError, "trust escapes"):
                self.check(self.SOURCE.replace("trivial", tactic))
        with self.assertRaisesRegex(VerificationError, "trust escapes"):
            self.check("axiom cheat : False\n" + self.SOURCE)

    def test_bad_receipts_are_rejected(self) -> None:
        cases: dict[str, dict[str, Any]] = {
            "kernel run failed": {"rc": 1},
            "non-standard axioms": {"output": "'t' depends on axioms: [propext, sorryAx]"},
            "no axiom report": {"output": "error: unknown identifier"},
            "theorem": {"output": "'other' does not depend on any axioms"},
        }
        for message, changes in cases.items():
            with self.subTest(message), self.assertRaisesRegex(VerificationError, message):
                self.check(**changes)

    def test_witness_without_receipt_is_rejected(self) -> None:
        lean_dir = self.tmp / "lean"
        shutil.copytree(common.LEAN_DIR, lean_dir)
        ecosystems.verify_lean_witnesses(lean_dir)
        (lean_dir / "putnam" / "extra.lean").write_text(self.SOURCE, encoding="utf-8")
        with self.assertRaisesRegex(VerificationError, "putnam witness files"):
            ecosystems.verify_lean_witnesses(lean_dir)


class TestControlsAndDataset(EngineTestCase):
    def packet(self, code: str, expected_output: str) -> Path:
        self.script("witness.py", code)
        digest = hashlib.sha256(expected_output.encode()).hexdigest()
        self.script("expected.sha256", f"{digest}  stdout\n")
        return self.tmp

    def test_cold_packet(self) -> None:
        row = ecosystems.replay_cold_packet(self.packet("print('ok')\n", "ok\n"))
        self.assertEqual(row["sha256"], hashlib.sha256(b"ok\n").hexdigest())
        with self.assertRaisesRegex(VerificationError, "output SHA-256"):
            ecosystems.replay_cold_packet(self.packet("print('ko')\n", "ok\n"))
        with self.assertRaisesRegex(VerificationError, "rc=3"):
            ecosystems.replay_cold_packet(
                self.packet("print('ok')\nraise SystemExit(3)\n", "ok\n")
            )

    def test_nanoda_control_is_recounted(self) -> None:
        """An accepted hostile mutant must fail even if the totals look right."""
        ecosystems.verify_nanoda_control()

        def damage(data: Any) -> None:
            hostile = next(
                r for r in data["results"] if not r["category"].startswith("neutral_")
            )
            hostile["accepted"] = True

        self.assert_damage_detected(
            ecosystems.verify_nanoda_control,
            "nanoda-negative-control.json",
            damage,
            "NanoDa negative control",
        )

    def dataset(self, rows: list[dict[str, str]]) -> Path:
        payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
        (self.tmp / "samples.jsonl").write_bytes(payload)
        self.script("samples.sha256", hashlib.sha256(payload).hexdigest())
        return self.tmp

    @staticmethod
    def balanced_rows() -> list[dict[str, str]]:
        names = [e for e, n in ecosystems.EVAL_ECOSYSTEMS.items() for _ in range(n)]
        return [
            {
                "id": str(i),
                "ecosystem": name,
                "target": "FAITHFUL" if i % 2 else "DEFECTIVE",
                "nl_claim": "one two",
            }
            for i, name in enumerate(names)
        ]

    def test_eval_dataset(self) -> None:
        rows = self.balanced_rows()
        result = ecosystems.verify_eval_dataset(self.dataset(rows))
        self.assertEqual(result["inspect_eval_samples"], 52)
        with self.assertRaisesRegex(VerificationError, "benchmark balance"):
            ecosystems.verify_eval_dataset(
                self.dataset([rows[0] | {"target": "FAITHFUL"}, *rows[1:]])
            )
        with self.assertRaisesRegex(VerificationError, "distinct benchmark samples"):
            ecosystems.verify_eval_dataset(self.dataset([rows[2], *rows[1:]]))
        self.dataset(rows)
        self.script("samples.sha256", "0" * 64)
        with self.assertRaisesRegex(VerificationError, "samples.jsonl SHA-256"):
            ecosystems.verify_eval_dataset(self.tmp)

    def test_smaller_audits_and_calibration(self) -> None:
        ecosystems.verify_ecosystem_audits()
        ecosystems.verify_mutant_calibration()
        self.assert_damage_detected(
            ecosystems.verify_mutant_calibration,
            "planted-mutants-calibration.json",
            lambda d: d["calibration_by_family"]["neon"].update(FP=1),
            "neon calibration",
        )


if __name__ == "__main__":
    unittest.main()
