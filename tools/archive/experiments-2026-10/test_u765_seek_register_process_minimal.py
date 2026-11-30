#!/usr/bin/env python3
"""Paired actual-controller proof for seek-register process factoring."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from prepare_u765_weak_sector_skips import transform as skip_transform
from prepare_u765_timeout_seek_enable import transform as seek_transform
from prepare_u765_seek_register_process_minimal import MOVED_DECLARATIONS, transform as seek_process_transform

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--production-parameters", action="store_true")
    parser.add_argument("--protected-profile", action="store_true")
    args = parser.parse_args()
    assert not args.protected_profile or args.production_parameters
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    raw = args.baseline.read_text()
    candidate = seek_process_transform(skip_transform(seek_transform(raw)))
    anchor = "always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers"
    assert raw.count(anchor) == 1
    raw = raw.replace(anchor, anchor.replace("begin\n", "begin : fdc_test\n", 1))
    anchor = "always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers"
    assert candidate.count(anchor) == 1
    candidate = candidate.replace(anchor, anchor.replace("begin\n", "begin : fdc_test\n", 1))
    fixture = (ROOT / "tests/tb_u765_native_control.sv").read_text()
    fixture = fixture.replace(
        "       candidate.fdc_test.i_timeout_done !== (candidate.fdc_test.i_timeout==0) ||\n       candidate.fdc_test.i_bytes_three !== (17'({candidate.fdc_test.i_bytes_to_read,1'b0})+17'(candidate.fdc_test.i_bytes_to_read))))",
        "       candidate.fdc_test.i_timeout_done !== (candidate.fdc_test.i_timeout==0)))")
    # The candidate move hoists FDC-local state to module scope so the
    # dedicated seek process can own it. Keep baseline hierarchical accesses,
    # and point candidate accesses at the now module-scoped declarations.
    decl_start = raw.find("\t//per-drive data\n")
    decl_end_match = re.search(r"\n\s*// Blocking temporaries", raw[decl_start:])
    declarations = raw[decl_start:decl_start + decl_end_match.start()]
    local_names = set()
    for line in declarations.splitlines():
        line = line.split("//", 1)[0].strip()
        if not line.startswith("reg "):
            continue
        body = re.sub(r"^reg\s*(?:\[[^]]+\])?\s*", "", line).rstrip(";")
        for field in body.split(","):
            match = re.match(r"\s*([A-Za-z_]\w*)", field)
            if match:
                local_names.add(match.group(1))
    for name in local_names:
        fixture = re.sub(r"\bdut\." + re.escape(name) + r"\b", "dut.fdc_test." + name, fixture)
        if name in MOVED_DECLARATIONS:
            fixture = fixture.replace("candidate.fdc_test." + name, "candidate." + name)
    # Compare the maintained predicate to the source relation at every weak
    # state edge. This catches stale updates independent of output goldens.
    monitor = '''\n   if (monitor && candidate.state == candidate.COMMAND_RW_DATA_EXEC_WEAK &&
       candidate.image_edsk[candidate.ds0]) begin
     if ((candidate.i_weak_skips != 2\'d0) !== dut.fdc_test.i_weak_multiple)
       $fatal(1,"Weak-sector skip count differs from legacy predicate");
   end
'''
    fixture = fixture.replace("   checks++;", monitor + "   checks++;", 1)
    enum_body = re.search(r"typedef enum\s*\{(.*?)\} state_t;", raw, re.S)[1]
    enum_names = [name.strip() for name in re.sub(r"//[^\n]*", "", enum_body).split(",") if name.strip()]
    enum_values = {name: index for index, name in enumerate(enum_names)}
    for name, index in enum_values.items():
        fixture = re.sub(r"\b(?:dut|candidate)\." + re.escape(name) + r"\b", "32'd" + str(index), fixture)
    generated = {
        "u765.sv": raw,
        "u765_byte_predicate.sv": re.sub(
            r"\bu765_dpram\b", "u765_byte_predicate_dpram",
            re.sub(r"\bmodule u765\b", "module u765_byte_predicate", candidate)),
        "track_time_rom.sv": (ROOT / "src/fpga/core/track_time_rom.sv").read_text(),
        "tb_u765_native_control.sv": fixture,
    }
    for name, text in generated.items():
        (out / name).write_text(text)
    result = {
        "state": "running", "native": True,
        "productionParameters": args.production_parameters,
        "protectedProfile": args.protected_profile,
        "sourceSHA256": {str(args.baseline): sha(args.baseline),
                         str(ROOT / "tests/tb_u765_native_control.sv"): sha(ROOT / "tests/tb_u765_native_control.sv"),
                         str(ROOT / "src/fpga/core/track_time_rom.sv"): sha(ROOT / "src/fpga/core/track_time_rom.sv")},
        "transformSHA256": {"weakSkips": sha(ROOT / "tools/prepare_u765_weak_sector_skips.py"),
                            "timeoutSeek": sha(ROOT / "tools/prepare_u765_timeout_seek_enable.py"),
                            "seekProcess": sha(ROOT / "tools/prepare_u765_seek_register_process.py")},
        "runnerSHA256": sha(Path(__file__)),
        "verilatorSHA256": sha(Path(shutil.which("verilator")).resolve()),
        "generatedSHA256": {name: sha(out / name) for name in generated},
        "limits": "Paired actual U765 controller/scanner/RAM, synthetic finite media and modeled SD host; binary ideal simulation, not full DSK/APF/device/physical qualification. No production adoption.",
    }
    try:
        with tempfile.TemporaryDirectory(prefix="spectrumdeck-fdc-weak-multiplier-proof-") as tmp:
            work = Path(tmp)
            for name in generated:
                shutil.copy2(out / name, work / name)
            command = ["verilator", "--binary", "--timing", "-Wno-fatal", "--top-module",
                       "tb_u765_native_control", "--Mdir", str(work / "obj"), *generated]
            if args.production_parameters:
                command[1:1] = ["-GCYCLE_PARAM=1800", "-GSPEEDLOCK_PARAM=1"]
            if args.protected_profile:
                command[1:1] = ["-GPROTECTED_PROFILE=1"]
            logs = []
            for cmd in [command, [str(work / "obj/Vtb_u765_native_control")]]:
                run = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=180)
                logs.append(run.stdout + run.stderr)
                (out / "run.log").write_text("\n".join(logs))
                if run.returncode:
                    raise RuntimeError("paired controller proof failed")
            assert "PASS native FDC" in logs[-1]
            result["state"] = "passed-native-controller-media-fixture"
            result["output"] = "\n".join(logs)
            result["mediaSHA256"] = {}
            for media in work.glob("media-*.hex"):
                shutil.copy2(media, out / media.name)
                result["mediaSHA256"][media.name] = sha(out / media.name)
    except Exception as exc:
        result.update(state="failed", error=str(exc))
        raise
    finally:
        (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("state", "output")}, indent=2))


if __name__ == "__main__":
    main()
