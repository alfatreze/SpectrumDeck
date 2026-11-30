#!/usr/bin/env python3
"""Freeze r18: r13 grouped CPU/FDC candidate with a decrementing weak ratio."""
import hashlib
import json
import shutil
import tarfile
import tempfile
from pathlib import Path

from prepare_u765_weak_sector_skips import transform as skip_transform
from prepare_u765_timeout_seek_enable import transform as seek_transform
from prepare_u765_seek_register_process_minimal import transform as seek_process_transform

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "research/companion/diagnostic-target"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parent_prep = json.loads((EV / "native-cpu-bank-grouped-r13-preparation.json").read_text())
    parent = ROOT / "build/native-cpu-bank-grouped-r13-map-retrieved"
    parent_bundle = Path(parent_prep["candidate"])
    assert parent_prep["inputCount"] == 224
    for name, digest in parent_prep["sourceSHA256"].items():
        assert sha(parent / name) == digest, name
    proof_paths = [ROOT / "build/u765-seek-register-process-minimal-proof-standard-20261026/results.json",
                   ROOT / "build/u765-seek-register-process-minimal-proof-protected-20261026/results.json"]
    proofs = [json.loads(path.read_text()) for path in proof_paths]
    assert all(row["state"] == "passed-native-controller-media-fixture" for row in proofs)
    assert proofs[0]["protectedProfile"] is False
    assert proofs[1]["productionParameters"] and proofs[1]["protectedProfile"]

    out = Path(tempfile.mkdtemp(prefix="spectrumdeck-native-cpu-bank-grouped-r18-", dir=ROOT / "build"))
    for name in parent_prep["sourceSHA256"]:
        dst = out / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(parent / name, dst)
    rel = "src/fpga/core/u765.sv"
    (out / rel).write_text(seek_process_transform(skip_transform(seek_transform((parent / rel).read_text()))))
    after = {name: sha(out / name) for name in parent_prep["sourceSHA256"]}
    changed = sorted(name for name in after if after[name] != parent_prep["sourceSHA256"][name])
    assert changed == [rel], changed

    manifest_path = out / "build/quartus-input-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(parent / "build/quartus-input-manifest.json", manifest_path)
    manifest = json.loads(manifest_path.read_text())
    manifest["sourceSHA256"] = after
    manifest["candidateChanges"].append(
        "r18 combines the r13 weak-sector skip-count candidate with a dedicated sequential process for the 32-bit seek-position register. "
        "It preserves each original state, branch-priority and CE edge condition while separating seek writes from the controller assignment tree. "
        "Native standard and protected-profile differential proofs pass. No added state cycle, clock, SDC or firmware change.")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    extras = ["build/quartus-input-manifest.json"]
    for name in ["audit_native_fullcore_map.tcl", "audit_native_fullcore_clocks.tcl",
                 "audit_fdc_consumers.tcl", "audit_cpu_consumers.tcl", "audit_native_fullcore_pad.tcl"]:
        shutil.copy2(parent_bundle / name, out / name)
        extras.append(name)
    audit = (ROOT / "tools/audit_fdc_weak_predicate.tcl").read_text()
    audit = audit.replace("i_weak_multiple", "i_weak_skips")
    audit = audit.replace("weak_multiple", "weak_skips")
    audit = audit.replace("if {[get_collection_size $weak] != 1} {error \"Expected one mapped weak-sector predicate register\"}",
                          "if {[get_collection_size $weak] != 2} {error \"Expected two mapped weak-sector skip-count registers\"}")
    (out / "audit_fdc_weak_predicate.tcl").write_text(audit)
    extras.append("audit_fdc_weak_predicate.tcl")

    archive = out.with_suffix(".tar.gz")
    with tarfile.open(archive, "w:gz") as tar:
        for name in list(after) + extras:
            tar.add(out / name, arcname=name)
    prep = {
        "state": "prepared-r18-map-only-pending-vm-readiness",
        "candidate": str(out), "archive": str(archive), "archiveSHA256": sha(archive),
        "inputCount": len(after), "sourceSHA256": after,
        "sourceManifestSHA256": sha(manifest_path), "changedInputs": changed,
        "parentPreparationSHA256": sha(EV / "native-cpu-bank-grouped-r13-preparation.json"),
        "parentRejectedReviewSHA256": sha(EV / "native-cpu-bank-grouped-r13-map-rejected.json"),
        "proofs": {str(path.relative_to(ROOT)): sha(path) for path in proof_paths},
        "transformSHA256": {"weakSkips": sha(ROOT / "tools/prepare_u765_weak_sector_skips.py"),
                            "timeoutSeek": sha(ROOT / "tools/prepare_u765_timeout_seek_enable.py"),
                            "seekProcess": sha(ROOT / "tools/prepare_u765_seek_register_process.py"),
                            "proofRunner": sha(ROOT / "tools/test_u765_seek_register_process.py")},
        "prepareToolSHA256": sha(Path(__file__)),
        "auditSHA256": sha(out / "audit_fdc_weak_predicate.tcl"),
        "runtimeReference": "R17 map1,199.37s, map/clock/PAD audits385.9s and focused CPU/FDC/weak-predicate audits430s; active work about33m36s. Estimate30–45m with map and placement variability.",
        "limits": "Map only. Recheck memory, active jobs and all hashes before exactly one run. Map success is not timing closure; no fit, assembly, deployment or production RTL adoption."
    }
    (EV / "native-cpu-bank-grouped-r18-preparation.json").write_text(json.dumps(prep, indent=2) + "\n")
    print(json.dumps({k: prep[k] for k in ["state", "candidate", "archive", "archiveSHA256", "inputCount", "sourceManifestSHA256", "changedInputs", "runtimeReference"]}, indent=2))

if __name__ == "__main__":
    main()
