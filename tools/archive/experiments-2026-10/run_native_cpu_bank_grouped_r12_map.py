#!/usr/bin/env python3
"""Run exactly one guarded r12 map and dependent read-only audits on the VM."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path

QUARTUS = Path("/home/taualpha/intelFPGA_lite/25.1std/quartus/bin")
ACTIVE = {"quartus_map", "quartus_fit", "quartus_sta", "quartus_cdb", "quartus_sh", "quartus_stp"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def active_quartus():
    names = subprocess.run(["ps", "-eo", "comm"], text=True, capture_output=True, check=True).stdout.splitlines()
    return [name.strip() for name in names if name.strip() in ACTIVE]


def mem_available():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable missing")


def hash_tree(root, folders):
    result = {}
    for folder in folders:
        p = root / folder
        if p.exists():
            for q in p.rglob("*"):
                if q.is_file() and q.name != "status.json":
                    result[str(q.relative_to(root))] = sha(q)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--archive-tool", type=Path, required=True)
    ap.add_argument("--supplement-tool", type=Path, required=True)
    ap.add_argument("--weak-predicate-audit", action="store_true")
    ap.add_argument("--allow-parallel-quartus", action="store_true",
                    help="User-authorized isolated run alongside already-active Quartus jobs; memory guard still applies.")
    ap.add_argument("--archive-output", type=Path, default=Path("/tmp/spectrumdeck-native-cpu-bank-grouped-r12-results.tar.gz"))
    a = ap.parse_args()
    root = a.root.resolve()
    archive = a.archive.resolve()
    assert not root.exists(), root
    assert archive.is_file()
    root.mkdir(parents=True)
    available = mem_available()
    jobs = active_quartus()
    assert available > 1_073_741_824, available
    assert not jobs or a.allow_parallel_quartus, jobs
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(root)
    manifest_path = root / "build/quartus-input-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    input_hashes = manifest["sourceSHA256"]
    for name, digest in input_hashes.items():
        assert sha(root / name) == digest, name
    launch = {"state": "map-only-running", "startedAtUTC": now(), "root": str(root),
              "archiveSHA256": sha(archive), "manifestSHA256": sha(manifest_path),
              "inputCount": len(input_hashes), "availableMemoryBytesBeforeLaunch": available,
              "activeQuartusJobsBeforeLaunch": jobs,
              "parallelQuartusUserAuthorized": a.allow_parallel_quartus,
              "measuredMapAndAuditReference": "r9 map 923s; first audit 1,141s and supplement 273s, sequential total about26m11s from launch; estimate25–40m for one map plus audits.",
              "scope": "Exactly one isolated map-only Quartus run and dependent read-only audits; no fit, assembly, deployment or production-source update."}
    (root / "launch.json").write_text(json.dumps(launch, indent=2) + "\n")

    stage = root / "stage-map"
    stage.mkdir()
    status = {"state": "running", "stage": "map", "pid": os.getpid(), "startedAtUTC": now(),
              "command": [str(QUARTUS / "quartus_map"), "--read_settings_files=on", "--write_settings_files=off", "ap_core"],
              "availableBytesBeforeLaunch": available, "inputManifestSHA256": sha(manifest_path),
              "limits": "Map only; map exit is not timing closure, fit or release acceptance."}
    (stage / "status.json").write_text(json.dumps(status, indent=2) + "\n")
    start = time.monotonic()
    code = 1
    try:
        with (stage / "tool.log").open("w") as log:
            code = subprocess.run(status["command"], cwd=root / "src/fpga", stdout=log,
                                  stderr=subprocess.STDOUT, check=False).returncode
        assert code == 0
        text = (stage / "tool.log").read_text(errors="replace")
        assert "Analysis & Synthesis was successful" in text
        assert not any(line.startswith("Error ") for line in text.splitlines())
        status["state"] = "completed"
        status["completedAtUTC"] = now()
        status["elapsedSeconds"] = round(time.monotonic() - start, 2)
        status["reportSHA256"] = hash_tree(root, ["stage-map", "src/fpga/output_files"])
    except Exception as exc:
        status.update(state="failed", completedAtUTC=now(), returnCode=code, error=str(exc),
                      elapsedSeconds=round(time.monotonic() - start, 2))
        status["reportSHA256"] = hash_tree(root, ["stage-map", "src/fpga/output_files"])
        (stage / "status.json").write_text(json.dumps(status, indent=2) + "\n")
        raise
    (stage / "status.json").write_text(json.dumps(status, indent=2) + "\n")

    assert not active_quartus(), active_quartus()
    audit = root / "map-audit-worker"
    audit.mkdir()
    audit_status = {"state": "running", "startedAtUTC": now(), "pid": os.getpid(),
                    "sourceManifestSHA256": sha(manifest_path),
                    "purpose": "Read-only map, effective constraints/coverage, clock and PAD audits."}
    (audit / "status.json").write_text(json.dumps(audit_status, indent=2) + "\n")
    try:
        for tool, executable in [("audit_native_fullcore_map.tcl", "quartus_sta"),
                                 ("audit_native_fullcore_clocks.tcl", "quartus_sta"),
                                 ("audit_native_fullcore_pad.tcl", "quartus_cdb")]:
            log = audit / (tool + ".log")
            cmd = [str(QUARTUS / executable), "-t", str(root / tool)]
            with log.open("w") as out:
                subprocess.run(cmd, cwd=root / "src/fpga", stdout=out, stderr=subprocess.STDOUT, check=True)
            assert not any(line.startswith("Error ") for line in log.read_text(errors="replace").splitlines()), tool
            for name, digest in input_hashes.items():
                assert sha(root / name) == digest, name
        audit_status["state"] = "completed"
    except Exception as exc:
        audit_status.update(state="failed", error=str(exc))
        raise
    finally:
        audit_status["completedAtUTC"] = now()
        audit_status["reportSHA256"] = hash_tree(root, ["map-audit-worker", "map-audit", "map-clock-review", "map-pad-powerup-review"])
        (audit / "status.json").write_text(json.dumps(audit_status, indent=2) + "\n")

    assert not active_quartus(), active_quartus()
    supplement = ["python3", str(a.supplement_tool), "--root", str(root)]
    if a.weak_predicate_audit:
        supplement.append("--weak-predicate-audit")
    subprocess.run(supplement, check=True)
    launch.update(state="map-and-audits-completed", completedAtUTC=now(),
                  mapElapsedSeconds=status["elapsedSeconds"], auditState=audit_status["state"])
    (root / "launch.json").write_text(json.dumps(launch, indent=2) + "\n")
    archive_path = a.archive_output.resolve()
    subprocess.run(["python3", str(a.archive_tool), "--root", str(root),
                    "--archive", str(archive_path)], check=True)
    print(json.dumps({"launch": launch, "resultArchiveSHA256": sha(archive_path)}, indent=2))


if __name__ == "__main__":
    main()
