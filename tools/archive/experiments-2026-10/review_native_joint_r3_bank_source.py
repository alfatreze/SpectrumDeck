#!/usr/bin/env python3
"""Verify isolated R3 CPU-bank candidate inputs before a diagnostic map."""
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "research/companion/diagnostic-target"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parent = json.loads((EV / "native-joint-r2-preparation.json").read_text())
    prep = json.loads((EV / "native-joint-r3-bank-preparation-20261028.json").read_text())
    candidate = Path(prep["candidate"])
    parent_root = Path(parent["candidate"])
    assert prep["state"] == "prepared-isolated-map-candidate-needs-source-and-resource-gates"
    assert sha(Path(prep["archive"])) == prep["archiveSHA256"]
    assert sha(Path(parent["archive"])) == parent["archiveSHA256"]
    assert len(parent["sourceSHA256"]) == len(prep["sourceSHA256"]) == 224
    for name, digest in parent["sourceSHA256"].items():
        assert sha(parent_root / name) == digest, f"R2 frozen input drift: {name}"
    for name, digest in prep["sourceSHA256"].items():
        assert sha(candidate / name) == digest, f"R3 candidate input drift: {name}"
    changed = sorted(name for name in prep["sourceSHA256"]
                     if prep["sourceSHA256"][name] != parent["sourceSHA256"][name])
    assert changed == [
        "MEASUREMENT_ONLY.json",
        "src/fpga/core/T80/T80.vhd",
        "src/fpga/core/T80/T80_Pack.vhd",
        "src/fpga/core/T80/T80_Reg.vhd",
    ], changed
    manifest_path = candidate / "build/quartus-input-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    assert manifest["sourceSHA256"] == prep["sourceSHA256"]
    assert sha(manifest_path) == prep["sourceManifestSHA256"]
    meta = json.loads((candidate / "MEASUREMENT_ONLY.json").read_text())
    assert meta["notForDeployment"] is True
    assert meta["cpuExperiment"]["noPipelineOrClockChange"] is True

    # Retain the measured R2 baseline's full-core source and physical reviews.
    inherited = {
        "native-joint-r2-source-gates.json": "source-firmware-IP-constraint-identity-reviewed-pending-map",
        "native-joint-r2-map-review.json": "reviewed-for-measurement-fit-not-timing-acceptance",
    }
    for name, state in inherited.items():
        review = json.loads((EV / name).read_text())
        assert review["state"] == state, (name, review.get("state"))
    physical = json.loads((EV / "native-joint-r2-physical-triage.json").read_text())
    assert physical["state"] == "physical-timing-not-closed-initial-triage-complete"
    assert physical["verifiedFrozenInputs"] == 224

    # Firmware, ROM, project, pin/clock and constraints are byte-identical to R2.
    identity_files = [
        "src/fpga/ap_core.qsf", "src/fpga/core/core_constraints.sdc",
        "src/fpga/apf/apf_constraints.sdc", "src/fpga/core/core_top.sv",
        "src/fpga/core/PLL.v", "src/firmware/firmware.hex",
        "src/fpga/core/gs105b.mif", "build/firmware/build-manifest.json",
    ]
    for name in identity_files:
        assert (candidate / name).read_bytes() == (parent_root / name).read_bytes(), name
    rom = json.loads((EV / "native-fullcore-firmware-rebuild.json").read_text())
    assert rom["state"] == "passed-byte-identical-frozen-ROM"
    firmware = candidate / "src/firmware/firmware.hex"
    assert sha(firmware) == rom["romSHA256"]
    expected = [int(v, 16) for v in firmware.read_text().split()]
    assert len(expected) == 4096 and all(len(v) == 8 for v in firmware.read_text().split())
    top = (candidate / "src/fpga/core/core_top.sv").read_text()
    assert '.MEM_INIT_FILE("../../firmware/firmware.hex")' in top
    # The Quartus-generated RAM-to-MIF correspondence can only be checked after map;
    # gs105b.mif is an unrelated machine ROM and must not be compared to this firmware.

    result = {
        "state": "passed-source-firmware-project-constraint-identity-review-pending-map",
        "candidateArchiveSHA256": prep["archiveSHA256"],
        "sourceManifestSHA256": prep["sourceManifestSHA256"],
        "inputCount": 224,
        "changedInputs": changed,
        "identityFilesComparedByteForByteToR2": identity_files,
        "firmwareRebuildProofSHA256": sha(EV / "native-fullcore-firmware-rebuild.json"),
        "firmwareSHA256": sha(firmware),
        "romWords": len(expected),
        "firmwareInitializerWords": 4096,
        "coreTopReferencesFirmwareHex": True,
        "inheritedR2Reviews": inherited,
        "R2PhysicalState": physical["state"],
        "constraints": "R2 frozen SDC unchanged; no new false/max/min/multicycle/clock-group exceptions in candidate inputs.",
        "limits": "R3 has not been mapped. CPU QoR, fitted clocks/packing, CDC/reset/electrical I/O and full timing remain unqualified; no assembly/deployment.",
        "reviewerSHA256": sha(Path(__file__)),
    }
    output = EV / "native-joint-r3-bank-source-gates-20261028.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
