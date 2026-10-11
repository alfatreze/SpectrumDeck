# SpectrumDeck

The product under development is a compact FPGA companion around the existing hardware Spectrum, using the current supervisor CPU and dedicated SRAM graphics. It starts in a controller library with the guest held, then launches snapshots or tested tape recipes. A live action tray and native Spectrum boot share the same machine adapter.

## License and source projects

Original SpectrumDeck work is licensed under [MIT](LICENSE). The inherited core is a mixed-license tree: GPL/LGPL modules, ISC/permissive processor cores, Analogue APF/vendor terms, separately licensed fonts, and files with unresolved upstream terms. In particular, the inherited keyboard has a non-commercial restriction. MIT does not relicense these components or grant unrestricted rights to the complete core.

[SOURCE_PROJECTS.md](SOURCE_PROJECTS.md) details every source family, its license evidence, what SpectrumDeck uses and modifies, and remaining release questions. [NOTICE.md](NOTICE.md), [the file inventory](SOURCE_LICENSE_INVENTORY.json) and [license texts](LICENSES/) preserve attribution. No game pack, boot ROM collection or manual scans are distributed in the current tree.

## Desktop companion and Pocket Sync

The graphical companion uses native folder/pack pickers and a choose → review → import flow, with verified additive library updates and preserved user presets. Run `Start SpectrumDeck Companion.command` on macOS with Python 3.11 or newer, or `python3 tools/desktop_companion.py`. See [desktop companion instructions](docs/DESKTOP_COMPANION.md).

