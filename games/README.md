# Spectrum game research pack

This folder is a research and catalog-detail evaluation set for SpectrumDeck. The ranking is the **Your Sinclair Readers Top 100** published in issue 93 (September 1993), transcribed in order from [World of Spectrum Classic](https://worldofspectrum.net/archive/top-100/). Its 100 positions include RoboCop twice (ranks 9 and 52), so this source-exact list has 99 unique titles. It is a period readers poll, not a claim that one ranking is objectively definitive. Consider it alongside the separate Your Sinclair editorial Top 100 (1991–92) and modern retrospectives when choosing a final SpectrumDeck selection.

## Contents

- `metadata/top-100-readers.json` — all 100 ranked titles, the published poll rank and publisher, and a per-title research query. Blank/null metadata means it has not yet been checked against the title record or primary manual; it is not a claim that information is unavailable.
- `assets/` — reserved for artwork and screenshots whose redistribution rights and source terms are documented.

The existing `fixtures/library-v1/` contains synthetic catalog test data and generated cover art for exercising SpectrumDeck's current v1 library pipeline. Those fixtures are not these historical games and must not be treated as their screenshots or covers.

## Media and distribution policy

No commercial TAP/TZX/snapshot, scanned inlay, or screenshot has been copied into this folder. World of Spectrum distinguishes archive availability from the copyright holder's distribution status, and says some titles are omitted because holders denied distribution. Its FAQ also says not to deep-link directly to individual binaries or pictures; link to the catalog query or title record instead. A catalog page's presence or downloadable file link is not by itself a license for SpectrumDeck to redistribute that material.

For each title, use the `researchQuery` to inspect its current catalog record. Add an actual game file only after recording an explicit permission or license covering redistribution. Record artwork separately: permission to distribute a tape image does not automatically license a box scan or screenshot. For titles without permission, leave media absent and retain the source link and local-import path for users who own a copy.

## Control research and Analogue Pocket mapping

The title-level `controls` object deliberately separates (1) recognized input options, (2) the exact Spectrum keyboard layout from a manual or on-screen control screen, and (3) the proposed Pocket mapping. A label such as “Cursor” in an archive record means cursor-key control is available; it does not identify which cursor-key cluster or fire key the game uses. Do not publish a concrete preset from that label alone. Record evidence and confidence, preserve alternate joystick interfaces, and identify menu/pause/secondary actions separately from directional/fire actions.

Suggested normalization once evidence is gathered:

- `scheme`: `cursor`, `qaopm`, `redefinable`, `joystick-only`, `mixed`, or `unknown`.
- `keyboard`: named Spectrum key for each semantic action (up/down/left/right/fire, plus secondary actions).
- `joysticks`: interface (`Kempston`, `Sinclair 1/2`, `Cursor`, `Fuller`, etc.) where supported.
- `pocketPreset`: Analogue Pocket button per semantic action, with notes for simultaneous/chorded or menu-only actions.
- `evidence`: manual page, title screen, control-selection screen, or verified play observation; confidence `high`, `medium`, `low`.

## Proposed catalog-detail evaluation

Use a representative slice before extending the firmware-facing v1 schema: top poll titles 1, 5, 6, 7, 8, 14, 16, 23, 26, 29, 38, 46, 54, 61, 68, 74, 78, 80, 85, and 96. This spans arcade, platform, strategy, sport, simulation, and adventure; single and multiplayer; keyboard and joystick. Compare compact browse-card metadata against a long-form detail record. Candidate fields are one-line hook, full synopsis, original publisher/year, author credits, genre/subgenre, machine/RAM and release variant, player count, control options and exact bindings, loading/multiload notes, known compatibility quirks, manual/map links, artwork/screenshot provenance, distribution status, and source confidence.

Do not expand `schemas/catalog-v1.schema.json` just to fit this research pack. First decide which fields belong in offline detail metadata versus the compact firmware index, consistent with the project plan's streamed details/artwork approach.

## Sources

- Ranking and publishers: [World of Spectrum — The Official Game Top 100 of All Time](https://worldofspectrum.net/archive/top-100/) (includes both Your Sinclair's editorial and readers polls).
- Structured per-title fields: [World of Spectrum software API documentation](https://worldofspectrum.org/using-the-api/software) describes IDs, publishers, people/roles, features, controls, themes, availability, players, and version/file information.
- Archive workflow and rights signal: [World of Spectrum archive FAQ](https://worldofspectrum.org/wosfaq/the-archives) explains title files, model requirements and that distribution may be denied by rights holders.
- Linking policy: [World of Spectrum miscellaneous FAQ](https://worldofspectrum.org/wosfaq/miscellaneous) requests links to catalog queries rather than direct binary/image URLs.
- Database attribution/licensing: [ZXDB on GitHub](https://github.com/zxdb/ZXDB) describes the open metadata database and ODbL 1.0 attribution/share-alike terms. Database openness does not grant rights to the underlying games or scans.
- Cross-check list: [Retro Gamer Team / GamesRadar+ — 10 Best ZX Spectrum Games of All-Time](https://www.gamesradar.com/best-spectrum-games/) and [Wizwords — Top 100 Spectrum Games](https://www.wizwords.net/top-100-spectrum-games/).

## Local-only commercial media

The poll set records commercial releases. `metadata/top-100-readers.json` tags each as `commercialRelease: true` and marks media `github: exclude`; it also gives a per-title path under `games/local-media/`. The local rights record at `local-media/rights/rights-permission.md#GRANT-2026-AGW-001` claims a private-use grant for works and assets the licensor owns or is authorized to license; it does not authorize public display, publication, or redistribution. The record names a specific catalog hash that currently differs from the catalog file, so obtain rights-holder confirmation of the current snapshot before relying on it for additional downloads. The downloader checks that the evidence file exists but does not authenticate its signer or interpret its scope. Keep all downloaded media under `games/local-media/`, which is in `.gitignore`.

Current research enrichment is deliberately source-qualified. A small number of records have archive metadata populated (genre, year, model, player count, creators, and input interface options). The precise keyboard key bindings and Pocket presets remain blank until a manual or verified in-game control screen confirms them. The remaining title records are query pointers and should be filled from the same per-title record/manual sources rather than guessed.

## Local browser runner and file formats

Run `python3 games/launch_catalog.py` from the project root. The home page is for browsing; **Settings** holds download controls. Its global source selector chooses World of Spectrum API files or manually registered HTTPS files, and the title limit scopes refreshes/downloads to the first 1–100 poll positions. Rights categories filter manifest entries by `commercial`, `freeware`, `shareware`, `public-domain`, or `open-license`. Commercial entries require `rightsBasis: "rights-holder-permission"` and a local or HTTPS evidence reference; this validation checks presence and format, not authenticity or scope. Exact file and source-page URLs are still required for each registered asset. Files stay in the Git-ignored local media folder.

In Settings, choose **World of Spectrum API** and use **Refresh source formats** to query its documented software and software-version APIs. The configured title limit applies to that refresh. It records format metadata and exact file locations exposed by the API. Only absolute HTTPS URLs or root-relative file paths are imported into the Git-ignored local manifest, and the API title must match the catalog title exactly before its files can be downloaded. Old API links without that title-verification record are skipped until the archive refresh replaces them; unresolved locations are reported, never guessed. Records not marked exactly `Available` are excluded from the download manifest. This reads metadata and links only; it does not fetch media. The 15-second request pacing means a full 100-title refresh can take about 50 minutes. Per-file outcomes, including excluded availability and unresolved `file_id` values, are written to ignored `games/local-media/WOS_FILE_LINK_REPORT.csv`.

Under Settings → **Advanced**, use the URL form to add an exact HTTPS direct-file URL from a source whose terms and permissions allow retrieval. Supported extensions include TAP/TZX/PZX, SNA/Z80/SZX, SCR/RZX, AY/MP3, text/PDF, common disk images, ZIP source packages, and PNG/JPEG/WebP/GIF. ZIP files are saved intact and are not extracted by the script; inspect their contents locally before emulator use. For commercial titles/assets, the form may reference `local:rights/rights-permission.md#GRANT-2026-AGW-001`; the referenced file must exist locally, but the downloader cannot authenticate it or determine whether it covers a particular work. Open-license entries need an HTTPS link to the license terms and an allowlisted SPDX identifier. The form validates the exact file URL, source page, permission evidence, supported extension, and duplicate entries. World of Spectrum media URLs are allowed only when the local approval record says approved, includes the initial catalog hash, and records the physical letter and receipt dates; the code blocks retrieval after the 12-month term. Later catalog additions are allowed during that term as recorded in the approval. You can also edit `games/local-media/download-manifest.json` directly using the same schema.

Settings → **Advanced** also has a separate **Download open-license keyboard test** action. It downloads supplementary test titles from the manifest's `testDownloads` list into `games/local-media/open-license-tests/`, without assigning them a misleading top-100 rank. The initial entry is CSSS by TheShich, whose README and itch.io page state GPLv3/GPLv3-or-later; the source page documents a 48K BASIC-mode game with two-player Caps Shift and Symbol Shift controls. The TAP and title folder remain in Git-ignored local media. Public project links are provided on the page for the game source, its author download page, and license evidence.

The World of Spectrum record at `games/local-media/rights/world-of-spectrum-bulk-access-approval.md` records user-reported approval by signed physical letter; the original is not scanned per the confidentiality request. Record its actual date and receipt date in the file. The manifest validator blocks World of Spectrum media URLs until both dates and the initial approved catalog hash are recorded.

See [`rights-permission-template.md`](rights-permission-template.md) for a local record template. It is a blank template, not permission evidence; replace its placeholders with details from the actual grant and retain the original written permission.

The downloader does not scrape title pages, follow page links, bypass logins or access controls, or assume that a file's presence means permission. The archive API importer uses the documented `file_id` location field and never constructs a file URL from a numeric ID or guessed path. A source page can be on any website, but each downloadable asset must have an exact HTTPS file URL and documented authorization. Use **Prepare folders & report** to create the ignored per-title folder tree and `games/local-media/DOWNLOAD_REPORT.csv`. **Download approved selection** follows the selected categories; **Download all authorized assets** processes every manifest entry across all five categories for all 100 titles and all registered media types. Entries without valid evidence are reported as skipped. Outbound metadata and file requests share a persistent minimum 15-second interval. Media downloads stop at 500 files or 2500 MiB in a rolling 24-hour window, whichever comes first, and each file is capped at 640 MiB. The runner serializes browser jobs; any HTTP 4xx stops the run without retry, and a transient network error or HTTP 5xx gets at most one retry after 60 seconds or a longer `Retry-After`. The downloader writes only beneath `games/local-media/`, rejects HTTPS-to-HTTP redirects, and records source, direct URL, rights evidence, and results in the ignored report.

The local runner binds only to `127.0.0.1`, uses a per-session token, and exposes fixed metadata-refresh, source-registration, and media-download actions. The browser buttons require this launcher; opening `index.html` directly leaves the actions disconnected. Stop the runner with Ctrl-C in its terminal.

## Ranking reconciliation

World of Spectrum Classic reproduces RoboCop at both rank 9 and rank 52 in the Readers Top 100. The catalog preserves the source's 100 poll positions exactly, including that duplicate; it therefore contains 99 unique titles. The rank-52 duplicate has its own local media path.
