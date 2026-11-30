#!/usr/bin/env python3
"""Freeze a T80-bank experiment on the measured native-joint-r2 candidate.

Copies the immutable R2 input snapshot, applies only the proven T80 bank
transform, refreshes its source manifest, and archives a new isolated package.
It never edits the workspace source tree or invokes Quartus.
"""
import hashlib, json, shutil, tarfile, tempfile
from pathlib import Path
from prepare_t80_joint_r2_bank import cpu_transform, pack_transform, reg_transform

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "research/companion/diagnostic-target"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parent_record = json.loads((EVIDENCE / "native-joint-r2-preparation.json").read_text())
    parent = Path(parent_record["candidate"])
    assert sha(Path(parent_record["archive"])) == parent_record["archiveSHA256"]
    parent_manifest = parent_record["sourceSHA256"]
    assert len(parent_manifest) == 224
    for name, expected in parent_manifest.items():
        assert sha(parent / name) == expected, name

    proof = json.loads((EVIDENCE / "native-joint-r3-cpu-bank-proof-20261028.json").read_text())
    assert proof["state"] == "passed-r2-paired-behavior"
    assert proof["baselineSHA256"] == {
        name: parent_manifest[f"src/fpga/core/T80/{name}"]
        for name in ["T80_Pack.vhd", "T80_ALU.vhd", "T80_MCode.vhd", "T80_Reg.vhd", "T80.vhd", "T80pa.vhd"]
    }

    out = Path(tempfile.mkdtemp(prefix="spectrumdeck-native-joint-r3-bank-", dir=ROOT / "build"))
    shutil.copytree(parent, out, dirs_exist_ok=True)
    t80 = out / "src/fpga/core/T80"
    pack = pack_transform((t80 / "T80_Pack.vhd").read_text())
    reg = reg_transform((t80 / "T80_Reg.vhd").read_text())
    reg = __import__("re").sub(r"\bT80_Reg\b", "T80_Reg_WB", reg)
    cpu = cpu_transform((t80 / "T80.vhd").read_text())
    cpu = cpu.replace("entity work.T80_Reg", "entity work.T80_Reg_WB")
    (t80 / "T80_Pack.vhd").write_text(pack)
    (t80 / "T80_Reg.vhd").write_text(reg)
    (t80 / "T80.vhd").write_text(cpu)

    meta_path = out / "MEASUREMENT_ONLY.json"
    meta = json.loads(meta_path.read_text())
    meta["cpuExperiment"] = {
        "change": "R2-based per-bank ID16 increment/decrement reuse, selected through resolved RegAddrA",
        "proof": "native-joint-r3-cpu-bank-proof-20261028.json",
        "noPipelineOrClockChange": True,
        "notForDeployment": True
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")

    current = dict(parent_manifest)
    for name in ["MEASUREMENT_ONLY.json", "src/fpga/core/T80/T80_Pack.vhd",
                 "src/fpga/core/T80/T80_Reg.vhd", "src/fpga/core/T80/T80.vhd"]:
        current[name] = sha(out / name)
    manifest_path = out / "build/quartus-input-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["sourceSHA256"] = current
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    assert len(current) == 224 and all(sha(out / name) == value for name, value in current.items())

    archive = ROOT / "build/native-joint-r3-bank-inputs-20261028.tar.gz"
    assert not archive.exists(), "Preserve all previous archives"
    with tarfile.open(archive, "w:gz") as tar:
        for path in sorted(out.rglob("*")):
            if path.is_file(): tar.add(path, arcname=str(path.relative_to(out)))
    source_manifest_sha = sha(manifest_path)
    record = {
        "state": "prepared-isolated-map-candidate-needs-source-and-resource-gates",
        "candidate": str(out), "archive": str(archive), "archiveSHA256": sha(archive),
        "parentPreparation": str(EVIDENCE / "native-joint-r2-preparation.json"),
        "parentArchiveSHA256": parent_record["archiveSHA256"],
        "inputCount": len(current), "sourceSHA256": current,
        "sourceManifestSHA256": source_manifest_sha,
        "changedInputs": [name for name in current if current[name] != parent_manifest[name]],
        "cpuProof": str(EVIDENCE / "native-joint-r3-cpu-bank-proof-20261028.json"),
        "cpuProofSHA256": sha(EVIDENCE / "native-joint-r3-cpu-bank-proof-20261028.json"),
        "preparationToolSHA256": sha(Path(__file__)),
        "transformToolSHA256": sha(ROOT / "tools/prepare_t80_joint_r2_bank.py"),
        "limits": "Immutable R2-derived full-core measurement candidate. Not mapped or fit. No assembly/deployment or timing-closure claim."
    }
    (EVIDENCE / "native-joint-r3-bank-preparation-20261028.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({k: record[k] for k in ["state", "candidate", "archive", "archiveSHA256", "inputCount", "sourceManifestSHA256", "changedInputs"]}, indent=2))


if __name__ == "__main__":
    main()
