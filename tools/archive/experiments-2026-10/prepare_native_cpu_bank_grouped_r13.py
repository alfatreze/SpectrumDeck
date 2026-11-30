#!/usr/bin/env python3
"""Freeze r13: r12 CPU plus the proved weak-sector decode register."""
import hashlib
import json
import shutil
import tarfile
import tempfile
from pathlib import Path

from prepare_u765_weak_sector_predicate import transform as fdc_transform

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "research/companion/diagnostic-target"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    prior = json.loads((EV / "native-cpu-bank-grouped-r12-preparation.json").read_text())
    parent = Path(prior["candidate"])
    assert prior["state"] == "prepared-grouped-priority-r12-map-only"
    for name, digest in prior["sourceSHA256"].items():
        assert sha(parent / name) == digest, name
    proof_paths = [ROOT / "build/u765-weak-sector-proof-standard-8/results.json",
                   ROOT / "build/u765-weak-sector-proof-protected/results.json"]
    proof_rows = [json.loads(path.read_text()) for path in proof_paths]
    assert all(row["state"] == "passed-native-controller-media-fixture" for row in proof_rows)
    assert proof_rows[0]["protectedProfile"] is False
    assert proof_rows[1]["productionParameters"] and proof_rows[1]["protectedProfile"]
    out = Path(tempfile.mkdtemp(prefix="spectrumdeck-native-cpu-bank-grouped-r13-", dir=ROOT / "build"))
    for name in prior["sourceSHA256"]:
        dst = out / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(parent / name, dst)
    rel = "src/fpga/core/u765.sv"
    (out / rel).write_text(fdc_transform((parent / rel).read_text()))
    after = {name: sha(out / name) for name in prior["sourceSHA256"]}
    assert {name for name in after if after[name] != prior["sourceSHA256"][name]} == {rel}
    manifest_path = out / "build/quartus-input-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(parent / "build/quartus-input-manifest.json", manifest_path)
    manifest = json.loads(manifest_path.read_text())
    manifest["sourceSHA256"] = after
    manifest["candidateChanges"].append(
        "r13 retains r12 grouped CPU priority and caches exact 2x/3x/4x EDSK weak-sector relation in one derived FDC predicate, captured with requested count and recomputed on each weak-sector skip. No added state cycle, clock, SDC, firmware or timing exception.")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    extras = ["build/quartus-input-manifest.json"]
    for name in ["audit_native_fullcore_map.tcl", "audit_native_fullcore_clocks.tcl",
                 "audit_fdc_consumers.tcl", "audit_cpu_consumers.tcl", "audit_native_fullcore_pad.tcl"]:
        shutil.copy2(parent / name, out / name)
        extras.append(name)
    weak_audit = ROOT / "tools/audit_fdc_weak_predicate.tcl"
    shutil.copy2(weak_audit, out / weak_audit.name)
    extras.append(weak_audit.name)
    archive = out.with_suffix(".tar.gz")
    with tarfile.open(archive, "w:gz") as tar:
        for name in list(after) + extras:
            tar.add(out / name, arcname=name)
    prep = {
        "state": "prepared-r13-map-only-pending-vm-readiness",
        "candidate": str(out), "archive": str(archive), "archiveSHA256": sha(archive),
        "inputCount": len(after), "sourceSHA256": after,
        "sourceManifestSHA256": sha(manifest_path),
        "changedInputs": sorted(name for name in after if after[name] != prior["sourceSHA256"][name]),
        "parentPreparationSHA256": sha(EV / "native-cpu-bank-grouped-r12-preparation.json"),
        "frozenProofs": {str(path.relative_to(ROOT)): sha(path) for path in proof_paths},
        "transformSHA256": sha(ROOT / "tools/prepare_u765_weak_sector_predicate.py"),
        "weakAuditSHA256": sha(weak_audit),
        "prepareToolSHA256": sha(Path(__file__)),
        "limits": "One isolated diagnostic map only after VM idle and all inputs/gates reverified; no fit, assembly, deployment or production source update.",
    }
    (EV / "native-cpu-bank-grouped-r13-preparation.json").write_text(json.dumps(prep, indent=2) + "\n")
    print(json.dumps({key: prep[key] for key in ("state", "candidate", "archive", "archiveSHA256", "inputCount", "sourceManifestSHA256", "changedInputs")}, indent=2))


if __name__ == "__main__":
    main()
