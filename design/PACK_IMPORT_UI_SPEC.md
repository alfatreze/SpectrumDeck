# Pack import prototype

## Functional model and information architecture

Desktop curator imports a local pack into a verified library. Objects: source pack, hash-bound preview, exact release hash, alias candidates, identification metadata, review choice and published generation. Existing titles/releases/presets remain. The Pocket has no archive extraction or download UI.

Flow: Choose pack → Preview → resolve formats / keep or skip → review summary → publish → result / library. Unknown files remain playable only through whatever qualified/native launch route already exists; import alone proves no compatibility. The prototype does not execute the Python importer or write SD data. It can open a real version-1 preview JSON and export edited choices for the CLI.

Screens: source selection; review with release list and decision detail; publication progress; results; stale-review recovery; unsafe-pack error. Navigation uses a desktop reading layout rather than enlarging the 320×240 Pocket display. Link from the existing Pocket walkthrough keeps both surfaces discoverable.

## States and transitions

| State | Trigger / guard | Result and recovery |
|---|---|---|
| Empty | Open prototype | Sample pack or real preview JSON; no library changes |
| Reviewing | Preview loaded | Filter releases; inspect candidates; keep/skip; export plan |
| Unresolved format | Same hash, different extensions | Explicit format choice or Skip; demo import disabled until reviewed |
| No additions | All selected hashes already present or skipped | Explain no publication; return to review |
| Stale | Demonstration of changed library | Retain decisions for inspection; fresh preview required |
| Publishing | Review complete and new releases selected | Lock controls; staged copy / verification / commit; no false cancel after commit |
| Complete | Simulated commit | New and retained counts, unresolved titles, report; restart / library link |
| Unsafe pack | Demonstration of invalid archive | Whole pack rejected; existing library preserved; choose another pack |
| Invalid JSON | Actual preview validation fails | Preserve prior review; explain error next to uploader |

Real preview JSON is always labelled as real data with simulated publication. The prototype cannot validate its fingerprint against an archive or destination. Export changes only `choices`, retaining the importer's other fields. Unknown identification remains a separate explicit sidecar task.

## Visual rationale and accessibility

Manual-derived paper/ink, ruled sections, red Departure Mono wordmark, Tamzen 14 px body / 20 px headings, blue chapter rail for pack review. Yellow marks decisions with text labels; green marks results with text labels. No raster rescaling of text, blurred panels or gradients. Original illustrative fixtures only.

Target: WCAG 2.2 AA; this is a prototype, not a conformance claim. Essential text uses ink on paper (approximately 17:1); pale chapter colours carry dark text. Native buttons/selects/file inputs, explicit labels, heading structure, visible 3 px focus, live status, 44 px main actions, no drag-only actions, no timed decisions. Focus moves to each new phase heading. Reflow at 390 px, keyboard review and reduced-motion styling are checked. Screen-reader usability and physical Pocket legibility still require user testing; this desktop screen has no Pocket typography claim.
