#!/usr/bin/env python3
"""Complete read-only r13 audits alongside active Quartus work when authorized."""
import argparse
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

QUARTUS = Path("/home/taualpha/intelFPGA_lite/25.1std/quartus/bin")
ACTIVE = {"quartus_map", "quartus_fit", "quartus_sta", "quartus_cdb", "quartus_sh", "quartus_stp"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mem_available():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable missing")


def active_quartus():
    names = subprocess.run(["ps", "-eo", "comm"], text=True, capture_output=True, check=True).stdout.splitlines()
    return [name.strip() for name in names if name.strip() in ACTIVE]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--supplement-tool", type=Path, required=True)
    parser.add_argument("--archive-tool", type=Path, required=True)
    parser.add_argument("--archive-output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    map_status = json.loads((root / "stage-map/status.json").read_text())
    assert map_status["state"] == "completed", map_status
    inputs = json.loads((root / "build/quartus-input-manifest.json").read_text())["sourceSHA256"]
    assert len(inputs) == 224
    for name, digest in inputs.items():
        assert sha(root / name) == digest, name
    available = mem_available()
    assert available > 1_073_741_824, available
    active = active_quartus()
    status_dir = root / "map-audit-worker"
    status_dir.mkdir(exist_ok=False)
    status = {"state": "running", "startedAtUTC": datetime.now(timezone.utc).isoformat(),
              "availableMemoryBytesAtStart": available, "activeQuartusProcessesAtStart": active,
              "parallelQuartusUserAuthorized": True, "inputManifestSHA256": sha(root / "build/quartus-input-manifest.json"),
              "purpose": "Read-only map, constraint/coverage, clock and PAD audits against completed r13 map database."}
    status_path = status_dir / "status.json"
    def save():
        status_path.write_text(json.dumps(status, indent=2) + "\n")
    def verify_inputs():
        for name, digest in inputs.items():
            assert sha(root / name) == digest, name
    save()
    start = time.monotonic()
    try:
        for tool, executable in [("audit_native_fullcore_map.tcl", "quartus_sta"),
                                 ("audit_native_fullcore_clocks.tcl", "quartus_sta"),
                                 ("audit_native_fullcore_pad.tcl", "quartus_cdb")]:
            log_path = status_dir / (tool + ".log")
            with log_path.open("w") as log:
                subprocess.run([str(QUARTUS / executable), "-t", str(root / tool)],
                               cwd=root / "src/fpga", stdout=log, stderr=subprocess.STDOUT, check=True)
            text = log_path.read_text(errors="replace")
            assert "Ignored -post_map option" not in text, tool
            assert not any(line.startswith("Error (") for line in text.splitlines()), tool
            verify_inputs()
        status.update(state="completed", elapsedSeconds=round(time.monotonic() - start, 2))
    except Exception as exc:
        status.update(state="failed", error=str(exc), elapsedSeconds=round(time.monotonic() - start, 2))
        raise
    finally:
        status["completedAtUTC"] = datetime.now(timezone.utc).isoformat()
        status["reportSHA256"] = {str(path.relative_to(root)): sha(path) for path in status_dir.rglob("*") if path.is_file() and path.name != "status.json"}
        save()
    supplement = ["python3", str(args.supplement_tool.resolve()), "--root", str(root),
                  "--weak-predicate-audit", "--allow-parallel-quartus"]
    subprocess.run(supplement, check=True)
    launch = json.loads((root / "launch.json").read_text())
    launch.update(state="map-and-audits-completed", completedAtUTC=datetime.now(timezone.utc).isoformat(),
                  mapElapsedSeconds=map_status["elapsedSeconds"], auditState="completed",
                  parallelAuditsUserAuthorized=True)
    (root / "launch.json").write_text(json.dumps(launch, indent=2) + "\n")
    subprocess.run(["python3", str(args.archive_tool.resolve()), "--root", str(root),
                    "--archive", str(args.archive_output.resolve())], check=True)
    print(json.dumps({"state": "map-and-audits-completed", "root": str(root),
                      "mapElapsedSeconds": map_status["elapsedSeconds"],
                      "auditElapsedSeconds": status["elapsedSeconds"],
                      "resultArchiveSHA256": sha(args.archive_output.resolve())}, indent=2))


if __name__ == "__main__":
    main()
