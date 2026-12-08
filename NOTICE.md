# License scope and attribution

SpectrumDeck uses a **split license**:

- **Combined FPGA core & bitstreams (`GPL-3.0-or-later`):** The combined FPGA core repository and compiled bitstreams (`alfatreze.SpectrumDeck`) are licensed under the **GNU General Public License v3.0 or later** ([LICENSE](LICENSE)).
- **Original reusable framework (`MIT`):** SpectrumDeck's original reusable companion UI, catalog/save/input libraries, standalone companion RTL, specifications, host tools, and Pocket Sync integration (`src/companion/`, `tools/`, `docs/specs/`, and `integrations/pocketsync/`) are independently licensed under the **MIT License** ([LICENSES/MIT.txt](LICENSES/MIT.txt), with matching `LICENSE` files in those directories) so they can be reused cleanly in future cores and permissive projects.

This repository remains a mixed-license source tree. Neither the root GPL-3.0 license nor the MIT grant relicenses inherited upstream hardware, firmware, APF framework, vendor-generated IP, or fonts. Modifications to files with upstream license notices retain those terms. Files inherited without an identifiable license remain explicitly marked unresolved (`LicenseRef-Upstream-Unspecified`); MIT must not be inferred for them.

Read [SOURCE_PROJECTS.md](SOURCE_PROJECTS.md) for project-by-project provenance, what is reused, exact license evidence and unresolved items. [SOURCE_LICENSE_INVENTORY.json](SOURCE_LICENSE_INVENTORY.json) records source-file hashes and header classifications. These classifications describe observed evidence and do not establish compatibility of a combined FPGA bitstream.

All file-level copyright and license notices are retained. GNU license texts, custom upstream notices, Tamzen (`LICENSES/Tamzen-LICENSE.txt`), SIL OFL 1.1 (`LICENSES/OFL-1.1.txt`), and ODbL 1.0 (`LICENSES/ODbL-1.0.txt`) notices are in [LICENSES](LICENSES/) and accompany distributed font/data binaries.

**ZXDB control database (`ODbL 1.0`):** `assets/controls/zxdb-controls.v1.tsv` is derived from [ZXDB](https://github.com/zxdb/ZXDB) under the **Open Data Commons Open Database License v1.0** (`LICENSES/ODbL-1.0.txt`). Original control-profile authoring tools and curated presets (`tools/build_controls_db.py`, `assets/controls/curated-overrides.json`) remain under the MIT License.

**Legacy keyboard & mouse removal:** The unused upstream `src/fpga/core/keyboard.sv` and `src/fpga/core/mouse.v` modules (along with `LICENSES/Keyboard-noncommercial-notice.txt`) were removed from the tree. SpectrumDeck uses its MIT-licensed companion input router (`sd_input_router`) and 40-key Virtual Keyboard, eliminating the inherited non-commercial keyboard restriction. APF and vendor IP retain their own terms (`LICENSES/Analogue-APF-notice.txt`, `LICENSES/Intel-IP-notice.txt`), and release packages (`alfatreze.SpectrumDeck`) bundle `LICENSE`, `NOTICE.md`, and `LICENSES/` automatically.

User game files, boot ROM collections, and manual scans are excluded from the repository and release packages. Historical upstream commits remain in Git history for provenance and are distinct from SpectrumDeck releases. SpectrumDeck is maintained as an independent hard fork derived from `dave18/OpenFPGA_ZX-Spectrum` (`v0.7.0`, commit `e1c5b61`) while preserving all upstream notices and provenance.

SpectrumDeck is an independent project and is not affiliated with or endorsed by Analogue, Valve, Sinclair, Vercel, or the cited upstream authors. SteamDeck usability and Spectrum manual layouts are design references, not copied product assets.
