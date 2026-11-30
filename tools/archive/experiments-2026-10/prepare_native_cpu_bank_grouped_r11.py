#!/usr/bin/env python3
"""Freeze the r11 grouped-priority bank-read CPU map candidate."""
import hashlib
import json
import shutil
import tarfile
import tempfile
from pathlib import Path

from prepare_t80_bank_reused_onehot_grouped import cpu_transform

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "research/companion/diagnostic-target"
PROOF_DIR = ROOT / "build/native-cpu-bank-grouped-r11-proof-retrieved"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    oracle = json.loads((EV / "native-cpu-bank-grouped-r11-priority.json").read_text())
    assert oracle["state"] == "passed" and oracle["cases"] == 1_048_576
    proof = json.loads((EV / "native-cpu-bank-grouped-r11-proof.json").read_text())
    assert proof["state"] == "passed-grouped-priority-r11-paired-actual-T80"
    assert sha(ROOT / "build/native-cpu-bank-grouped-r11-proof-results.tar.gz") == proof["resultsArchiveSHA256"]
    assert sha(ROOT / "build/native-cpu-bank-grouped-r11-proof-input.tar.gz") == proof["inputArchiveSHA256"]
    assert sha(ROOT / "tools/prepare_t80_bank_reused_onehot_grouped.py") == proof["transformSHA256"]
    assert sha(ROOT / "tools/test_t80_bank_reused_onehot_grouped_cpu.py") == proof["runnerSHA256"]
    for name in ["block", "extended", "ports", "instruction", "interrupt"]:
        row = proof["profiles"][name]
        result = json.loads((PROOF_DIR / name / "results.json").read_text())
        assert result["state"] == "passed" and result["fixture"] == name and not result["negative"]
        assert row["WZCaptureCounts"][0] == row["WZCaptureCounts"][1]
        assert "PASS paired actual T80" in result["output"]
    negative = json.loads((PROOF_DIR / "negative-instruction/results.json").read_text())
    assert negative["state"] == "failed" and negative["negative"]
    assert "Combined CPU WZ mismatch" in negative["output"]

    parent = json.loads((EV / "native-joint-r2-preparation.json").read_text())
    bank = json.loads((EV / "native-cpu-bank-onehot-r7-preparation.json").read_text())
    baseline = Path(parent["candidate"])
    bankroot = Path(bank["candidate"])
    for rel, digest in parent["sourceSHA256"].items():
        assert sha(baseline / rel) == digest, rel
    for rel, digest in bank["sourceSHA256"].items():
        assert sha(bankroot / rel) == digest, rel

    out = Path(tempfile.mkdtemp(prefix="spectrumdeck-native-cpu-bank-grouped-r11-", dir=ROOT / "build"))
    for rel in bank["sourceSHA256"]:
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bankroot / rel, dst)
    rel = "src/fpga/core/T80/T80.vhd"
    (out / rel).write_text(cpu_transform((baseline / rel).read_text()))
    after = {name: sha(out / name) for name in bank["sourceSHA256"]}
    assert {name for name in after if after[name] != bank["sourceSHA256"][name]} == {rel}
    assert {name for name in after if after[name] != parent["sourceSHA256"][name]} == {
        "src/fpga/core/T80/T80.vhd", "src/fpga/core/T80/T80_Reg.vhd", "src/fpga/core/T80/T80_Pack.vhd"}

    manifest_path = out / "build/quartus-input-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bankroot / "build/quartus-input-manifest.json", manifest_path)
    manifest = json.loads(manifest_path.read_text())
    manifest["sourceSHA256"] = after
    manifest["candidateChanges"][-1] = (
        "r11 keeps the first four ID16 read cases parallel and uses a serial priority tail for cases five through seven; "
        "retains r7 bank-reused increment/decrement and direct one-hot bank SOP. No state, clock, SDC, firmware or timing exception changes.")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    extras = ["build/quartus-input-manifest.json"]
    for name in ["audit_native_fullcore_map.tcl", "audit_native_fullcore_clocks.tcl",
                 "audit_fdc_consumers.tcl", "audit_cpu_consumers.tcl", "audit_native_fullcore_pad.tcl"]:
        shutil.copy2(bankroot / name, out / name)
        extras.append(name)
    archive = out.with_suffix(".tar.gz")
    with tarfile.open(archive, "w:gz") as tar:
        for name in list(after) + extras:
            tar.add(out / name, arcname=name)
    prep = {"state": "prepared-grouped-priority-r11-map-only", "candidate": str(out),
            "archive": str(archive), "archiveSHA256": sha(archive), "inputCount": len(after),
            "sourceSHA256": after, "sourceManifestSHA256": sha(manifest_path),
            "changedInputs": sorted(name for name in after if after[name] != parent["sourceSHA256"][name]),
            "relativeToR10ChangedInput": rel, "proofSHA256": sha(EV / "native-cpu-bank-grouped-r11-proof.json"),
            "parentPreparationSHA256": sha(EV / "native-joint-r2-preparation.json"),
            "limits": "One isolated map plus dependent read-only audits only after source gates pass; no fit, assembly, deployment or production RTL update."}
    (EV / "native-cpu-bank-grouped-r11-preparation.json").write_text(json.dumps(prep, indent=2) + "\n")
    gates = {"state": "source-FW-IP-constraints-reviewed-map-pending", "inputCount": len(after),
             "changedInputs": prep["changedInputs"], "manifestSHA256": prep["sourceManifestSHA256"],
             "constraints": "Strict unchanged vendor exceptions; no new SDC or timing exceptions.",
             "preselectedGates": "At least +0.8ns main register-file setup gain at both slow corners vs archived joint-r2; no other focused CPU/FDC regression >0.8ns; focused holds nonnegative; no new combinational-boundary FFs; unchanged RAM/ROM/clocks/PAD; <=2000 additional combinational ALUTs vs 23,528 baseline.",
             "runtimeReference": "Latest full-core fit 2h33m42; prior 3h04m39; historical 1h27m35–4h41 plus audits and placement variability. This is not a map estimate.",
             "limits": "Map-only candidate; any failed preselected gate rejects with no fit."}
    (EV / "native-cpu-bank-grouped-r11-source-gates.json").write_text(json.dumps(gates, indent=2) + "\n")
    print(json.dumps({k: prep[k] for k in ["candidate", "archive", "archiveSHA256", "inputCount", "sourceManifestSHA256", "changedInputs"]}, indent=2))


if __name__ == "__main__":
    main()
