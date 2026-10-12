# Stored track-offset predicate experiment

The physical track-offset RAM→head path includes a16-bit nonzero reduction and mux chain. A stored correlated predicate avoids this reduction at read time without adding a response cycle: each row contains `(offset!=0,offset16)`, written together, and the existing synchronous read/write-through returns both together. Exactlytwo zero tests use the predicate; offset arithmetic and all clocks/reset/enables/assignment priorities remain unchanged.

Actual transformed RTL passes66,560writes andreads, all1,024addresses/bothdrive banks,2,048reset-read checks. The existing16head writes/two native READ_ID packets andtwo actual reload first-consumption cases pass. Stale predicate corruption is detected. These are initialized-written-row, ideal two-state simulation results, not M10K/device timing qualification.

Before mapping, prove metadata lifetime using actual scanner/buffer/ack wiring: single/two-sided images,bothbanks,remount/reset and malformed zero-track headers. COMMAND_IDLE blocks command acceptance while either scan state is active, but source inspection alone doesnotprove every consumed address has been written. Unwritten/cold memory correlation cannot be assumed. Any fallback/initialization change needs a separate reviewed contract and negative tests.

After lifetime and whole-controller equivalence pass, an immutable map must verify17-bit RAM inference/physical packing,ordinary write-tag setup and same read latency, actual clock identity and all head/control/consumer corners. No timing exception, map/fit or production adoption exists yet. Source headers/licenses preserved. Evidence: research/companion/u765-offset-predicate/functional-review.json.

## Acquisition qualification and map experiment

Actual scanner/buffer/ack golden coversbothdrivebanks, standard single-side and extended two-side empty/nonempty offsets, native SEEK to last cylinder/READ_ID, remount and reset during scan:80writes/22ownedconsumptions/14SDrequests/10000parentclocks. Poisoned untouched rows aretracked asunwritten. Originalzero-trackheader permitsanunwrittenlookup; candidate readiness publication nowrejects zero-trackimages, andnativeREAD_ID returnsnot-readywithouttableuse. Valid-imageoutputs remain golden-equal. Source-generated minimalheader/trackinfo payload andidealtransport, finite2-cylinder tests; notfullDSK/magic-validation/4state/Pocketqualification.

Immutablemap926941 nowmeasures17-bitRAMpacking andordinarywrite/read/head paths; all204inputsverified, onlyu765 changesfromretainedlow9base. No extra sequentialcycle ornewclock/CE/constraint. Beforefit require actualmappedresources/clockidentity andallremainingordinaryhead/controlconsumer diagnostics; proposedstate/headDATA pair remainsdiagnostic. Evidence acquisition-review.json andpreparation.json.

## Split-field inference failure and full-word recovery

The first prototype failed the resource goal:1024×17 table bits became17408discrete registers, total32596registers, and offsetRAM disappeared. All670reports/204inputsverified; nofit. Separate partial-fieldread assignments are a suspected inference-pattern issue, not a proven compiler cause.

The isolated recovery usesonefull17-bit response register and full-wordRAMread, with wirealiases fordata/predicate. Same-latency port/scanner/native/remount/reset/zero-rejection tests and staletagnegative pass. A freshmap928928 nowmustshow17408inferredRAMbits beforeordinaryendpoint/clock/headaudits proceed. Actualpacking, write-firstcapture/read-head andphysicaltiming remainunqualified. No production orSDCchange.

## Full-word RAM inference recovered

Map928928 completed18:41:28UTC;97reports/204inputs verified. AUTO single-port1024×17memory17408bits isnowinferred; total15173registers/1576032blockbits, comparedwith32596registers infailedsplit-fieldcandidate. SixsupervisorRAM/ROM/OSDrows retained. Timing/clock/head audits are running. This is synthesis RAM inference, not actualfittedM10Kpacking orphysicalclosure; ordinarytag-writefirstcapture/read-head/control paths andallcornerhold/setup stillrequire review.
