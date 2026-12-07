#!/usr/bin/env python3
"""Host JTAG driver (via Quartus VM) and controls.sav (SDEKSAV1) persistence verifier.

Supports:
  - probe:       Check USB Blaster & Cyclone V E A4 (0x02B050DD, KB-163) via VM jtagconfig.
  - flash:       Program a .sof bitstream over JTAG for ~2s Pocket reload (KB-157, KB-243).
  - verify-save: Decode and verify both A/B CRC32 slots of controls.sav (SDEKSAV1 v1),
                 resolving 16-byte game_id UUIDs to titles via index.bin when available.
  - id / status / pad / io / m4-smoke:
                 Drive SpectrumDeck's ENABLE_JTAG_DEBUG Virtual JTAG tap via quartus_stp
                 (KB-246) for hands-free button injection and live hardware telemetry.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import subprocess
import sys
import time
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import catalog as cat  # noqa: E402

SSH_HOST = "taualpha@127.0.0.1"
SSH_PORT = "2222"
SSH_KEY = "/Users/abel.santos/.ssh/taualpha_vm_ed25519"
QUARTUS_BIN = "/home/taualpha/intelFPGA_lite/25.1std/quartus/bin"
CYCLONE_V_A4_IDCODE = "02B050DD"
JTAG_MAGIC_ID = 0x53444A31  # "SDJ1"

SAVE_MAGIC = b"SDEKSAV1"
SAVE_TOTAL_BYTES = 16384
SAVE_GEN_BYTES = 8192
SAVE_HDR_BYTES = 32
SAVE_VERSION = 1
SAVE_MAX_PROFILES = 24
SAVE_PROFILE_BYTES = 124  # 16 id + 1 preset + 3 pad + 10*4 binds + 4*16 actions

ESCAPE_MODES = {0: "Start + Select (300ms)", 1: "Select (600ms)", 2: "L + Start (300ms)"}
BORDER_MODES = {0: "Bordered (320x240)", 1: "Borderless (256x192)"}
PRESET_NAMES = {
    0: "Kempston",
    1: "Sinclair 1",
    2: "Sinclair 2",
    3: "Cursor",
    4: "QAOP + Space",
    5: "Custom",
}
BIND_KINDS = {0: "Unbound", 1: "ZX Key", 2: "Kempston", 3: "Layer Shift"}
BIND_BEHAVIORS = {0: "Hold", 1: "Pulse", 2: "Toggle"}
KEMP_NAMES = ["Right", "Left", "Down", "Up", "Fire 1", "Fire 2"]
BUTTON_NAMES = ["Up", "Down", "Left", "Right", "A", "B", "X", "Y", "L", "R"]
PAD_BITS = {
    "up": 0,
    "down": 1,
    "left": 2,
    "right": 3,
    "a": 4,
    "b": 5,
    "x": 6,
    "y": 7,
    "l": 8,
    "r": 9,
    "select": 14,
    "start": 15,
}
GFX_MODES = {0: "GUEST", 1: "LIBRARY", 2: "OVERLAY", 3: "RESERVED"}

# Matches src/companion/sd_input_router.c sd_zx_key_name() ordering (8 rows x 5 keys).
ZX_KEY_NAMES = [
    "CAPS", "Z", "X", "C", "V",
    "A", "S", "D", "F", "G",
    "Q", "W", "E", "R", "T",
    "1", "2", "3", "4", "5",
    "0", "9", "8", "7", "6",
    "P", "O", "I", "U", "Y",
    "ENTER", "L", "K", "J", "H",
    "SPACE", "SYM", "M", "N", "B",
]


def crc32_ieee(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def parse_pad_spec(spec: str) -> int:
    """Parse a button combo like 'start+select' or 'a,up' into a 16-bit Pocket pad mask."""
    if not spec or spec.strip().lower() in ("none", "release", "0"):
        return 0
    mask = 0
    for token in re.split(r"[+,\s]+", spec.strip().lower()):
        if not token:
            continue
        if token not in PAD_BITS:
            valid = ", ".join(sorted(PAD_BITS))
            raise ValueError(f"unknown button {token!r} (valid: {valid})")
        mask |= 1 << PAD_BITS[token]
    return mask


def decode_binding(raw: bytes) -> dict:
    kind, behavior, code, flags = struct.unpack("<4B", raw)
    if kind == 0:
        text = "Unbound"
    elif kind == 2:
        kname = KEMP_NAMES[code] if code < len(KEMP_NAMES) else f"Bit{code}"
        text = f"Kemp {kname}"
    elif kind == 1:
        kname = ZX_KEY_NAMES[code] if code < len(ZX_KEY_NAMES) else f"Key#{code}"
        mods = ("CS+" if flags & 1 else "") + ("SS+" if flags & 2 else "")
        text = f"Key {mods}{kname}"
    else:
        text = "Layer Shift"
    if behavior in (1, 2):
        text += f" [{BIND_BEHAVIORS[behavior]}]"
    return {
        "kind": BIND_KINDS.get(kind, f"Unknown({kind})"),
        "behavior": BIND_BEHAVIORS.get(behavior, f"Unknown({behavior})"),
        "code": code,
        "flags": flags,
        "text": text,
    }


def _decode_save_slot(raw: bytes, slot_idx: int, titles_by_id: dict[bytes, str]) -> dict:
    base = slot_idx * SAVE_GEN_BYTES
    chunk = raw[base : base + SAVE_GEN_BYTES]
    name = "A" if slot_idx == 0 else "B"
    if len(chunk) < SAVE_HDR_BYTES:
        return {"slot": name, "valid": False, "reason": "truncated"}
    if all(b == 0xFF for b in chunk[:8]):
        return {"slot": name, "valid": False, "blank": True, "reason": "blank (0xFF)"}
    magic = chunk[:8]
    if magic != SAVE_MAGIC:
        return {"slot": name, "valid": False, "blank": False, "reason": f"bad magic {magic!r}"}

    ver, _rsv, gen, plen, pcrc, hcrc, _rsv2 = struct.unpack_from("<HH5I", chunk, 8)
    if ver != SAVE_VERSION:
        return {"slot": name, "valid": False, "blank": False, "reason": f"unsupported version {ver}"}
    if plen < 20 or plen > (SAVE_GEN_BYTES - SAVE_HDR_BYTES):
        return {"slot": name, "valid": False, "blank": False, "reason": f"invalid payload length {plen}"}
    calc_hcrc = crc32_ieee(chunk[:24])
    if calc_hcrc != hcrc:
        return {
            "slot": name,
            "valid": False,
            "blank": False,
            "reason": f"header CRC mismatch (stored=0x{hcrc:08x}, calc=0x{calc_hcrc:08x})",
        }
    payload = chunk[SAVE_HDR_BYTES : SAVE_HDR_BYTES + plen]
    count = payload[16]
    expect_len = 20 + count * SAVE_PROFILE_BYTES
    if count > SAVE_MAX_PROFILES or expect_len != plen:
        return {
            "slot": name,
            "valid": False,
            "blank": False,
            "reason": f"profile count/length mismatch (count={count}, plen={plen}, expect={expect_len})",
        }
    calc_pcrc = crc32_ieee(payload)
    if calc_pcrc != pcrc:
        return {
            "slot": name,
            "valid": False,
            "blank": False,
            "reason": f"payload CRC mismatch (stored=0x{pcrc:08x}, calc=0x{calc_pcrc:08x})",
        }

    g = payload[:16]
    global_cfg = {
        "escapeMode": ESCAPE_MODES.get(g[0], f"Unknown({g[0]})"),
        "borderMode": BORDER_MODES.get(g[1], f"Unknown({g[1]})"),
        "fastTape": bool(g[2]),
        "tapeSound": bool(g[3]),
        "psgMode": g[4],
        "psgStereo": g[5],
        "stereoMix": g[6],
        "cpuSpeed": g[7],
        "defaultPreset": PRESET_NAMES.get(g[8], f"Unknown({g[8]})"),
    }

    profiles = []
    for i in range(count):
        off = 20 + i * SAVE_PROFILE_BYTES
        rec = payload[off : off + SAVE_PROFILE_BYTES]
        gid_bytes = rec[:16]
        preset_id = rec[16]
        binds = {
            BUTTON_NAMES[b]: decode_binding(rec[20 + b * 4 : 24 + b * 4])["text"]
            for b in range(len(BUTTON_NAMES))
        }
        actions = []
        for a in range(4):
            aoff = 60 + a * 16
            abind = decode_binding(rec[aoff : aoff + 4])["text"]
            alabel = rec[aoff + 4 : aoff + 16].split(b"\0", 1)[0].decode("ascii", errors="replace")
            actions.append({"label": alabel, "binding": abind})
        profiles.append(
            {
                "gameId": str(uuid.UUID(bytes=gid_bytes)),
                "title": titles_by_id.get(gid_bytes),
                "preset": PRESET_NAMES.get(preset_id, f"Unknown({preset_id})"),
                "bindings": binds,
                "actions": actions,
            }
        )

    return {
        "slot": name,
        "valid": True,
        "blank": False,
        "version": ver,
        "generation": gen,
        "payloadBytes": plen,
        "global": global_cfg,
        "profileCount": count,
        "profiles": profiles,
    }


def decode_controls_sav(raw: bytes, index_bytes: bytes | None = None) -> dict:
    """Decode and verify a 16 KiB SpectrumDeck controls.sav (SDEKSAV1) image."""
    titles_by_id: dict[bytes, str] = {}
    if index_bytes:
        decoded_idx = cat.decode_catalog(index_bytes)
        for g in decoded_idx["games"]:
            titles_by_id[uuid.UUID(g["id"]).bytes] = g["title"]

    result: dict = {
        "fileBytes": len(raw),
        "expectedBytes": SAVE_TOTAL_BYTES,
        "sizeOk": len(raw) == SAVE_TOTAL_BYTES,
    }
    if len(raw) < SAVE_TOTAL_BYTES:
        result["status"] = "INVALID_SIZE"
        result["slots"] = []
        return result

    slot_a = _decode_save_slot(raw, 0, titles_by_id)
    slot_b = _decode_save_slot(raw, 1, titles_by_id)
    result["slots"] = [slot_a, slot_b]

    if not slot_a["valid"] and not slot_b["valid"]:
        result["status"] = "DEFAULTED"
        result["activeSlot"] = None
        return result

    if slot_a["valid"] and slot_b["valid"]:
        active = slot_b if slot_b["generation"] >= slot_a["generation"] else slot_a
        result["status"] = "OK"
    else:
        active = slot_b if slot_b["valid"] else slot_a
        other = slot_a if active is slot_b else slot_b
        result["status"] = "OK" if other.get("blank") else "RECOVERED_PREV"

    result["activeSlot"] = active["slot"]
    result["activeGeneration"] = active["generation"]
    result["global"] = active["global"]
    result["profiles"] = active["profiles"]
    return result


def parse_jtagconfig_output(text: str) -> dict:
    """Parse Quartus jtagconfig stdout into structured cable/device info."""
    cables = []
    cur = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        m_cable = re.match(r"^(\d+)\)\s+(.+)$", line)
        if m_cable:
            cur = {"index": int(m_cable.group(1)), "name": m_cable.group(2).strip(), "devices": []}
            cables.append(cur)
            continue
        m_dev = re.match(r"^\s+([0-9A-Fa-f]{8})\s+(.+)$", line)
        if m_dev and cur is not None:
            idcode = m_dev.group(1).upper()
            cur["devices"].append(
                {
                    "idcode": f"0x{idcode}",
                    "name": m_dev.group(2).strip(),
                    "isPocketCycloneV": idcode == CYCLONE_V_A4_IDCODE,
                }
            )
    pocket_found = any(d["isPocketCycloneV"] for c in cables for d in c["devices"])
    return {"cables": cables, "pocketDetected": pocket_found, "raw": text.strip()}


def decode_telemetry_word(word: int) -> dict:
    """Decode the 32-bit telemetry word returned by sd_jtag_debug IR=2'b10."""
    pad_mask = word & 0xFFFF
    pressed = [name for name, bit in PAD_BITS.items() if pad_mask & (1 << bit)]
    return {
        "rawHex": f"0x{word:08X}",
        "gfxMode": GFX_MODES.get((word >> 30) & 0x3, "UNKNOWN"),
        "fwInputRouterEn": bool((word >> 29) & 1),
        "saveBramReady": bool((word >> 28) & 1),
        "saveBramLoaded": bool((word >> 27) & 1),
        "guestReleased": bool((word >> 26) & 1),
        "uiSuppressKemp": bool((word >> 25) & 1),
        "jtagPadInjectEn": bool((word >> 24) & 1),
        "fwKempstonHex": f"0x{(word >> 18) & 0x3F:02X}",
        "vkbState": (word >> 16) & 0x3,
        "padMaskHex": f"0x{pad_mask:04X}",
        "padPressed": pressed,
    }


