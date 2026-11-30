#!/usr/bin/env python3
"""Freeze the R11 CPU + R18 FDC hybrid for proof review and one guarded map."""
import hashlib
import json
import re
import shutil
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "research/companion/diagnostic-target"
R11_PATH = EV / "native-cpu-bank-grouped-r11-preparation.json"
R12_PATH = EV / "native-cpu-bank-grouped-r12-preparation.json"
R18_PATH = EV / "native-cpu-bank-grouped-r18-preparation.json"
CPU_FILE = "src/fpga/core/T80/T80.vhd"
FDC_FILE = "src/fpga/core/u765.sv"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_prep(path):
    data = json.loads(path.read_text())
    assert data["inputCount"] == 224, path
    candidate = Path(data["candidate"])
    assert candidate.is_dir(), candidate
    for name, digest in data["sourceSHA256"].items():
        assert sha(candidate / name) == digest, (path, name)
    return data, candidate


def validate_firmware_contract(candidate):
    """Reject a frozen source set whose ROM initializer metadata is stale."""
    build_manifest_path = candidate / "build/firmware/build-manifest.json"
    input_manifest_path = candidate / "build/quartus-input-manifest.json"
    firmware_path = candidate / "src/firmware/firmware.hex"
    top_path = candidate / "src/fpga/core/core_top.sv"

    build_manifest = json.loads(build_manifest_path.read_text())
    input_manifest = json.loads(input_manifest_path.read_text())
    firmware_sha = sha(firmware_path)
    capacity = build_manifest.get("romBytes")
    if type(capacity) is not int or capacity not in (16384, 32768):
        raise ValueError(f"Unsupported supervisor ROM capacity in {build_manifest_path}: {capacity!r}")
    if build_manifest.get("resetVector") != 0:
        raise ValueError("Supervisor reset vector must remain zero")
    if build_manifest.get("firmwareHexSHA256") != firmware_sha:
        raise ValueError(
            "Firmware build manifest SHA does not match the bundled initializer: "
            f"expected {build_manifest.get('firmwareHexSHA256')}, found {firmware_sha}"
        )

    source = top_path.read_text()
    rom = re.search(
        r'sprom\s*#\(\s*\.aw\((\d+)\),\s*\.dw\(32\),\s*'
        r'\.MEM_INIT_FILE\("../../firmware/firmware.hex"\)\s*\)\s*pico_rom\s*\(',
        source,
    )
    if not rom or (4 << int(rom.group(1))) != capacity:
        raise ValueError(
            "Supervisor ROM depth in core_top.sv does not match build-manifest.json: "
            f"aw={rom.group(1) if rom else 'unrecognized'}, capacity={capacity}"
        )
    words = firmware_path.read_text().split()
    if len(words) != capacity // 4 or any(not re.fullmatch(r"[0-9a-fA-F]{8}", word) for word in words):
        raise ValueError(
            f"Firmware initializer must contain {capacity // 4} complete 32-bit words; found {len(words)}"
        )

    if input_manifest.get("firmware", {}).get("firmwareHexSHA256") != firmware_sha:
        raise ValueError("Quartus input manifest firmware SHA does not match the bundled initializer")
    input_sources = input_manifest.get("sourceSHA256", {})
    for relative, expected in (("src/firmware/firmware.hex", firmware_sha),
                               ("build/firmware/build-manifest.json", sha(build_manifest_path))):
        if input_sources.get(relative) != expected:
            raise ValueError(f"Quartus input source hash is stale for {relative}")


