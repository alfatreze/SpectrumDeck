# License scope and attribution

SpectrumDeck's original desktop companion, pack/catalog/control tooling, original UI artwork and documentation, and independently authored companion RTL are offered under the [MIT License](LICENSE), except where a file identifies another license or contains inherited material.

This repository is a mixed-license source tree. The root MIT license does **not** relicense the inherited Spectrum hardware, firmware, APF framework, vendor-generated IP, fonts, or their derivatives. Modifications to files with upstream license notices retain those terms. Files inherited without an identifiable license remain explicitly unresolved; MIT must not be inferred for them.

Read [SOURCE_PROJECTS.md](SOURCE_PROJECTS.md) for project-by-project provenance, what is reused, exact license evidence and unresolved items. [SOURCE_LICENSE_INVENTORY.json](SOURCE_LICENSE_INVENTORY.json) records source-file hashes and header classifications. These classifications describe observed evidence and do not establish compatibility of a combined FPGA bitstream.

All file-level copyright and license notices are retained. GNU license texts and copies of representative custom notices are in [LICENSES](LICENSES/). Tamzen/Tamsyn and SIL Open Font License notices accompany distributed fonts.

**Current inherited keyboard restriction:** `src/fpga/core/keyboard.sv` permits non-commercial use only and prohibits charging for redistribution without the author's agreement. This restriction is preserved; the combined core is not represented as an unrestricted MIT product. APF and vendor IP also have their own terms. Binary distribution/commercial use and unresolved upstream licensing require a separate review before a SpectrumDeck bitstream release.

User game files, boot ROM collections, manual scans, private local media, compiler databases, raw VM report collections and historic packaged bitstreams are excluded from the current project snapshot. Upstream Git history is preserved for provenance and can contain upstream's historical distribution files; those are not SpectrumDeck releases.

SpectrumDeck is an independent project and is not affiliated with or endorsed by Analogue, Valve, Sinclair, Vercel, or the cited upstream authors. SteamDeck usability and Spectrum manual layouts are design references, not copied product assets.
