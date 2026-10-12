# Stored track-offset predicate experiment

The physical track-offset RAM→head path includes a16-bit nonzero reduction and mux chain. A stored correlated predicate avoids this reduction at read time without adding a response cycle: each row contains `(offset!=0,offset16)`, written together, and the existing synchronous read/write-through returns both together. Exactlytwo zero tests use the predicate; offset arithmetic and all clocks/reset/enables/assignment priorities remain unchanged.

Actual transformed RTL passes66,560writes andreads, all1,024addresses/bothdrive banks,2,048reset-read checks. The existing16head writes/two native READ_ID packets andtwo actual reload first-consumption cases pass. Stale predicate corruption is detected. These are initialized-written-row, ideal two-state simulation results, not M10K/device timing qualification.

Before mapping, prove metadata lifetime using actual scanner/buffer/ack wiring: single/two-sided images,bothbanks,remount/reset and malformed zero-track headers. COMMAND_IDLE blocks command acceptance while either scan state is active, but source inspection alone doesnotprove every consumed address has been written. Unwritten/cold memory correlation cannot be assumed. Any fallback/initialization change needs a separate reviewed contract and negative tests.

After lifetime and whole-controller equivalence pass, an immutable map must verify17-bit RAM inference/physical packing,ordinary write-tag setup and same read latency, actual clock identity and all head/control/consumer corners. No timing exception, map/fit or production adoption exists yet. Source headers/licenses preserved. Evidence: research/companion/u765-offset-predicate/functional-review.json.
