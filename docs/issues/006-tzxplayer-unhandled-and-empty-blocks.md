# Issue 006: `tzxplayer.vhd` Unhandled Block Payloads & Zero-Length Underflows

- **Status:** RTL fix applied in `src/fpga/core/tzxplayer.vhd` (`code-review`; pending M6 Quartus map/fit, independent simulation when `ghdl`/toolchain available, and hardware verification). External sync tools keep normalization safeguard active until M6 release ships.
- **Reported via:** Tau Omega interoperability audit against commit `f8d6afa` (source-verified in `src/fpga/core/tzxplayer.vhd`).
- **Symptom / Risk:** Certain valid TZX 1.20 tapes can desynchronize the hardware TZX block parser (`tzxplayer.vhd`), causing subsequent tape blocks to be interpreted as garbage block IDs or skipped past EOF.
- **Root Cause (`src/fpga/core/tzxplayer.vhd`):**
  1. **Unhandled non-zero-payload block IDs (`TZX_NEWBLOCK`, lines 187–217):** Block IDs `0x18` (CSW recording), `0x19` (Generalized data), `0x23` (Jump to block), `0x26` (Call sequence), `0x28` (Select block), and `0x2B` (Set signal level) execute `null;` without consuming their length-prefixed or fixed-size payload bytes, so the parser immediately reads payload bytes as the next block ID. (`0x27` Return from sequence has a 0-byte payload so it preserves stream alignment, though it does not return.)
  2. **Zero-length (`N == 0`) counter underflows:**
     - `0x21` (Group start), `0x30` (Text description), and `0x31` (Message -> `TZX_TEXT`, lines 288–297): when length `N == 0`, `tzx_offset` increments past `0` and wraps across `255` bytes.
     - `0x32` (`TZX_ARCHIVE_INFO`, lines 299–309): decrements 24-bit `data_len` without guarding `N == 0` (underflowing to `0xFFFFFF`) and does not zero `data_len(23 downto 16)` when loading the 16-bit block length.
     - `0x33` (`TZX_HWTYPE`, lines 275–286): `N == 0` underflows `data_len(7 downto 0)` across 256 3-byte records (`768` bytes).
     - `0x35` (`TZX_CUSTOM_INFO`, lines 311–324): `N == 0` underflows `data_len_dword` to `0xFFFFFFFF`.
     - `0x13` (`TZX_PULSES`, lines 354–370): `N == 0` underflows `data_len(7 downto 0)` across 256 pulse entries.
- **Workaround (Active):** Documented in `docs/specs/sd-catalog-contract.v1.json` (`knownMediaCaveats.tzxPlayer`) and `docs/specs/SD_CATALOG_CONTRACT.md` §7 so external sync tools (e.g., Tau Omega) strip or normalize affected TZX blocks before syncing to SD.
- **Applied Fix (`src/fpga/core/tzxplayer.vhd`, M6 Slice 1):** Added `TZX_SKIP_DWORD` (`0x18`, `0x19`, `0x2B`), `TZX_SKIP_2` (`0x23`), `TZX_SKIP_WORD2` (`0x26`), routed `0x28` to `TZX_ARCHIVE_INFO`, cleared `data_len(23 downto 16)` in `TZX_ARCHIVE_INFO`, and added `N == 0` early-exit guards across `TZX_HWTYPE`, `TZX_TEXT`, `TZX_ARCHIVE_INFO`, `TZX_CUSTOM_INFO`, `TZX_SKIP_DWORD`, `TZX_SKIP_WORD2`, and `TZX_PULSES`. Pending clean M6 Quartus synthesis/fit and hardware test before retiring the contract caveat.