The separately distributed [Pocket Sync plugin](https://github.com/alfatreze/spectrumdeck-pocket-sync) provides guided card-folder selection and imports within the host's plugin UI limits. Its source mirror is in `integrations/pocketsync/`.

## Current core status

As of 11 October 2026, the MMIO response pipeline passes functional fixtures and synthesis. Its post-map audit passes clock coverage but has negative timing estimates; a diagnostic fit and baseline/strict all-corner audits are in progress. A sector-ownership correction passes extracted production-wiring fixtures and is queued for synthesis. Neither revision is a hardware-qualified SpectrumDeck core. The full graphical on-device launcher remains planned; desktop/browser previews are not FPGA implementation evidence.

[MMIO repair](docs/MMIO_RESPONSE_REPAIR.md), [sector ownership repair](docs/SECTOR_OWNERSHIP_REPAIR.md) and [Pocket skill review](docs/ANALOGUE_POCKET_SKILL_REVIEW.md) record scope and limitations. Raw VM databases/reports are local research artifacts and are excluded from publication.

## Roadmap and implementation

[ROADMAP.md](ROADMAP.md) defines nine milestones, dependencies, acceptance criteria and the complete feature path. [IMPLEMENTATION_LOG.md](IMPLEMENTATION_LOG.md) records the first baseline repairs and tested ROM/startup experiment. Source now lives in `src/`; the local branch is `spectrumdeck/baseline-repair`. The development repository is [alfatreze/SpectrumDeck](https://github.com/alfatreze/SpectrumDeck). No SpectrumDeck bitstream release has been published.

## Read the review

- [Technical specification](TECHNICAL_SPEC.md): selected architecture, review corrections, clocks/reset, renderer/memory, adapter ABI, catalog format, launch/input/persistence contracts and validation gates.
- [UI specification and expert review](design/UI_SPEC.md): manual observations, flows, physical controls, screens, states, accessibility and priorities.
- [Original plan and feature inventory](SPECTRUMDECK_PLAN.md): research, broader alternatives, integrations and roadmap. The technical specification takes precedence over earlier provisional choices.
- [Recovered Quartus evidence](research/CORE_INVESTIGATION.md): build measurements, source seams and limitations.

## View the proposal

Open [the interactive walkthrough](design/proposal.html) and [the moodboard](design/moodboard.html) in a browser. Both are self-contained local HTML with relative assets and no server requirement. The walkthrough simulates navigation, launch phases, control screens, live actions and the stop confirmation. It does not launch games or persist profiles; full editor behavior is specified rather than implemented.

- [Moodboard preview](design/previews/moodboard.png)
- [Screen overview](design/previews/screens-overview.png)
- [Native-size editable SVG screens](design/screens/)
- [Browser verification record](design/proposal-checks.json)
- [Palette contrast measurements](design/contrast-report.json)

The manual reference is the user-supplied ZX Spectrum+ User Guide. Its scans remain research references; they are not proposed distribution assets. Covers and gameplay in the proposal are original illustrative placeholders, and release information is demonstration data.

## Build evidence and limits

Quartus 25.1 completed a diagnostic baseline from the inspected upstream source and generated programming files. Actual ALM placement is 93%, LAB usage 96%, and worst setup slack is −0.250 ns with incomplete clock coverage. This is not a release-ready bitstream. Reports, log, programming files, generated simulation output and final build inputs were recovered from the VM; the 18-file archive has a recursive SHA-256 manifest.

The earlier generated diagnostic firmware has a reset-vector ordering error and is not a runnable reproduction; the preserved resource/slack numbers describe that exact input. The working build fixes startup placement, rejects invalid ELF reset addresses and passes ROM/CPU startup simulations. Candidate synthesis succeeded: the 16 KB supervisor ROM maps to M10K with zero ROM combinational ALUTs. A subsequent TimeQuest audit exposed a dynamic guest pause clock; a parent-clock-enable repair passes a dedicated handoff regression and a fresh gated synthesis/fit/timing flow is running in the VM. No Pocket has been flashed/tested, and companion UI hardware is not yet implemented. Baseline timing/constraint repair, measured ROM resource recovery and an independent colour-library spike remain the first gates.

## Regenerate design artifacts

```sh
node design/build-proposal.mjs
```

For local browser QA, run `node design/check-proposal.cjs` with Playwright available through `NODE_PATH`. If its default browser revision is absent, set `SPECTRUMDECK_BROWSER_PATH` to an installed compatible headless Chromium. The checker renders previews and exercises navigation/recovery guards; it cannot validate FPGA timing or Pocket legibility. APCA values were computed from the referenced APCA-W3 0.0.98G-4g source; its URL and SHA-256 are in the contrast report.

## Build and test the working source

The first companion assets are implemented: a versioned catalog compiler/decoder, 20 original non-playable cover fixtures, and seven selected Tamzen / Departure Mono atlases. See [asset contracts and regeneration commands](docs/COMPANION_ASSETS.md), [native library proof](fixtures/library-v1/library-native.png) and [font atlas proof](assets/fonts/spectrumdeck-v1/type-proof.png). Their 13 host tests include corruption and a 10,000-title index; FPGA rendering and bounded firmware paging remain open.

The initial Geist size ladder is now rejected after measuring its native grid. [Pixel font comparison](design/typography/font-review/index.html) tests Tamzen native 12/14/20 px and Departure Mono exact 11/22 px, with five additional passing tests. [Review and rationale](design/typography/font-review/REVIEW.md) record the accepted pairing: Tamzen UI text and Departure Mono 22 px wordmark. Physical Pocket validation remains open.

```sh
python3 tools/build_firmware.py
python3 tools/test_baseline.py
python3 tools/export_quartus_input.py
```

Install matching RISC-V-capable LLVM Clang/LLD/objcopy/nm and Icarus Verilog, or supply the `SPECTRUMDECK_*` paths documented in the scripts. Quartus runs on the existing VM; the export freezes verified inputs without compiler databases. See the implementation log for commands/status. The [original upstream README](research/UPSTREAM_README.md) is retained for provenance; file-level source notices remain intact.

For the pause-clock regression, run python3 tools/test_pause_clock.py. On an isolated Quartus export, use python3 tools/run_candidate_flow.py --quartus-bin /path/to/quartus/bin to synthesize, validate generated clocks and clock coverage, then fit and generate timing reports. Flow completion is diagnostic; reviewed timing exceptions, external delays and actual Pocket validation remain release gates.
