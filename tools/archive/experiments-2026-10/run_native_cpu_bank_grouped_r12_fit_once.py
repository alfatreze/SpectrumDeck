#!/usr/bin/env python3
"""Run one guarded r12 physical fit only after the frozen map review passes."""
import argparse
import hashlib
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

QUARTUS = Path("/home/taualpha/intelFPGA_lite/25.1std/quartus/bin")
ACTIVE = {"quartus_map", "quartus_fit", "quartus_sta", "quartus_cdb", "quartus_sh", "quartus_stp"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preflight():
    rows = subprocess.run(["ps", "-eo", "comm"], text=True, capture_output=True, check=True).stdout.splitlines()
    jobs = [x.strip() for x in rows if x.strip() in ACTIVE]
    mem = int(next(x for x in Path("/proc/meminfo").read_text().splitlines()
                   if x.startswith("MemAvailable:")).split()[1]) * 1024
    return mem, jobs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest_path = root / "build/quartus-input-manifest.json"
    expected = json.loads(manifest_path.read_text())["sourceSHA256"]

    def verify_inputs():
        for rel, digest in expected.items():
            assert sha(root / rel) == digest, "Frozen drift: " + rel

    verify_inputs()
    launch = json.loads((root / "launch.json").read_text())
    review = json.loads((root / "map-review.json").read_text())
    assert launch["state"] == "map-and-audits-completed"
    assert review["state"] == "reviewed-for-measurement-fit-not-timing-acceptance"
    assert review["inputCount"] == len(expected)
    assert review["sourceManifestSHA256"] == sha(manifest_path)
    assert review["mappedROM"]["all4096WordsMatch"]
    assert sha(root / review["mappedROM"]["MIFRelativePath"]) == review["mappedROM"]["MIFSHA256"]
    assert review["RAMClockPins"] == 926 and review["RAMGroups"] == 29
    for folder in ["stage-map", "map-audit-worker", "map-audit-supplement"]:
        status = json.loads((root / folder / "status.json").read_text())
        assert status["state"] == "completed", (folder, status)
        for rel, digest in status["reportSHA256"].items():
            assert sha(root / rel) == digest, rel
    assert not (root / "stage-fit").exists(), "A fit was already attempted; preserve it, do not retry."

    out = root / "r12-fit-once"
    out.mkdir(exist_ok=False)
    status = {"state": "preflight", "pid": os.getpid(), "startedAtUTC": datetime.now(timezone.utc).isoformat(),
              "mapReviewSHA256": sha(root / "map-review.json"),
              "manifestSHA256": sha(manifest_path),
              "runtimeReferenceReported": "Latest measured full-core fit 2h33m42; prior 3h04m39; historical 1h27m35–4h41 plus audit/placement variability.",
              "limits": "Exactly one isolated diagnostic fit on the reviewed frozen map candidate; no assembly or deployment."}

    def save():
        (out / "status.json").write_text(json.dumps(status, indent=2) + "\n")

    mem, jobs = preflight()
    assert mem > 1_073_741_824, mem
    assert not jobs, jobs
    verify_inputs()
    (root / "stage-fit").mkdir(exist_ok=False)
    fit = root / "stage-fit"
    cmd = [str(QUARTUS / "quartus_fit"), "--read_settings_files=on", "--write_settings_files=off", "ap_core"]
    stage = {"state": "running", "stage": "fit", "pid": os.getpid(),
             "startedAtUTC": datetime.now(timezone.utc).isoformat(), "command": cmd,
             "availableBytesBeforeLaunch": mem, "activeQuartusJobsBeforeLaunch": jobs,
             "inputManifestSHA256": sha(manifest_path), "mapReviewSHA256": sha(root / "map-review.json"),
             "limits": "Physical measurement only. Fit completion is not timing closure, assembly or deployment."}
    (fit / "status.json").write_text(json.dumps(stage, indent=2) + "\n")
    status.update(state="fit-running", availableBytesBeforeLaunch=mem, fitCommand=cmd)
    save()
    start = time.monotonic()
    try:
        with (fit / "tool.log").open("w") as log:
            subprocess.run(cmd, cwd=root / "src/fpga", stdout=log, stderr=subprocess.STDOUT, check=True)
        verify_inputs()
        text = (fit / "tool.log").read_text(errors="replace")
        assert "Fitter was successful" in text or "Full compilation was successful" in text
        stage["state"] = "completed"
    except Exception as exc:
        stage.update(state="failed", error=str(exc))
    finally:
        stage["completedAtUTC"] = datetime.now(timezone.utc).isoformat()
        stage["elapsedSeconds"] = round(time.monotonic() - start, 2)
        stage["reportSHA256"] = {str(p.relative_to(root)): sha(p)
                                 for folder in [fit, root / "src/fpga/output_files"]
                                 for p in folder.rglob("*") if p.is_file() and p.suffix in [".rpt", ".summary", ".log"]}
        (fit / "status.json").write_text(json.dumps(stage, indent=2) + "\n")
        status.update(state="fit-completed" if stage["state"] == "completed" else "fit-failed",
                      fitStatus=stage, completedAtUTC=datetime.now(timezone.utc).isoformat())
        save()
    print(json.dumps(status, indent=2), flush=True)
    if stage["state"] != "completed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
