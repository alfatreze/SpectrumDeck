"""Tests for tools/check_map_gate.py using preserved Quartus 25.1 reports + injected mutants."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "check_map_gate.py"
CORE_MAP = ROOT / "build/native-cpu-bank-read-r6-retrieved-complete/src/fpga/output_files/ap_core.map.rpt"
DIAG_MAP = ROOT / "build/diagnostic-signaltap-v13-assembled/project/output_files/diagnostic.map.rpt"
CORE_STA = ROOT / "research/companion/memory32k/completed-fit-stage/src/fpga/output_files/ap_core.sta.rpt"

UNINFERRED_RE = re.compile(
    r'^\s*Info\s*\((?:276007|276004)\):\s*RAM logic\s*"([^"]+)"\s*is uninferred',
    re.MULTILINE,
)


class TestCheckMapGate(unittest.TestCase):
    def run_gate(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(TOOL), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_preserved_core_map_and_sta_pass(self) -> None:
        self.assertTrue(CORE_MAP.is_file())
        self.assertTrue(CORE_STA.is_file())
        baseline = sorted(set(UNINFERRED_RE.findall(CORE_MAP.read_text(errors="replace"))))
        with tempfile.TemporaryDirectory(prefix="sd_mapgate_ok_") as td:
            bpath = Path(td) / "uninferred.json"
            bpath.write_text(json.dumps(baseline))
            res = self.run_gate(
                "--map", str(CORE_MAP),
                "--sta", str(CORE_STA),
                "--profile", "core",
                "--baseline-uninferred", str(bpath),
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("OK: map-gate profile=core", res.stdout)

    def test_preserved_diagnostic_map_passes(self) -> None:
        self.assertTrue(DIAG_MAP.is_file())
        res = self.run_gate("--map", str(DIAG_MAP), "--profile", "diagnostic")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("OK: map-gate profile=diagnostic", res.stdout)

    def test_kills_five_structural_mutants_and_ignores_noisy_332054(self) -> None:
        map_txt = CORE_MAP.read_text(errors="replace")
        sta_txt = CORE_STA.read_text(errors="replace")
        baseline = sorted(set(UNINFERRED_RE.findall(map_txt)))

        with tempfile.TemporaryDirectory(prefix="sd_mapgate_mut_") as td:
            d = Path(td)
            bpath = d / "uninferred.json"
            bpath.write_text(json.dumps(baseline))

            # Noisy Warning (332054) must NOT fail
            noisy_sta = d / "noisy.sta.rpt"
            noisy_sta.write_text(
                sta_txt + '\nWarning (332054): set_output_delay is accepted but has some problems\n'
            )
            res = self.run_gate("--map", str(CORE_MAP), "--sta", str(noisy_sta))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            # Mutant 1: CDC ALTSHIFT_TAPS on synch_3 (KB-010)
            m1 = d / "m1.map.rpt"
            m1.write_text(
                map_txt + '\nInfo (276034): Inferred altshift_taps megafunction from the following design logic: "core_top:ic|icb|synch_3:sync"\n'
            )
            r1 = self.run_gate("--map", str(m1))
            self.assertNotEqual(r1.returncode, 0)
            self.assertIn("KB-010", r1.stdout)

            # Mutant 2: Ignored filter / Warning (332174) in STA (KB-027)
            m2 = d / "m2.sta.rpt"
            m2.write_text(
                sta_txt + '\nWarning (332174): Ignored filter at core_constraints.sdc(40): could not be matched with a register\n'
            )
            r2 = self.run_gate("--map", str(CORE_MAP), "--sta", str(m2))
            self.assertNotEqual(r2.returncode, 0)
            self.assertIn("332174", r2.stdout)

            # Mutant 3: Warning (332060) unconstrained clock in STA
            m3 = d / "m3.sta.rpt"
            m3.write_text(
                sta_txt + '\nWarning (332060): Node: ic|clk_mystery was determined to be a clock but was found without an associated clock assignment.\n'
            )
            r3 = self.run_gate("--map", str(CORE_MAP), "--sta", str(m3))
            self.assertNotEqual(r3.returncode, 0)
            self.assertIn("332060", r3.stdout)

            # Mutant 4: New uninferred RAM node not in baseline allowlist
            m4 = d / "m4.map.rpt"
            m4.write_text(
                map_txt + '\nInfo (276007): RAM logic "core_top:ic|unexpected_huge_ram|mem" is uninferred due to asynchronous read logic File: foo.sv Line: 10\n'
            )
            r4 = self.run_gate("--map", str(m4), "--baseline-uninferred", str(bpath))
            self.assertNotEqual(r4.returncode, 0)
            self.assertIn("unexpected_huge_ram", r4.stdout)

            # Mutant 5: Block memory bits exceeding Cyclone V 3,153,920 bit ceiling
            m5 = d / "m5.map.rpt"
            m5.write_text(re.sub(r"(; Total block memory bits\s+;\s*)[0-9,]+", r"\g<1>3200000", map_txt))
            r5 = self.run_gate("--map", str(m5))
            self.assertNotEqual(r5.returncode, 0)
            self.assertIn("budget exceeded", r5.stdout)


if __name__ == "__main__":
    unittest.main()