def main():
    r11, c11 = load_prep(R11_PATH)
    r12, c12 = load_prep(R12_PATH)
    r18, c18 = load_prep(R18_PATH)
    assert set(r11["sourceSHA256"]) == set(r12["sourceSHA256"]) == set(r18["sourceSHA256"])

    # The selected CPU delta is only R11's T80 process; the selected FDC
    # delta is R18's U765 transformation. All other frozen inputs must match
    # the R12 parent, or this preparation is unsafe to map.
    d_11_18 = sorted(name for name in r11["sourceSHA256"]
                     if r11["sourceSHA256"][name] != r18["sourceSHA256"][name])
    d_12_18 = sorted(name for name in r12["sourceSHA256"]
                     if r12["sourceSHA256"][name] != r18["sourceSHA256"][name])
    assert d_11_18 == [CPU_FILE, FDC_FILE], d_11_18
    assert d_12_18 == [FDC_FILE], d_12_18

    # R19 copies all common inputs from R18. Validate the ROM/module/manifest
    # contract before allocating or archiving a new candidate directory.
    validate_firmware_contract(c18)

    proof = json.loads((EV / "native-cpu-bank-grouped-r11-proof.json").read_text())
    assert proof["state"] == "passed-grouped-priority-r11-paired-actual-T80"
    fdc_proofs = [ROOT / "build/u765-seek-register-process-minimal-proof-standard-20261026/results.json",
                  ROOT / "build/u765-seek-register-process-minimal-proof-protected-20261026/results.json"]
    fdc_rows = [json.loads(path.read_text()) for path in fdc_proofs]
    assert all(row["state"] == "passed-native-controller-media-fixture" for row in fdc_rows)
    assert fdc_rows[0]["protectedProfile"] is False
    assert fdc_rows[1]["productionParameters"] and fdc_rows[1]["protectedProfile"]

    out = Path(tempfile.mkdtemp(prefix="spectrumdeck-native-cpu-bank-grouped-r19-", dir=ROOT / "build"))
    for name in r12["sourceSHA256"]:
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(c18 / name, dest)
    shutil.copy2(c11 / CPU_FILE, out / CPU_FILE)

    after = {name: sha(out / name) for name in r12["sourceSHA256"]}
    changed = sorted(name for name in after if after[name] != r12["sourceSHA256"][name])
    assert changed == [CPU_FILE, FDC_FILE], changed
    assert after[CPU_FILE] == r11["sourceSHA256"][CPU_FILE]
    assert after[FDC_FILE] == r18["sourceSHA256"][FDC_FILE]

    manifest_path = out / "build/quartus-input-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(c18 / "build/quartus-input-manifest.json", manifest_path)
    manifest = json.loads(manifest_path.read_text())
    manifest["sourceSHA256"] = after
    manifest["candidateChanges"].append(
        "r19 diagnostic hybrid combines only R11's proven T80 grouped-priority CPU source with R18's proven U765 weak-skip/seek-process FDC source. "
        "R11 mapped CPU flags improved by +0.671ns/+0.558ns versus the frozen joint-r2 parent, while R18 brought timeout-to-seek within its 0.8ns comparison cap. "
        "The combined mapping interaction is unknown and must pass the unchanged all-corner review. No clock, SDC, firmware, or cycle-latency change is intended.")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    extras = ["build/quartus-input-manifest.json"]
    for name in ["audit_native_fullcore_map.tcl", "audit_native_fullcore_clocks.tcl",
                 "audit_fdc_consumers.tcl", "audit_cpu_consumers.tcl", "audit_native_fullcore_pad.tcl",
                 "audit_fdc_weak_predicate.tcl"]:
        shutil.copy2(c18 / name, out / name)
        extras.append(name)

    archive = out.with_suffix(".tar.gz")
    with tarfile.open(archive, "w:gz") as tar:
        for name in list(after) + extras:
            tar.add(out / name, arcname=name)

    prep = {
        "state": "prepared-r19-hybrid-map-pending-vm-idle",
        "candidate": str(out),
        "archive": str(archive),
        "archiveSHA256": sha(archive),
        "inputCount": len(after),
        "sourceSHA256": after,
        "sourceManifestSHA256": sha(manifest_path),
        "changedInputs": changed,
        "parent": "R12 grouped-priority source candidate",
        "sourceComposition": {
            "cpu": {"candidate": str(c11), "source": CPU_FILE,
                    "sourceSHA256": after[CPU_FILE], "preparationSHA256": sha(R11_PATH),
                    "proofSHA256": sha(EV / "native-cpu-bank-grouped-r11-proof.json")},
            "fdc": {"candidate": str(c18), "source": FDC_FILE,
                    "sourceSHA256": after[FDC_FILE], "preparationSHA256": sha(R18_PATH),
                    "proofs": {str(path.relative_to(ROOT)): sha(path) for path in fdc_proofs}},
        },
        "comparisonEvidence": {
            "r11ReviewSHA256": sha(EV / "native-cpu-bank-grouped-r11-map-rejected.json"),
            "r18ReviewSHA256": sha(EV / "native-cpu-bank-grouped-r18-map-rejected.json"),
            "r11MainFlagsSlow0GainNs": 0.671,
            "r11MainFlagsSlow85GainNs": 0.558,
            "r18MainFlagsSlow0RegressionNs": 0.818,
            "r18MainFlagsSlow85RegressionNs": 0.877,
            "r18TimeoutSeekSlow0Ns": 1.920,
            "r18TimeoutSeekSlow85Ns": 2.331,
            "note": "Independent mapped results motivate this hybrid; combined QoR is unknown. No additive timing prediction is claimed.",
        },
        "runtimeReference": "Latest comparable map R18 1,241.94s; map plus general audits and focused consumer audit measured about33m36s. Estimate30–45m with variability.",
        "limits": "No Quartus job started by this preparation. Require VM idle and >1GiB available before one isolated map-only run; inspect all-four-corner CPU/FDC, effective constraints, coverage, clocks, RAM/ROM/PAD/resources. No fit unless every preset map gate passes; no assembly/deployment.",
        "prepareToolSHA256": sha(Path(__file__)),
    }
    result_path = EV / "native-cpu-bank-grouped-r19-preparation.json"
    result_path.write_text(json.dumps(prep, indent=2) + "\n")
    print(json.dumps({key: prep[key] for key in ["state", "candidate", "archive", "archiveSHA256",
                                                      "sourceManifestSHA256", "changedInputs",
                                                      "runtimeReference"]}, indent=2))


if __name__ == "__main__":
    main()
