"""Host unit tests for tools/jtag_pocket.py (SDEKSAV1 verifier, JTAG parsers, pad masks)."""
import struct
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import jtag_pocket as jp


def build_sdeksav1_slot(generation: int, global_bytes: bytes, profiles: list[bytes]) -> bytes:
    assert len(global_bytes) == 16
    payload = bytearray(global_bytes)
    payload.extend(struct.pack("<B3B", len(profiles), 0, 0, 0))
    for prof in profiles:
        assert len(prof) == jp.SAVE_PROFILE_BYTES
        payload.extend(prof)
    plen = len(payload)
    pcrc = jp.crc32_ieee(bytes(payload))
    hdr_prefix = struct.pack("<8sHHIII", jp.SAVE_MAGIC, jp.SAVE_VERSION, 0, generation, plen, pcrc)
    hcrc = jp.crc32_ieee(hdr_prefix)
    hdr = hdr_prefix + struct.pack("<II", hcrc, 0)
    slot = bytearray(b"\xFF" * jp.SAVE_GEN_BYTES)
    slot[: len(hdr)] = hdr
    slot[jp.SAVE_HDR_BYTES : jp.SAVE_HDR_BYTES + plen] = payload
    return bytes(slot)


def build_profile(game_uuid: uuid.UUID, preset_id: int) -> bytes:
    buf = bytearray(jp.SAVE_PROFILE_BYTES)
    buf[0:16] = game_uuid.bytes
    buf[16] = preset_id
    # Bind Up -> Key Q, A -> Kemp Fire 1
    buf[20:24] = struct.pack("<4B", 1, 0, 10, 0)
    buf[36:40] = struct.pack("<4B", 2, 0, 4, 0)
    # Action 0 -> SPACE [Pulse]
    buf[60:64] = struct.pack("<4B", 1, 1, 35, 0)
    buf[64:69] = b"SPACE"
    return bytes(buf)


class JtagPocketTests(unittest.TestCase):
    def test_sdeksav1_decode_dual_gen_and_recovery(self):
        gid = uuid.UUID("7f3b9a20-4c18-5d42-9c10-500000000099")
        g1 = bytes([0, 0, 1, 0, 0, 0, 0, 0, 0] + [0] * 7)
        g2 = bytes([1, 1, 1, 1, 0, 0, 0, 0, 4] + [0] * 7)
        slot_a = build_sdeksav1_slot(1, g1, [build_profile(gid, 1)])
        slot_b = build_sdeksav1_slot(2, g2, [build_profile(gid, 4)])

        # Both valid -> Slot B (higher generation 2) wins.
        info = jp.decode_controls_sav(slot_a + slot_b)
        self.assertEqual(info["status"], "OK")
        self.assertEqual(info["activeSlot"], "B")
        self.assertEqual(info["activeGeneration"], 2)
        self.assertEqual(info["global"]["borderMode"], "Borderless (256x192)")
        self.assertEqual(info["global"]["escapeMode"], "Select (600ms)")
        self.assertEqual(info["profiles"][0]["preset"], "QAOP + Space")
        self.assertEqual(info["profiles"][0]["bindings"]["Up"], "Key Q")
        self.assertEqual(info["profiles"][0]["bindings"]["A"], "Kemp Fire 1")

        # Corrupt Slot B payload -> falls back to Slot A with RECOVERED_PREV.
        bad_b = bytearray(slot_b)
        bad_b[jp.SAVE_HDR_BYTES + 1] ^= 0xFF
        rec = jp.decode_controls_sav(slot_a + bytes(bad_b))
        self.assertEqual(rec["status"], "RECOVERED_PREV")
        self.assertEqual(rec["activeSlot"], "A")
        self.assertEqual(rec["activeGeneration"], 1)

        # Single valid slot + blank (0xFF) partner -> OK (first save).
        first = jp.decode_controls_sav(slot_a + b"\xFF" * jp.SAVE_GEN_BYTES)
        self.assertEqual(first["status"], "OK")
        self.assertEqual(first["activeSlot"], "A")

    def test_jtagconfig_parser(self):
        sample = (
            "1) USB-BlasterII [1-2]\n"
            "  02B050DD   5CE(BA4|FA4)\n"
        )
        parsed = jp.parse_jtagconfig_output(sample)
        self.assertTrue(parsed["pocketDetected"])
        self.assertEqual(parsed["cables"][0]["devices"][0]["idcode"], "0x02B050DD")

        empty = jp.parse_jtagconfig_output("No JTAG hardware available\n")
        self.assertFalse(empty["pocketDetected"])
        self.assertEqual(empty["cables"], [])

    def test_pad_spec_and_telemetry_decode(self):
        mask = jp.parse_pad_spec("start+select")
        self.assertEqual(mask, (1 << 15) | (1 << 14))
        self.assertEqual(jp.parse_pad_spec("release"), 0)
        with self.assertRaises(ValueError):
            jp.parse_pad_spec("invalid_btn")

        word = (2 << 30) | (1 << 29) | (1 << 28) | (1 << 26) | (1 << 25) | mask
        tel = jp.decode_telemetry_word(word)
        self.assertEqual(tel["gfxMode"], "OVERLAY")
        self.assertTrue(tel["fwInputRouterEn"])
        self.assertTrue(tel["saveBramReady"])
        self.assertTrue(tel["uiSuppressKemp"])
        self.assertCountEqual(tel["padPressed"], ["start", "select"])


if __name__ == "__main__":
    unittest.main()