def _ssh_base() -> list[str]:
    return [
        "ssh",
        "-i",
        SSH_KEY,
        "-p",
        SSH_PORT,
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=10",
        SSH_HOST,
    ]


def _run_ssh(cmd: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*_ssh_base(), cmd],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _scp_to_vm(local_path: Path, remote_path: str) -> None:
    subprocess.run(
        [
            "scp",
            "-i",
            SSH_KEY,
            "-P",
            SSH_PORT,
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            str(local_path),
            f"{SSH_HOST}:{remote_path}",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


def _vjtag_run_tcl(tcl_body: str, timeout: int = 45) -> str:
    """Execute a Virtual JTAG Tcl script on the Quartus VM via a temp file (KB-246)."""
    cmd = (
        f"f=$(mktemp /tmp/vjtag_XXXXXX.tcl) && "
        f"trap 'rm -f \"$f\"' EXIT && "
        f"cat >\"$f\" <<'EOF'\n{tcl_body}\nEOF\n"
        f"{QUARTUS_BIN}/quartus_stp -t \"$f\""
    )
    res = _run_ssh(cmd, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"quartus_stp failed (rc={res.returncode}):\n{res.stdout}\n{res.stderr}")
    return res.stdout


def _vjtag_tcl_shift(ir_val: int, dr_val: int, dr_bits: int = 32) -> int:
    """Execute one Virtual JTAG IR+DR shift via quartus_stp on the Quartus VM (KB-246)."""
    dr_hex = f"{dr_val:0{(dr_bits + 3) // 4}X}"
    tcl = f"""
set hw [lindex [get_hardware_names] 0]
if {{$hw eq ""}} {{ puts "ERR:NO_HARDWARE"; exit 2 }}
set dev [lindex [get_device_names -hardware_name $hw] 0]
if {{$dev eq ""}} {{ puts "ERR:NO_DEVICE"; exit 2 }}
open_device -hardware_name $hw -device_name $dev
device_lock -timeout 5000
device_virtual_ir_shift -instance_index 0 -ir_value {ir_val} -no_captured_ir_value
set out [device_virtual_dr_shift -instance_index 0 -dr_value {dr_hex} -length {dr_bits} -value_in_hex]
device_unlock
close_device
puts "VJTAG_DR:$out"
"""
    stdout = _vjtag_run_tcl(tcl, timeout=30)
    m = re.search(r"VJTAG_DR:([0-9A-Fa-f]+)", stdout)
    if not m:
        raise RuntimeError(f"unexpected quartus_stp output:\n{stdout}")
    return int(m.group(1), 16)


def cmd_probe(args: argparse.Namespace) -> int:
    cmd = ["apdt", "jtag", "probe"]
    if args.json:
        cmd.append("--json")
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode


def cmd_flash(args: argparse.Namespace) -> int:
    sof = Path(args.sof).resolve()
    if not sof.is_file():
        print(f"ERROR: SOF file not found: {sof}", file=sys.stderr)
        return 2
    cmd = ["apdt", "jtag", "flash", str(sof)]
    if getattr(args, "json", False):
        cmd.append("--json")
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode


def cmd_verify_save(args: argparse.Namespace) -> int:
    save_path = Path(args.save).resolve()
    if not save_path.is_file():
        print(f"ERROR: controls.sav not found: {save_path}", file=sys.stderr)
        return 2
    index_bytes = None
    index_path = Path(args.index).resolve() if args.index else (save_path.parent / "index.bin")
    if index_path.is_file():
        index_bytes = index_path.read_bytes()

    info = decode_controls_sav(save_path.read_bytes(), index_bytes=index_bytes)
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(f"File: {save_path} ({info['fileBytes']} B, expected {info['expectedBytes']} B)")
        print(f"Status: {info['status']} | Active Slot: {info.get('activeSlot')} | Gen: {info.get('activeGeneration')}")
        for sl in info["slots"]:
            if sl["valid"]:
                print(f"  Slot {sl['slot']}: VALID (gen={sl['generation']}, payload={sl['payloadBytes']} B, profiles={sl['profileCount']})")
            else:
                print(f"  Slot {sl['slot']}: {sl.get('reason', 'INVALID')}")
        if "global" in info:
            g = info["global"]
            print(
                f"Global: escape={g['escapeMode']}, border={g['borderMode']}, "
                f"defaultPreset={g['defaultPreset']}, fastTape={g['fastTape']}, tapeSound={g['tapeSound']}"
            )
            print(f"Profiles ({len(info['profiles'])}/{SAVE_MAX_PROFILES}):")
            for p in info["profiles"]:
                label = f"{p['title']} ({p['gameId']})" if p["title"] else p["gameId"]
                print(f"  - {label}: preset={p['preset']}")
    return 0 if info["status"] in ("OK", "RECOVERED_PREV") else 1


def cmd_id(args: argparse.Namespace) -> int:
    val = _vjtag_tcl_shift(0, 0)
    ok = val == JTAG_MAGIC_ID
    out = {"idHex": f"0x{val:08X}", "expectedHex": f"0x{JTAG_MAGIC_ID:08X}", "ok": ok}
    print(json.dumps(out, indent=2) if args.json else f"VJTAG ID: 0x{val:08X} ({'OK' if ok else 'MISMATCH'})")
    return 0 if ok else 1


def cmd_status(args: argparse.Namespace) -> int:
    word = _vjtag_tcl_shift(2, 0)
    info = decode_telemetry_word(word)
    print(json.dumps(info, indent=2) if args.json else f"Telemetry {info['rawHex']}: mode={info['gfxMode']} router={info['fwInputRouterEn']} saveReady={info['saveBramReady']} saveLoaded={info['saveBramLoaded']} guestReleased={info['guestReleased']} pad={info['padPressed']}")
    return 0


def cmd_pad(args: argparse.Namespace) -> int:
    if args.release:
        _vjtag_tcl_shift(1, 0)
        print("Released JTAG pad override (returned to physical Pocket buttons).")
        return 0
    mask = parse_pad_spec(args.buttons)
    _vjtag_tcl_shift(1, (1 << 16) | mask)
    print(f"Injected pad mask 0x{mask:04X} ({args.buttons})")
    if args.hold_ms > 0:
        time.sleep(args.hold_ms / 1000.0)
        _vjtag_tcl_shift(1, 0)
        print(f"Released after {args.hold_ms} ms.")
    return 0


def cmd_m4_smoke(args: argparse.Namespace) -> int:
    ss_hex = f"{(1 << 16) | parse_pad_spec('start+select'):08X}"
    b_hex = f"{(1 << 16) | parse_pad_spec('b'):08X}"
    tcl = f"""
set hw [lindex [get_hardware_names] 0]
if {{$hw eq ""}} {{ puts "ERR:NO_HARDWARE"; exit 2 }}
set dev [lindex [get_device_names -hardware_name $hw] 0]
if {{$dev eq ""}} {{ puts "ERR:NO_DEVICE"; exit 2 }}
open_device -hardware_name $hw -device_name $dev

proc vj_read {{ir}} {{
    device_lock -timeout 5000
    device_virtual_ir_shift -instance_index 0 -ir_value $ir -no_captured_ir_value
    set out [device_virtual_dr_shift -instance_index 0 -dr_value 00000000 -length 32 -value_in_hex]
    device_unlock
    return $out
}}
proc vj_pad {{hexval}} {{
    device_lock -timeout 5000
    device_virtual_ir_shift -instance_index 0 -ir_value 1 -no_captured_ir_value
    device_virtual_dr_shift -instance_index 0 -dr_value $hexval -length 32 -value_in_hex
    device_unlock
}}

puts "SMOKE_ID:[vj_read 0]"
puts "SMOKE_BEFORE:[vj_read 2]"
vj_pad {ss_hex}
after 700
vj_pad 00000000
after 150
puts "SMOKE_OPENED:[vj_read 2]"
vj_pad {b_hex}
after 150
vj_pad 00000000
after 150
puts "SMOKE_CLOSED:[vj_read 2]"
close_device
"""
    stdout = _vjtag_run_tcl(tcl, timeout=30)
    vals = {}
    for key in ("SMOKE_ID", "SMOKE_BEFORE", "SMOKE_OPENED", "SMOKE_CLOSED"):
        m = re.search(rf"{key}:([0-9A-Fa-f]+)", stdout)
        if not m:
            raise RuntimeError(f"missing {key} in quartus_stp output:\n{stdout}")
        vals[key] = int(m.group(1), 16)

    if vals["SMOKE_ID"] != JTAG_MAGIC_ID:
        print(f"FAIL: Virtual JTAG ID mismatch (got 0x{vals['SMOKE_ID']:08X}, expected 0x{JTAG_MAGIC_ID:08X})")
        return 1
    before = decode_telemetry_word(vals["SMOKE_BEFORE"])
    opened = decode_telemetry_word(vals["SMOKE_OPENED"])
    closed = decode_telemetry_word(vals["SMOKE_CLOSED"])
    print(f"1. Connected SDJ1 | Initial: mode={before['gfxMode']} saveReady={before['saveBramReady']} router={before['fwInputRouterEn']}")
    print(f"2. After Start+Select 700ms: mode={opened['gfxMode']} uiSuppressKemp={opened['uiSuppressKemp']}")
    print(f"3. After B tap: mode={closed['gfxMode']} uiSuppressKemp={closed['uiSuppressKemp']}")
    ok = opened["gfxMode"] == "OVERLAY" and closed["gfxMode"] == "GUEST" and before["saveBramReady"]
    print("M4 JTAG SMOKE:", "PASS" if ok else "CHECK STATE (ensure a game is running before m4-smoke)")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="SpectrumDeck JTAG & controls.sav verification tool")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("probe", help="Check USB Blaster and Pocket Cyclone V IDCODE via Quartus VM")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_probe)

    sf = sub.add_parser("flash", help="Flash a .sof over JTAG for ~2s unattended Pocket reload")
    sf.add_argument("sof", help="Path to local ap_core.sof")
    sf.add_argument("--json", action="store_true")
    sf.set_defaults(func=cmd_flash)

    sv = sub.add_parser("verify-save", help="Decode and CRC-verify controls.sav (SDEKSAV1 A/B store)")
    sv.add_argument("save", help="Path to controls.sav (e.g. /Volumes/Pock/Assets/spectrumdeck/alfatreze.SpectrumDeck/controls.sav)")
    sv.add_argument("--index", help="Optional path to index.bin to resolve game_id titles (auto-detected if sibling)")
    sv.add_argument("--json", action="store_true")
    sv.set_defaults(func=cmd_verify_save)

    si = sub.add_parser("id", help="[ENABLE_JTAG_DEBUG] Verify Virtual JTAG ID (0x53444A31)")
    si.add_argument("--json", action="store_true")
    si.set_defaults(func=cmd_id)

    st = sub.add_parser("status", help="[ENABLE_JTAG_DEBUG] Read live 32-bit hardware telemetry word")
    st.add_argument("--json", action="store_true")
    st.set_defaults(func=cmd_status)

    spad = sub.add_parser("pad", help="[ENABLE_JTAG_DEBUG] Inject or release Pocket pad buttons")
    spad.add_argument("buttons", nargs="?", default="", help="Button combo e.g. 'start+select', 'a', 'down'")
    spad.add_argument("--hold-ms", type=int, default=0, help="Auto-release after N milliseconds")
    spad.add_argument("--release", action="store_true", help="Release JTAG pad override immediately")
    spad.set_defaults(func=cmd_pad)

    sm = sub.add_parser("m4-smoke", help="[ENABLE_JTAG_DEBUG] Automated live M4 overlay & save-BRAM smoke test")
    sm.set_defaults(func=cmd_m4_smoke)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
