# SpectrumDeck — execution log

12 October,01:23UTC continuation: instruction-data diagnostic846231 completed00:49:25UTC;146reports/204inputs verified in fitted-instruction-review.json. IR→F and IR→IncDecZ DATA proposals pass allfourcorners with unchanged hold/reset checks; global slow failure nowMCycle[1]→F[4]-6.034/-5.834ns. CPU proposal not adopted. Actual MCycle age extension passes; details from isolated test remain onVM pending final evidence consolidation.

PSG→WZ trace is rawDInst IM2vector capture, not assumed loss of DI_Reg through retiming. Source-guarded actualCPU sees M1low/non-PSG bus byte at228samples; deliberately bypassing mux gate fails correctly. Golden reset-gating alternative changedwrite data at20016ns and was rejected. Separate raw instruction/vector bus, with legacy wrapper default0 and main option1, passes original-versus-experiment fullregister/address/write-data/control comparisons:39770arithmetic edges,39770port edges/600reads,28860IRQedges. Earlier obsolete-marker/invalid arithmetic bus fixture failures preserved; production-compatible fixtures pass. No production HDL or currentfitted source mutation. Evidence research/companion/instruction-bus/functional-review.json, rationale docs/INSTRUCTION_BUS_REVIEW.md.

**Active map-only worker848873**, new immutable `/tmp/spectrumdeck-instruction-bus-map-20261012.y303rxrv`, started2026-10-12T01:23:04.844995UTC.204 input hashes/transferarchive verified before launch,26218MiBfree and no otherQuartus jobs. Read build/quartus/candidate-flow-status.json and build/map-worker.log. Estimate15–25min; existing30minmonitor. Exactlythree inputchanges: T80pa optionalrawbus, maincoreconnection/memory-or-floatingbus wire, qualifiedu765data-only constraint. T80 body/clocks/reset/ordinarydata latch/firmware unchanged; no CPUexception or PSGfalsepath, rejectedresetgating absent. On completionretrieve/hash selective reports and204sourcevector, confirm generic/default main/GS elaboration and complete supervisor/APF/guestclock ownership, resources, new rawbus endpoints vsnormal DI_Reg, memoryreturn and remainingstrict CPU groups. Genericclockgate alone insufficient. Continue producer/capture-group proofs and I/Ocoverage; do not fit until reviewed corrections/manifest and measuredestimate, noassembly/deployment. Preserve allprior fitted/mapped inputs/failures, hostarchives and currentfittedmemory32k/PLL-OSDdatabases.

12 October,00:44UTC continuation: completed disk/IR diagnostic from11October21:26:31UTC retrieved;98reports/204 unchangedinputs verified in fitted-enabled-review.json. Exact16byte sources/32seek data pins. Disk two-cycle setup/one-cycle hold passes everycorner (minimumsetup+8.161ns,hold+.796 unchanged); reset andCPU relations unchanged. Frozen-candidate enable extraction additionally passes6400transitions/32selectors/12801edges; hash matches fittedcore_top, actualu765 tests use samecontrollerhash. Candidate-only qualified-u765-data.sdc prepared under research, not loaded or applied to frozen sources. StrictIR→F remains-6.308/-6.054ns; IR→IncDecZ-5.921/-5.925ns atSlow0/85. No overall timingclosure.

Full host preservation archive build/vm-preserved/osd-followup-20261011 verified4093regularfiles/4306entries/333270157bytes against initialVM inventory, including symlinks/directories. Five completed mappedcandidate roots archived; noVMcopyremoved. VMfree has independently changed to26259MiB; currentPLL/OSD and memory32k fittedroots present, capacityguard nowclear. Do not infer why capacity changed or delete anything unnecessarily.

ActualT80 instruction-age simulation uses unchanged fittedsources, modeled three-edge CPUreset release and10ns ideal clock. Expanded40,001edge run passes with12441normalflags/202IncDecZ/6009restore/172reset samples; two earliercoveragefailures retained (IncDecZ45samples). Intentionaldirect-reset negative produces "IR too recent for normal flags capture". Evidence t80-instruction-path-review.json; fullisolatedattemptsretrieved build/t80-instruction-paths-retrieved. This is source/simulator sensitization evidence, not formal/gatehazard/device qualification; CPU constraint not adopted.

**Active read-only instruction-data worker846231**, started2026-10-12T00:43:52.797116UTC, same frozenPLL/OSDfitroot. Read build/fitted-instruction-proposal-review/status.json; log build/fitted-instruction-proposal-worker.log. External /tmp/spectrumdeck-fitted-instruction-proposal.py / trackedtools/review_fitted_enabled_endpoints.py --instruction-proposal. Separatesstrict, diskdata-only and proposedIRdata modes in fourfittedcorners; validatesIR8/Fdata8/IncDecZdata1, allordinaryreset/otherfanouttimed. No sourceSDCmutation or fit. Oncompletionretrieve/hashreports and204inputs, inspect actualdata-pin names/holdrelationships and residual CPU/PSGhand-offs before choosing correction; do not promote passing proposal to fullclosure. Nextsourcework: strengthen reset/restore/WAIT/enable proof and PSGread-latch source-stability contract, activeI/Ocoverage; independentasyncpage/string/APFbackend cancontinue. No newmap/fit/assembly/deployment; futurefitneeds measuredestimate and preservedmanifest.

21:19 UTC check: report-only recovery completed21:00:30UTC;868 reports and all204 unchanged inputs verified remotely and locally, evidence research/companion/supervisor-osd-port/fitted-corner-review.json. Raw reports build/osd-fit-recovery-retrieved. Baseline Slow0/Slow85 setup-.767/-.594 from u765 i_bytes_to_read[1]→i_seek_pos[24]; strict Slow0/Slow85-6.308/-6.054 from T80 IR[1]→F[4]. BothFast corners pass reportedglobal timing. Reported supervisor/OSD/SDRAM ordinary scopes positive allfourcorners; OSDinputsetup min127.023ns/hold+.171. Internal sound inputsetup min+1.565ns and SAAinput+3.304ns; strict sound OUTPUT still fails-3.228/-3.316, PSG addr[1]~DUPLICATE56MHz→CPUWZ[7]112MHz. Do not claim all audio paths passed. Coverage no_clock/multiple/generated0; active I/O omissions28/214, virtual/outputclockissues1 each persist. Physical resources remain13868ALMs/202RAMblocks, no assembly/deployment.

**Active read-only fitted endpoint worker827513**, same frozenroot; external /tmp/spectrumdeck-fitted-enabled-endpoints.py, tracked tools/review_fitted_enabled_endpoints.py. Read build/fitted-enabled-endpoint-review/status.json and build/fitted-enabled-endpoint-worker.log. Reports strict versus proposed u765 byte-count→seek DATA pins only across fourcorners, no production exception. Requires exact16byte registers/32seekdata pins, inspects IR→F and IR→IncDecZ separately, retains reset/global ordinary checks. u765 actualsourcehash matches previously tested weak-sector/CE/reset proof. Need actualcompiled scope/hold/earliestcapture review before adopting even that narrow data exception; CPU proposal is not applied. LastVMfree804MiB afterreports (archive temporarily consumes more); below1GiB map/fit guard. Recover only fully verified project-owned completed data or expand before further heavyjobs; no unrelated deletion/jobs termination. Next completion retrieve/hash reports and204inputs, classify CPU reset/restore/data capture and PSG read-data handoff, choose correction/proof. Independent asyncpage/string/APF adapter work can continue. No new fit/map launched.

## 11 October 2026: physical PLL/OSD fit completed; exact-scope audit recovery

20:49 UTC check: fit completed successfully in1h27m35s, standard STA completed, but detailed baseline audit failed on its five-register TAP guard. Physical optimization duplicated seek_index[2]; a read-only fitted probe confirms original bits0..4 plus exactly that duplicate (six registers). Preserved original failed status/scripts/partial reports;86 selective files and all204 unchanged VM inputs hash-verified locally under build/osd-fit-failure-retrieved. Summary research/companion/supervisor-osd-port/fitted-partial-review.json:13868ALMs(75%),16108registers,202RAMblocks(66%),1575008bits,14DSP/2PLL. ActualROM32M10K, fourworkRAMbanks8M10K each, OSD4M10K/noMLAB. Standard all-corner minimum setup-.767ns,hold+.073,recovery+3.167,removal+.269,pulsewidth+.744; setup still fails and detailed corner/endpoint audit is incomplete.

**Active report-only recovery worker826351**, started20:53:10UTC11October, same fitted root `/tmp/spectrumdeck-supervisor-osd-map-20261011.03zlfgns`. Read `build/resource-fit-review-recovery/status.json`, log `build/osd-fit-audit-recovery-worker.log` and per-stage logs there. Externaltool `/tmp/spectrumdeck-recover-resource-fit-audits.py`; tracked tools/recover_resource_fit_audits.py. Reuses successfulfit/STA, exact six-node guard supported by duplication report; leaves original failure and every constraint/input unchanged. Baseline/strict all four corners with OSD/CPU/sound/SAA endpoints. Guarded host prepare-only and existing-output negative pass after correcting fixture /var versus /private/var path canonicalization; no Quartus in fixture. First probe's sdram wildcard scopes were incorrectly named and empty, not SDRAM evidence; recovery retains original exact ram-bank/clockpin guards. LastVMfree963MiB: below1GiB newmap/fit guard; no newfit/map until project-owned preservation/recovery or expansion, no unrelated deletion. Read-onlyreport recovery alreadyactive; no assembly/deployment. On completion retrieve/hash recoveryreports and204inputs, inspect physical PLL skew/ordinary transfers, strictguest/audio, everycorner/coverage; no acceptance from successful audit alone. Continue independent bounded asyncpage/string/APF adapter preparation.

## 11 October 2026: deferred catalog mount while diagnostic fit runs

20:19 UTC: active full-core fitter remains healthy at1h27m, no result. Implemented mount-only polling callback with explicit OK/PENDING/IO, stable parser state while pending, read-count polling budget and safe absent synchronous backend. Backend owns transport buffer, timeout/cancel/drain; no retained stack-output pointer. Asynchronous page/string reads remain unimplemented. Host sanitized empty/20-title/extended-stride traces match the synchronous oracle; every read stalls and independently errors/cancels; final header-generation and terminal-no-poll checks pass. Full synchronous10,000-title/80malformed regression plus RV32I compile pass; native mount structure40bytes, RV32 step400+helper16byteframes, no production memory-budget claim. Recorded async-mount-results.json, updated integration/spec/continuation. No frozen FPGA/SDC/firmware input or VM job changes; no assembly/deployment.

## 11 October 2026: diagnostic extraction worksheet during healthy fit

19:49 UTC check: fitter remains healthy in routing at54m46s; no timing/resource result yet. Added a read-only planned-input inventory tool; verified all204 frozen local inputs, records APF/generatedPLL/supervisor/OSD/library versus context-only groups, refuses source drift and existing output replacement. Evidence research/companion/diagnostic-target/extraction-inventory.json; changed-input negative guard passes. No candidate/QSF/SDC changes or new Quartus job. Preparation found concrete adapter gaps: synchronous boolean catalog reads cannot represent pending APF data, native firmware retains guest MMIO, filename RAM portB remains fast-domain, and OSD storage is256x128 rather than full320x240. Spec now records nonblocking continuation and extraction tests needed before a buildable diagnostic target. Ordinary related-clock timing and device gates remain.

## 11 October 2026: Claude audit reconciled with active PLL/OSD candidate

Reviewed the supplied audit against current source, mapped report inventories, skill KB-032/035 and the live VM. Fitter822579 remains healthy at approximately50min/99.9%CPU;1066MiB available, no new job. The audit's principal supervisor PLL recommendation is already in the frozen204-input candidate. Keep that fit unchanged. No whole-supervisor asynchronous group, incidental video migration, seed sweep or negative-slack hardware calibration adopted. Same-PLL ordinary handoffs and independent T80/JT12/SAA issues require separate review.

Added docs/CLAUDE_AUDIT_REVIEW.md and docs/COMPANION_DIAGNOSTIC_TARGET.md: bounded companion-only APF/catalog/text target can validate services independently after its own timing/safety gates; it cannot qualify integrated guest isolation. Updated roadmap/current clock selection and persistence evidence limits. Full preset durability remains gated; a single-device64-byte Quit record is not a general fallback capacity or power-loss guarantee. Documentation-only changes; frozen RTL/SDC unchanged, no assembly/deployment. Continue current four-corner fit audit and prepare this diagnostic target per the revised plan.

## 11 October 2026: mapped clock ownership reconciled; OSD port repair specified

17:23 UTC continuation: clock-fanout recovery completed16:54:57UTC; five files and203 sources verified, `clock-fanout-review.json`. Raw fanout is explicitly not ownership: clk_74a16579 keepers vs1822 declared registers crosses PLLs/data. Separate backward clock-pin graph trace worker819315 completed17:21:28UTC in63s, five files/203 unchanged sources verified. `tools/review_register_clock_sources.py` follows documented incoming edge IDs to nearest declared clock target; `tools/review_register_clock_inventory.py` checks complete inventory and exact scopes. Evidence `register-clock-review.json`, raw ignored under `build/register-clock-source-retrieved/`.

17659 logical timing-netlist registers traced; no multiple targets.3366 keepers use actual7MHz thirdPLL output, including1565Pico/64ROM/300workRAM/3supervisorrelease/32MMIOresponse/1ready/16sampledbuttons.852APF bridge registers outside dual-domain mailboxes retainclk_74a; guestrelease3 retain112MHz; ce_7mp32/pix_clk75/pix_clk_90two unchanged. Two unresolved nodes are internal main/audioPLL_RECONFIGFMAX_CAP_FF, not new functional endpoints; check_timing no_clock remains0. No exception added and no physical timing claim. Logical-register counts differ from synthesis resources.

Next priority documented `docs/OSD_SUPERVISOR_PORT_REVIEW.md`: CPU-owned OSD byte-port currently112MHz output→Pico−4.456ns unplaced. Candidate move portA toclk_pico, preserve pixel-portB, but first fix/prove byte readback and registered output latency/ready. Current byte-address mux defaults to0 on read while native firmware uses read-modify-write. Need actualPico/extractedwiring/registeredRAM model and negatives before immutable map; changing clock alone is insufficient. Continue guest T80/sound/control ordinary timing review; no fit/assembly queued. Same30minheartbeat continues implementation, not polling completed traces. Preserve all frozen sources/failures/retrievedarchives/currentfittedDB. Fit remains subject to new measured estimate and all-corner/I/O/device gates.


## 11 October 2026: clock-fanout API recovery preserves first probe

16:54 UTC recovery: first clock-fanout probe failed on unsupported get_fanouts -clock; installed get_fanins supports that option but get_fanouts does not. Preserve original `build/supervisor-clock-fanout-review` failure and partial inventory. Fixed tool uses installed documented get_fanouts -no_logic; this is raw keeper fanout and requires reconciliation with clock pins/counts, not automatic domain acceptance. **Active recovery worker818495**, started16:53:59UTC, same mapped root, status `build/supervisor-clock-fanout-review-recovery/status.json`, outer `build/supervisor-clock-fanout-recovery-worker.log`; separate external tool/job and outputs. Same30minheartbeat refreshed. No source/SDC changes, fit or assembly. Next retrieve/hash recovery inventory, reconcile actual register domains, then continue OSD memory-return/control timing recovery.


## 11 October 2026: supplemental map corners verified and clock-source fanout started

16:51 UTC continuation: supplemental baseline/strict four-corner post-map audit completed16:28:52UTC in6m24s. All212 files/status hashes and203 unchanged mapped inputs verified; evidence `research/companion/supervisor-pll-qip-recovery/supervisor-endpoint-review.json`, raw ignored `completed-supervisor-endpoints/`. Default-corner/-post_map estimates across all four corners retained, not fitted closure. Strict Slow85 supervisor input−4.456ns is fast OSD RAM PORTADATAOUT→Pico instruction branch decode; guest CPU−9.587ns is T80 IR[3]→IncDecZ at112MHz; sound−3.453ns is jt12_div clk_en falling56MHz→jt12_sh_rst bits rising56MHz. SAA reset capture setup+1.482ns, receiver+.736ns, capture hold−.099ns unplaced. Endpoint reset/control/half-cycle paths remain ordinarily timed. Existing proposed CPUflags/disk data-only changes remain diagnostic, not adopted.

Clock-edge inventory successfully covers every register but its source names are local clock pins, not upstream PLL sources. Do not equate this with completed domain qualification. **Active read-only clock-fanout worker818163**, started16:51:25UTC, same root `/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf`; status **`build/supervisor-clock-fanout-review/status.json`**, outer `build/supervisor-clock-fanout-worker.log`. `tools/review_supervisor_clock_fanout.py` uses installed documented clock targets and get_fanouts -clock -no_logic to enumerate downstream keepers per actual clock, plus all mapped registers/counts. Review results and reconcile actual clock ownership and counts before claiming every supervisor/APF/guest consumer. No fit/assembly or constraints changed.

Next retrieve/hash fanout inventory/reports and203 input check; reconcile domains, then prioritize OSD fast→supervisor read-return architecture and remaining guest/sound/control paths using actual endpoint relationships before another candidate/fit. Preserve currentfittedDB/failedruns/verifiedarchives. Existing30minheartbeat remains; newfit requires measured estimate, allcorners/I/O/safety gates persist.


## 11 October 2026: strict map review verified and full clock-edge diagnostics launched

16:22 UTC continuation: enabled-data audit completed; all44 retrieved reports and203 unchanged mapped inputs verified. Evidence `research/companion/supervisor-pll-qip-recovery/enabled-review.json`; raw ignored `completed-enabled-review/`. Default-corner strict CPUflags setup−7.203ns vs proposed data-pin-only+1.725ns; diskseek−1.769 vs+7.159ns; hold unchanged+3.666/+0.819ns, reset recovery/removal unchanged+2.859/+5.318ns. Strict TAPlookup+.905/arithmetic+.595, index−2.361ns from guest control; globalstrict−9.587setup/−6.188hold. No production exception adopted; unplaced diagnostics only.

**Active supplemental post-map endpoint/clock-edge worker 817068**, started **2026-10-11T16:22:28.013570+00:00**, same root `/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf`. Status **`build/supervisor-map-endpoint-review/status.json`**, outer `build/supervisor-endpoint-worker.log`; tools in `/tmp/spectrumdeck-supervisor-endpoint-tools-ifpzvcgw`, hashes/job in `supervisor-endpoint-worker.json`. New `tools/review_supervisor_map_endpoints.py` adapts verified endpoint Tcl to -post_map, baseline/strict four corners and CPU/sound/supervisor/SAA scopes. It inventories every mapped register's clock edges using installed documented get_register_info -clock_edges, get_edge_info -src/-dst and get_node_info -name, not unsupported get_clocks -of_objects/all_registers -clock. Actual source/destination names must be reviewed; completion alone is not a consumer-clock qualification. Frozen source hash check before/after, existing-output guard, no source constraints or fit.

Next retrieve/hash supplemental reports, all203 inputs and clock-edge inventory; identify every supervisor/APF/guest clock source, review strict SAA/sound/supervisor memory/OSD paths and remaining TAP control. Decide a functionally justified correction or diagnostic fit only after these specific reviews. Fit requires new measured estimate and same30minheartbeat; no assembly/deployment. Raw report directories now explicitly ignored; concise reviews versioned. Current fitted32KiB database, failed candidates and verified host archives preserved.


## 11 October 2026: supervisor PLL map verified; strict endpoint review started

16:17 UTC continuation: recovery map/post-map **completed16:02:36 UTC in18m15s**, map998.56s. Retrieved and hash-verified96 reports and203 current input hashes; only LAST_QUARTUS_VERSION metadata differs from export, semantic QSF comparison verified. Review `research/companion/supervisor-pll-qip-recovery/map-review.json`; raw reports ignored under `completed-map/`. Resources15049 registers,1575008 block-memory bits,14 DSP,2 PLL; initialized8192×32 M10K ROM/four8192×8 AUTO work-RAM banks retain expected shapes. MainPLL112/56/7MHz outputs have zero-phase50% duty, counters6/12/96; legacy guest/video generated clocks and SDRAM inversion preserved. Clock coverage no_clock/multiple/generated0; I/O delay gaps28/214 remain. Physical RAM blocks and timing remain fitted gates.

MMIO response CPU-domain path post-map estimate+130.793ns, fast→CPU capture+7.891ns; SDRAM relay+7.812ns/transfer+3.493ns setup. Remaining default-corner unplaced setup: supervisor input−4.456ns (OSD RAM→Pico decode), global−5.252ns, ROM/download consumers−.763ns; multiple hold estimates negative, including global−6.188ns. These are estimates, not closure or physical failures. Continue strict CPU/SAA/sound/memory review and consumer clocks before fitting.

**Active strict/proposed post-map endpoint worker816501**, started **16:17:23UTC**, same frozenroot `/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf`; external `/tmp/spectrumdeck-supervisor-enabled-review.py`, status **`build/enabled-data-map-review/status.json`**, outer `build/enabled-review-worker.log`. Checks exact CPU/disk/TAP collections, no source constraints adopted. Same30minheartbeat updated; no fit/assembly. Next retrieve/hash status/reports and unchanged203-input vector, inspect strict/proposed CPUflags/diskseek/TAP estimates and guarded reset timing. Supplement every migrated consumer's actual PLLclock identity plus strictSAA/supervisor/OSD-memory paths; generic gate alone is insufficient. Installed API help confirms get_clocks lacks -of_objects and all_registers lacks -clock; use supported APIs/actual clock-path reports. VMfree1281MiB beforeaudit, retain1GiB launchguard and preserve allprevious failures/archives/currentfittedDB.


## 11 October 2026: generated QIP recursion diagnosed and isolated recovery launched

15:44 UTC continuation: **active QIP recovery map worker 814524 / Quartus 814547**, root **`/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf`**, started **2026-10-11T15:44:21.198203+00:00**; all 203 inputs verified. Archive SHA256 `fff718234d3fd3df26fa3d59455df8984de2fcd8e8bf9e1a0d6e9ab31d084564`. Status `build/quartus/candidate-flow-status.json`, outer `build/map-worker.log`; actual map still running after 21 seconds, 61.4% CPU. Same 30-minute heartbeat updated to this root. Map estimate **15–25 minutes** recorded before launch; no fit/assembly/deployment.

The prior supervisor PLL map failed after 11.21 seconds: Quartus Error125093, generated QIP includes itself recursively. All 203 failed-candidate inputs remain unchanged, all three retrieved failure reports verified; evidence `research/companion/supervisor-pll/failed-map-review.json`, raw logs `build/supervisor-pll-map-failure`. Both failed root and original generated IP are preserved. `tools/prepare_supervisor_qip_recovery.py` creates a distinct immutable export and removes precisely one self-include; missing/duplicate guards pass. Every RTL, firmware and SDC input remains byte-identical to the candidate whose full functional preflight passed. Recovery evidence `research/companion/supervisor-pll-qip-recovery/{preparation,map-worker}.json`.

Next retrieve/hash map reports and source vector; audit actual third PLL output and every migrated consumer, retained guest/video/APF clocks, MMIO/SDRAM/TAP/sector/download handoffs, strict SAA/CPU and memory endpoints. Preserve ordinary timing and prior failed evidence. Report a fresh measured fit estimate only after map review; no inferred closure from tool success.


## 11 October 2026: preserved completed candidates and launched supervisor PLL map

15:20 UTC continuation: **active supervisor PLL map-only worker 813446 / Quartus 813471**, root **`/tmp/spectrumdeck-supervisor-pll-map-20261011.qum7mdu_`**, started **2026-10-11T15:20:13.572246+00:00**. All 203 inputs verified; archive SHA256 `92190d4e1ae8671ecbbda964392d7f86e195fbe5a9a9958065fc0885cba9c40a`. Status **`build/quartus/candidate-flow-status.json`**, outer log `build/map-worker.log`; actual map running at 91.8% CPU after ten seconds.

VM space recovered to 1331 MiB (1328 after launch) after complete host preservation of the older completed MMIO and bridge candidates. All files, directories, symlink targets and modes match the before/after inventories and final inventory immediately before removal of their VM copies; no process was using those roots. Full inputs, failures, reports and databases remain recoverable in `build/vm-preserved/`; concise archive hashes/counts are in `research/companion/supervisor-pll/vm-preservation-review.json`. The current fitted 32 KiB database remains on the VM. The existing 1 GiB guard passed.

**Map-only estimate: 15–25 minutes**, documented before dispatch. The same 30-minute heartbeat now tracks this job. Next retrieve and hash reports/input vector, review the third PLL output and every migrated consumer, ordinary MMIO/SDRAM/TAP/sector/download handoffs, and strict SAA/CPU/memory endpoints. The generic clock audit alone does not qualify the new clock. No fit, assembly or deployment; fitting requires a reviewed map and a new measured estimate.


## 11 October 2026: integrated supervisor PLL export and bridge/loader preflight

Preparednew203-inputimmutablecandidate fromseparateverified32KiBbase, generatedPLL/QIP andguardedfullsupervisorclockmigration; originalguest/video/SDC/productioninputs preserved. FreshbaseCRT/capacitychecks pass. Fourteenactualadapter/mailbox/reset/controller/video/SAA/snapshot/routecases, realbridgeRAMbuffer andsquarewaveIOCTL→SDRAM3589physicalbytewrites/readinessnegative pass;203synthesisinputhashesunchanged. Repairedtestextractorregion afterduplicateclockanchor failure andlegacyfixture13000-clockwait afterstartupreadinessfailure; preservedfailurehashes. Docs/evidence `docs/SUPERVISOR_PLL_CANDIDATE.md`, `research/companion/supervisor-pll/`, base separate`supervisor-pll-base/`. No mapped/fittedvendorPLL/timingclaim, VMlaunch/cleanup/assembly/deploy. Next mapspacegate/fullclockconsumercheck andremainingstrictendpointreview beforefit.

## 11 October 2026: supported PLL generation and isolated supervisor wiring draft

InstalledLite25.1 generatoraccepts112/56/7MHz zero-phase50%Fractional-N normal/global for actual5CEBA4F23C8/speed8; completed14:49:05UTC, fivefileshashverified, generateddividefactors6/12/96. Actual-frequencydisplay0MHzplaceholders retained; no mapped/fittedproof. Isolatedguardedtopdraft migratesfullsupervisorclockisland preservingguest/video; no production/SDC changes. Ideal50%dutyphase0/6MMIO+actualPico pass202reads/207refs and1900CPUreads/1900writes each; nativesquarestartup8390writes/0reads passes andnarrowpulsecontrolrerun passes. Evidence `research/baseline-repair/supervisor-clock-review/`, updated `docs/SUPERVISOR_CLOCK_OPTIONS.md`; generatorrawvendoroutputs ignoredinbuild, AlteraIPtermsapply. No map/fit/cleanup/deploy; diskguard955MiBremains. Next distinctcompleteimmutableexport/QIP/audit+IOCTLbridge resettests andspace recoverywithoutlosingfrozencandidates.

## 11 October 2026: supervisor clock options and functional phase sweep

Reviewed actual divider/global route and separate guest/video versus supervisor clock consumers; candidate direction is an isolated supportedPLL7MHzoutput for entire supervisor island, preserving guest/video divider. No productionPLL/clock/SDC edits. MMIO protocol andactualPico fixtures now accept explicit ideal clockdelay;0/3/6/9ns allpass202peripheralreads/207references and1900CPUreads/1900writes withrealROM/RAM/ready wiring. Stopped-clock reset/held/cancelled/repeatedrequests retained. This is functional edge-order evidence, not PLL legality/analog/fittedtiming. Docs `docs/SUPERVISOR_CLOCK_OPTIONS.md`, results `research/baseline-repair/supervisor-clock-review/`. VMidle955MiB below1GiBguard; project-ownedroot sizes inventoried, no cleanup/archive/guardbypass. Continue isolatedclockcandidate preparation andremainingendpoint review before map/fit.

## 11 October 2026: SDRAM full-cycle capture relay candidate verified

Fitted failing SDRAM path has zero logic levels and 3.948 ns input-cell routing within a 4.464 ns half-cycle. Added sixteen-bit falling-edge relay; delayed read publication/ready by one controller cycle, preserving physical capture phase, held word/byte shortcut, commands and refresh. Ordinary audit guards all three banks and separately reports full-cycle/half-cycle setup and hold. Vendor fixture passes165reads/176writes/89refreshes, idle held data and reset at both capture/publication stages; five deliberate regressions detected, including missing completion delay. Actual extracted IOCTL→SDRAM passes3589physicalbytes and removed-ready negative. Evidence `research/baseline-repair/sdram-capture-relay/`, doc `docs/SDRAM_CAPTURE_RELAY_REPAIR.md`. Source license inventory refreshed; SDRAM remains GPL-3.0-or-later. No map/fit/physical qualification; frozen candidate unchanged. VM idle at13:57UTC,955MiB free below1GiB preflight; no disk cleanup or guard bypass. Remaining supervisor→fast failures share derived-clock skew and require clock-path review before more pipeline changes.

## 11 October 2026: CPU-domain MMIO capture candidate verified

Fast response now remains in fast_data; CPU captures word/permission before publishing ready. Production ready wiring unchanged; ordinary timing retained, no exceptions. Functional Verilator fixtures pass202mapreads/207references, actualPico1900changingreads/1900writes andnativeearlystartup8390writes. CPU-edge publication assertion detects pinned predecessor; initial make-space compile failure preserved/recovered in temporary directory. Evidence mmio-cpu-capture/{functional-results,negative-control}.json and docs/MMIO_CPU_CAPTURE_REPAIR.md. Audit separatelyguards32fast/32CPU/1permission andreportscapture/selection/CPUconsumer paths. No mapped/fitted closure claimed; frozen32KiB inputs untouched.

## 11 October 2026: all fitted corners reviewed; supplemental endpoints started

All8baseline/strictcornerscompleted12:50:48UTC;657retrievedreports/all199sourceshashverified. NegativeMMIOreturn physicallytraverses20.402ns against8.928nsrelationship, Slow85−8.239; SDRAMhalfcycle−1.500/TAPindex−1.640 andrelatedclockhandoffsnegative. StrictSAA−2.864revealslegacyMCPdependence. No clockcoveragegaps;28input/214outputdelaygaps retained; globalhold/recovery/removalpositive. Evidence fitted-timing-review.json; noclosure/adoption. Supplementalreadonlyworker808995/Quartus808996 started13:18:13UTC, CPU/Turbosound/supervisorfrom-to andpreciseflags/seek, baseline/strict4corners. Frozeninputsunchanged; nofit/assembly. CandidateCPUdomainreadcapture is an investigation direction, not implemented.

## 11 October 2026: 32 KiB fit capacity measured; setup timing fails

Diagnostic fit3h13m03s/zeroerrors11warnings, standardSTAcompleted; baseline/strict all-corner audits active. Seven selective reports/all199mapped source hashes verified. SupervisoractualROM32M10K/fourRAMbanks8each=64; fullcore14,173ALMs77%,202RAMblocks66%,15,996regs/14DSP/2PLL;154retimedLite25.1std. Standardworst setup−8.239nsSlow85C; Slow0−7.768/Fast85−.414/Fast0+.867. Otherstandardhold/recovery/removal/pulse summariespositive; detailedendpoint/coveragegate remainsopen. Evidence fit-stage-review.json; noresourceadoption, newfit, assembly/deployment. Await actualfailure paths before repair.

## 11 October 2026: agg23 utility applicability reviewed

Pinned `analogue-pocket-utils` at `78482d1b363606336f4535aa0adc2e957bc20558` and linked Chip32 simulator at `c358d70263383a133fcd303b19c3e559caf33c8b`. Byte comparisons confirm existing PSRAM/FIFO are exact upstream copies; audio is adapted. Recorded transport pacing/FIFO/reset limitations, incomplete Chip32 hardware opcodes, platform-banner versus renderer asset distinction and file-specific MIT attribution. Review is in `docs/AGG23_UTILITIES_REVIEW.md`, hashes in `research/agg23-utils/source-review.json`. No new RTL imported or upstream tests claimed. Keep supervisor architecture and frozen resource fit; prospective adoption follows transport and hardware gates.

## 11 October 2026: PSRAM earliest-drive and release review

PDFskill renders/visually reviews vendorFigure24/page35: tAADV usesADVfall, earliestOE-drive3ns andlatestdisable7ns separate fromdata validity. Retained conservativeADVrise70ns validmodel; strengthened0.5ns sampledobserver includesearly-drive/latest-release andcapturevalidguard.16actualcontrolleroperations pass; forcedFPGA-drive contention detected. Historical valid-window-only review preserved; vendor/render/source hashes recorded. No productionPSRAMRTL/frozen-fitinputs changed; physicalI/Oskew/powerup/capacity/device gates remain.

## 11 October 2026: memory resource map reviewed; diagnostic fit started

Reviewed88 map reports/199inputs, QSFmetadata only;8192-wordM10KROM/fourAUTO8192x8RAMbanks preserved.15,021regs/1,575,008bits/14DSP/2PLL, +262,144bits; actualphysicalRAMpacking remainsopen. All8192generatedMIFwordsmatchsource. Strict/proposed audit43reports/199unchangedinputs preservesreset/hold; unplacedCPU/disk/index/globalfailures retained andnoexceptionadopted. Preflightalldependencies andtwo balancedTcls beforefit. Diagnosticworker801319/Quartus801342 started09:16:08UTC inunchangedmappedroot; fit/STA/allfourbaseline+strictcorners, neverassembly. Estimate3–6hfrommeasuredpriorfits+80mtiming/audits; SAMEheartbeat30min confirmedbeforelaunch. Evidence memory32k/{map-review,rom-initializer-review,enabled-review,fit-preflight,fit-worker}.json. Allfrozeninputs preserved; productionallocation unchanged andqualificationgates open.

## 11 October 2026: resource map launch recovered

Corrected runner validates declared ROM capacity against actual ROM/RAM RTL widths and validcomplete initializer. Both16/32KiB inputs pass, five unsupported/mismatched/truncated/malformed controls rejected. Failed pre-Quartus root preserved; fresh199-input candidate from3b32bf7 repeatsupper-memory proof and productionhashguards. Recovery worker798588/actualQuartus798613 started08:03:45UTC and verifiedrunning. Authoritative root/status/archive/evidence in VM_CONTINUATION.md and memory32k/map-worker.json. Estimate15–25min; nofit orproductionallocationadoption.

## 11 October 2026: isolated 32 KiB supervisor map started

Prepared199 hash-verified inputs from28661cb, separate32KiB ROM/RAM candidate and full8,192-word initializer. Retained combined module code21,395B plus actual illustrative typed state/control buffer, staticRAM26,808B; native main does not invoke companion modules. Actual CPU upper-ROM/data/BSS proof passes4boots/2interruptions; truncatedRAM/fullROM negative fails storage check; capacity linker rejects overlap. Production16KiB regression passes10boots/2interruptions and old-startup negatives; production inputs unchanged. Initial worker798353 failed before Quartus at08:00:58 UTC because runner hardcoded4096words; failed root preserved. Added capacity/actualRTL/hex guards, both16/32KiB pass andfive malformed/mismatched controls rejected. Recovery usesnewfrozenroot. Initial attempt, root and archive in VM_CONTINUATION.md/research/companion/memory32k/map-worker.json. Estimate15–25min from measured prior maps, existing15minheartbeat retained. No fit/assembly/deploy; inference/packing, fulltiming/I/O/stack and device qualification remain open.

## 11 October 2026: actual CPU startup repaired

Production byte-loop CRT now copies data/zeros BSS before main. Five poisoned-RAM scenarios pass10 cold/warm boots and2 reset interruptions; old data/BSS omissions detected separately. Exact guards/input hashes and linker stack reservation checked. Real native main startup through production MMIO reaches marker with8390writes/0reads; nofullassetclaim. Native firmware rebuilt14137B (+68), combinedbudget21395B remains5011B over16KiB. Frozen VM inputs unchanged; nofit/assembly/deploy. Final tests use actual PicoRV32/sprom/spram and no memory model stub; preliminary results separate. Startup and budget docs/license hashes updated.

## 11 October 2026: combined firmware sizing and runtime dependency

Isolated RV32IMC no-GC link confirms original14069B and boot14581B fit16KiB; catalog18053B/controls21327B overflow, verified by actual unchanged production linker. Initial memcpy dependency failure preserved; added real MIT freestanding copy runtime with32832 sanitizer cases/no unresolved target symbols. No production firmware binary or FPGA allocation changed. Target state3500B + native6924B + max profile16384B=26808B before stack/transport; 32KiB ROM/RAM is a candidate requiring map/fit, not adopted. Source review identifies CRT startup gap (.data copy/.bss zero absent; spram reset not clearing memory), making poisoned-RAM CPU proof next before adapter integration. Evidence/docs and licensing inventory updated. VM idle, no fit/assembly/deploy.

## 11 October 2026: source and mapped I/O coverage classification

Enumerated all missing-delay ports from qualified clock audit; source comment removal retains original line evidence and avoids treating commented memory tie-offs as active. 123 output entries have constant/high-Z source evidence; all 28 inputs remain active. One aux_sda output remains unresolved. Recorded explicit SDRAM min/max delay formulas with missing board bounds, not guessed SDC. Original fan-in query used item IDs rather than collections and failed closed on ignored filters; output preserved. Read-only exact215 mapped-port recovery audit worker796674 completed07:14:56; frozen197 inputs unchanged, both report hashes verified. All123 source-static outputs have zero mapped fan-in; upper PSRAM DQ remains active. aux_sda has no driver but no exclusion; input-only bridge_spiss correctly has zero upstream fan-in without waiving timing. Two PSRAM outputs optimized constant under current map stay conservatively active. No fit or exception. Symbolic SDRAM min/max budget equations recorded; physical bounds and remaining APF/PSRAM contracts stay open.

## 11 October 2026: SDRAM map reviewed and actual loader integration tested

SDRAM map/clock gate completed 06:47:22 in 16m32s. All 82 report hashes verified, 197 source comparisons/QSF semantic diff confirm version metadata only. 14,992 regs, unchanged 1,312,864 memory bits/14 DSP/2 PLL. Sixteen falling and sixteen rising capture/data regs preserved; half-cycle estimates +3.493 setup/+4.368 hold, not fitted closure. Original DDIO discovery filter unmatched warning preserved. External clock probe completed 06:59:03, 197 inputs unchanged/seven report hashes verified; exact capture clock pins/source/output and forwarded waveform verified. Updated future audit guard and core-local generated clock, with explicit related-clock group membership.

First qualified SDC copy accidentally renamed pix_clk_90 through a text replacement; review caught/rejected it before commit. Original outputs preserved; corrected recovery includes exact existing clock-name/waveform and ignored-filter guards, separate outputs, no frozen-source mutation. Recovery completed07:02:04; all9 report hashes/197 unchanged inputs verified, exact local SDC hash and all three existing clock rows match, capture timing unchanged. No active Quartus job remains; no fit.

Actual extracted IOCTL FSM/dual-clock bridge RAM/core mux plus tuple and corrected SDRAM pass 3,589 physical byte writes through ROM/media routes, 1,024-byte blocks/tails, delayed initialization, 340 refreshes and completion drain. Removing ram_ready guard deliberately fails physical address scoreboard. Host/APF completions supplied, other guest masters tied idle, no full memory readback/physical/device claim. Evidence and reproducible test committed with source hashes. External I/O delays remain open.

## 11 October 2026: PSRAM vendor and pin schedule reviewed

Read/downloaded actual vendor datasheet after the web PDF fetch timed out. Unmodified 56MHz PSRAM observer passes 16 requests across both die selects/four byte masks, mutually exclusive CE and timed forced read pattern. Ideal-pin data setup/OE capture 35.714ns, operation 89.286ns and CE-high gap 17.857ns exceed corresponding async requirements; no write-readback/capacity/physical-skew qualification. Recorded vendor PDF/source hashes and limitations. Static clock/ignored WAIT are vendor-supported. No PSRAM RTL/SDC mutation. Actual buffered IOCTL ram_ready gate distinguishes this core from the skill KB-028 community loader-rate lead; integrated corrected-memory/FSM fixture remains next. SDRAM map continues unchanged.

## 11 October 2026: strict index audit and SDRAM correction

Index strict/proposed audit completed 06:16:01, all 197 candidate inputs unchanged and 43 retrieved reports hash-verified. Strict lookup +0.973 ns and arithmetic +0.595 ns; index control remains −2.271 ns from tape_ready in an unplaced estimate. Data-only proposals give CPU +1.123 ns and disk +5.579 ns, hold/reset unchanged; no production MCP added. Summary `research/baseline-repair/tape-seek-repair/index-enabled-data-review.json`.

Corrected inherited fixed-112MHz SDRAM CAS/capture, initialization, activation/refresh waits and idle refresh scheduling. Actual-source bounded vendor model passes 176 writes/163 reads/86 refreshes, byte masks/cache, sustained/idle traffic and reset during delayed READ. Four deliberate timing regressions fail as expected. Added half-cycle capture-transfer audit guards. GPL notice retained and source inventory refreshed. Baseline observation pins old source commit. Physical I/O delays, board uncertainty, PSRAM and hardware qualification remain open; no fit/assembly/deployment. Isolated map-only worker 794056 started 06:30:50 at `/tmp/spectrumdeck-sdram-repair-20261011.qufo2zp9`, source ff44167, all 197 inputs verified, 15–25min estimate. Continuation records capture-transfer, mapped DDIO and integration gates.

## 11 October 2026: index map complete and SDRAM protocol gates identified

Index map/clock audit completed 06:13:15 in 16m13s; 80 selective report hashes verified and 197 source comparisons show only QSF metadata changes. Strict/proposed audit worker 793176 includes guarded five-register index scope; frozen inputs unchanged. Baseline index estimate fails mod control −1.838ns; legacy-MCP lookup/arithmetic margins are not closure.

Read the actual Pocket SDRAM vendor datasheet and observed unmodified controller commands with ideal DDIO stub. CAS 2 at 112MHz violates its 12ns minimum period; two-edge activation/read and eight-edge refresh spacing also fall below 18ns/80ns limits. Recorded reproducible source-hashed evidence and correction/model gates. No production controller mutation, fit, assembly or deployment. Native Icarus could not elaborate inherited procedural inout/declaration ordering; Verilator runs actual source unchanged. No memory-data or hardware qualification claimed.

## 11 October 2026: mapped data scopes verified and TAP index stage added

Recovered strict/proposed audit completed 05:44:26; all 197 inputs unchanged and 39 report hashes verified. Exact data-pin proposals accepted, hold relationship/slacks and CPU reset recovery/removal unchanged. Remaining global estimates fail unplaced control/reset paths. Strict tape lookup −4.542 ns still combines index decrement/selection and array mux; added five-bit index and lookup-pending stage, preserving inhibition/cancellation. Strengthened tests distinguish neighboring entries and the extra lookup edge; 67 navigation and 10,000 equivalence cases pass. GPL notices/hash retained. Next isolated map/audit estimated 15–25 minutes; no production data exception, fit or deployment. Started worker 792419 in `/tmp/spectrumdeck-tape-index-20261011.zor_gvot` with 197 verified inputs; continuation records map and strict review gates.

## 11 October 2026: TAP map reviewed and precise enabled data audit launched

Map/audit completed 05:30:04 UTC in 16m45s. Twenty-five lookup and address registers preserved; 14,968 total registers (+53), unchanged memory/DSP/PLL. All 197 input hashes verified with QSF metadata-only difference; 82 retrieved report hashes match. Lookup estimated setup −2.401 ns is mod[1] control from ce_7mp, not the old combined arithmetic cone. Baseline arithmetic estimate retains legacy multicycles; strict scope audit required.

Initial data audit failed closed on MCycle* matching six registers including MCycles. Preserved failure; audit-only recovery worker 791700 uses exact MCycle[*] and separate outputs. Proposed constraints remain diagnostic and data-pin-only; no RTL/SDC mutation or fit. I/O inventory explicitly retains active SDRAM and PSRAM interfaces as open timing gates, with no guessed delays.

## 11 October 2026: actual u765 weak-sector enable proof

While TAP synthesis runs, actual u765/RAM/track ROM passes 126 weak-sector drive/length/multiplicity/version cases plus 32 write boundaries. Disabled edges and reset hold i_bytes_to_read/i_seek_pos; source assignment inventory confirms their CE branch placement. Added reproducible temporary-scope fixture and hashed evidence. No production RTL/SDC mutation. Next mapped data-pin counts, clock and hold-edge review before a narrow exception; not complete DSK/APF qualification. TAP worker 790250 remains in map.

## 11 October 2026: staged TAP previous-block navigation

Implemented lookup capture followed by seek arithmetic, pending-seek read/playback inhibition and old-data discard on commit; unload/mode changes cancel. Actual TAP fixture passes 67 navigation cases plus 10,000 non-navigation TAP/CSW equivalence edges against pinned original RTL. TZX player stubbed, no TZX qualification. GPL notices preserved and source-license hash updated. Added post-map lookup/arithmetic endpoint reports. Next immutable map-only run estimated 15–25 minutes; no new data exception, fit or deployment. Started worker 790250 in `/tmp/spectrumdeck-tape-seek-20261011.zj9nlofk` after all 197 exported inputs verified. Continuation records result/report gates.

## 11 October 2026: strict reset review and scoped asynchronous clear exception

Baseline/strict reset audit completed; strict consumer recovery +2.859 ns/removal +5.318 ns, setup +0.734 ns/hold +5.448 ns, all post-map estimates. Added only a three-pin clrn exception with a fail-closed count, then validated identical generated SDC against the frozen map. Qualified audit completed 04:55:58 UTC; chain data timing and CPU consumer margins unchanged, only intentional async input recovery/removal scopes empty. All 23+16 report hashes and candidate before/after hashes verified (QSF version metadata recorded). No active Quartus workers, fit or deployment. Tape reset/ready source review identifies a CE-bypassing update boundary, requiring readiness proof or staged navigation before exception use. Remaining CPU/u765/tape data and external I/O gates recorded in continuation.

## 11 October 2026: CPU reset map complete, strict reset audit started

CPU-release map/post-map clock audit completed at 04:31:41 UTC, 16m38s total (911.53s map). Exactly three preserved reset-release stages and actual clrn pins found; 14,915 registers, 1,312,864 memory bits, 14 DSP and two PLL. QSF semantic difference is only LAST_QUARTUS_VERSION metadata; raw reports retained locally and summary versioned. Baseline input recovery −2.729 ns remains visible. Consumer recovery +11.787 ns is affected by legacy CPU Setup End 2, so no normally timed reset verdict is claimed.

Read-only post-map baseline/strict reset audit worker 788779 runs against the same immutable candidate, removing 36 multicycles only in generated diagnostic SDC. It verifies candidate inputs before/after, records QSF changes for review and hashes reports. No fit, new exception, assembly or deployment. Continuation identifies active worker/status and remaining reset/tape/u765/I/O gates.

## 11 October 2026: actual CPU enable and register selection evidence

GHDL actual T80/T80pa test passes 20,001 edges, 5,992 arithmetic fetch samples and 1,127 flag changes under simultaneous enables, pauses, WAIT, BUSRQ, DIRSet and repeated reset. Temporary assertions verify no adjacent positive enables, F hold/restore selection and MCycle hold outside normal CEN. All seven source hashes match locally. Production VHDL unchanged; no new timing exception or fit. Recorded source-derived successor check separately from simulation and retained startup warnings. Evidence `research/baseline-repair/t80-enable-cadence/results.json`; path-specific limits in `docs/ENABLE_TIMING_PROOFS.md`. CPU reset candidate remains healthy in map, worker 787275; next retrieve mapped pin/reset reports, then continue narrow CPU/tape/u765 and I/O proofs.

## 11 October 2026: functional CPU release and qualified snapshot restoration

Implemented a separate preserved three-stage CPU release chain from combined guest/APF and functional reset requests on clk_sys. T80pa now uses its final output. Snapshot loader holds restoration until this actual release, provides four accepting edges, and cancels a previous pending restore on a new download. Peripheral reset meanings and timing constraints remain intact.

Production-wiring/actual-loader fixture passes a complete 48K Z80, delayed hardware model ack, overlapping reset producers, nine stopped-clock producer cases, partial release reassertion, mode exclusions and stale cancellation. Its final 241 signal vectors replay through actual VHDL T80/T80pa and four restores are accepted. Source and vector hashes verified locally. Fourteen existing bridge fixture executions pass; decoder equivalence deliberately allows the changed new-file REGSet cancellation while retaining known completed-file window and decoder/memory comparisons.

Map-only immutable candidate `/tmp/spectrumdeck-cpu-release-20261011.eK5ua6rG`, worker 787275, verifies 197 inputs. Estimated map/audit 15–25 minutes, no fit queued. New audits require the three CPU-release registers and inspect input/consumer setup/hold/recovery/removal and pin identities. No new false path or multicycle added. Next gate: actual mapped pins/reset fan-in and normally timed final-stage recovery, plus remaining CPU/tape/u765/I/O proofs. Evidence `research/baseline-repair/guest-cpu-reset-repair/`.

## 11 October 2026: memory-clock map reviewed and actual T80 test enabled

Memory-clock candidate completed map and post-map clock gate at 03:47:15 UTC in 16m33s. Selective reports retrieved and hashes verified; 196/197 source inputs unchanged, QSF only metadata/line endings recorded explicitly. Registers/memory/DSP/PLL resources unchanged; ALMs unavailable pre-fit. Broad supervisor estimated setup +1.297 ns; estimated MMIO hold −4.478 ns remains unplaced, contrasting the predecessor's positive fitted MMIO evidence. Global and sector estimates remain open, not fitted qualification. No new fit.

Prepared isolated, unprivileged GHDL runtime and passed actual T80/T80pa VHDL interface test: reset dominates restore; CE-off restore and paused PC retention; first restored fetch; immediate architectural reset and next-edge idle bus strobes. Local/VM hashes match all seven sources. Retained startup metavalue warnings. Added reproducible `tools/test_t80_reset_restore.py` and archived interface evidence. Next: qualified functional CPU release and loader restore sequencing, integrated signal replay, then exact reset pin/exception inspection and remaining enable/I/O proof gates before a fit.

## 11 October 2026: enable cadence and functional-reset sequencing review

At 03:39 UTC the memory-clock candidate remains in synthesis. Added a bounded production-RTL cadence check: all 6,400 legal adjacent mask/CPU-enable/phase pairs and 32 speed/tape selector inputs pass, demonstrating no adjacent u765/tape/WD enables. This is cadence evidence only; no exception applied and controller/path/hold proofs remain required.

Actual T80 review identifies snapshot DIRSet ahead of ClkEn, so MCycle-to-F needs a sensitization proof rather than a blanket gated-register claim. Actual tape rewind path combines block-list lookup and subtraction; its other address updates are ungated. Functional CPU reset requests bypass the existing APF guest-release chain. The snapshot loader holds REGSet through four edges after raw reset release, leaving only one restore edge after a proposed three-stage CPU chain. Preserve restore until observed CPU release before implementing that correction; a chain-only patch could lose a snapshot when another reset remains active. Rationale in `docs/GUEST_CPU_RESET_REVIEW.md`; frozen candidates unchanged.

## 11 October 2026: complete fitted diagnosis and supervisor memory correction

Recovered baseline/strict four-corner audit completed at 03:21:04 UTC with final source/tool checks passed. The fitted MMIO scopes pass both constraint modes, but overall timing fails. Strict setup minima are CPU −6.193 ns and tape −5.079 ns; Slow 85C reset recovery also fails −0.068 ns on supervisor Fn[11] -> T80 reset pins. These reset violations were retained in the complete review rather than being inferred from baseline recovery. See `docs/FITTED_MMIO_TIMING_REVIEW.md` and `fitted-all-corner-review.json`.

Moved only supervisor ROM and bridge-buffer consuming read ports to `clk_pico`; APF write clock, ready protocol, guest clock/enables and constraints remain unchanged. Eleven ROM/RAM regression cases pass, including four new clock-comparison cases against actual PicoRV32 fetch/data and firmware startup. Production-ready/MMIO fixture extracts the actual ROM clock and passes 1,900 changing reads, 1,900 writes, RAM readback and real startup. New buffer fixture extracts actual IOCTL FSM, RAM wiring and APF RAM implementation; old and corrected clocks pass zero/1/3/4/1024/1027/2049-byte transfers, stalls, offset carry, failure and active reset cancellation. No host/consumer collision or end-to-end APF guarantee is inferred.

Separate immutable candidate `/tmp/spectrumdeck-memory-clock-20261011.bJX2Qpee` verified 197 inputs and started map-only worker 784947 at 03:30 UTC. Expected synthesis/post-map interval 15–25 minutes, checks stay every 15 minutes. No further fit queued. Next: retrieve map evidence; review exact CPU/tape update cadences, guest reset deassertion, u765 weak-sector arithmetic and active I/O constraints before the next fitted candidate. Source-license inventory updated; inherited restrictions retained.

## 11 October 2026: full fitted baseline and enable proof boundaries

All four baseline corner audits completed; strict comparison is active at the 03:09 UTC check. Retrieved baseline reports and 36-line removal provenance. MMIO response/bank/control scopes are positive at every baseline corner, minimum reported setup +0.570 ns / hold +0.211 ns. Core qualification still fails on the previously identified u765/ROM/buffer paths; strict and post-audit input verification remain pending. Full baseline findings: `fitted-baseline-review.json`.

Reviewed production enable/update branches while awaiting strict reports. Every u765 turbo mask retains bit zero, providing a lead for a two-edge source/destination stability proof on the specific weak-sector bytes-to-seek path. No exception is added without full assignment/hold/collection checks. Tape and Turbosound include ungated every-edge logic, so broad hierarchy exceptions are not justified by peripheral CE alone. CPU positive/negative enable phases require per-path review. Boundaries and required checks are in `docs/ENABLE_TIMING_PROOFS.md`. No new fit, source mutation in the VM, assembly or deployment.

## 11 October 2026: partial fitted baseline endpoints reviewed

At 02:54 UTC the baseline audit remains healthy and active. Retrieved finished Slow 0C and Slow 85C reports. The MMIO response bank/selection/control and response-to-CPU scopes pass setup/hold in those two corners, while direct raw disk/status-to-CPU scopes contain no paths as expected after the topology change. This is not an all-corner or strict qualification.

Remaining baseline endpoints: u765 bytes-to-read -> seek-position setup −0.249 ns (0C) / −0.306 ns (85C); supervisor ROM -> CPU setup −0.128 ns (0C); bridge RAM -> IOCTL byte output hold −0.004 ns (85C). Source review identifies conditional weak-sector arithmetic and the fast-clock ROM/bridge-buffer to divided-CPU boundaries. Source remains unchanged until the complete baseline/strict review. Partial findings, endpoint names and report hashes: `research/baseline-repair/mmio-response-repair/fitted-partial-review.json`. No new fitter or deployment.

## 11 October 2026: sector ownership mapped and fitted audits resumed

Sector map/post-map/clock gates completed at 02:35:32 UTC. Ownership capture estimates are −0.892 ns setup / +0.537 ns hold; consumers +4.747 / +0.109 ns. Worst capture crosses related `ce_7mp` to system clock through slot identity, with −5.940 ns estimated clock skew. Clock coverage passes; active I/O delays remain unreviewed. Of 193 exported files, 192 match; QSF changes are only Quartus version metadata and four line endings. Archived reports and concise `post-map-review.json` preserve provenance; no fitted qualification is claimed.

Recovered audit worker 782403 has begun baseline-all-corners against the completed MMIO fit. No new fit is started. Added fail-closed timing report headline parsing after an initial local summary missed negative detailed rows labeled `Slack (VIOLATED)`; the corrected summary includes all negative estimates and separate no-path results. Three parser tests pass. Future exports now include the strict helper and resume driver; the existing immutable candidates are unchanged. Next gate: all fitted baseline/strict endpoints, then a justified correction.

## 11 October 2026: standard STA and audit tooling recovery

Standard STA completed in 32m36s with 0 errors/3 warnings. Parsed all four corners: Slow 85C setup −0.306 / hold −0.004 ns; Slow 0C setup −0.249 / hold +0.281 ns; Fast 85C setup +4.423 / hold +0.081 ns; Fast 0C setup +4.848 / hold +0.062 ns. Recovery, removal and minimum pulse width are positive at every reported corner. Active I/O coverage and exception validity remain open; this is still a failing candidate.

The fit/audit worker stopped after STA because the candidate export lacked `run_strict_timing_audit.py`. Preserved original failure and driver; added dependency preflight plus `--audits-only` recovery in a separate status/report directory. Uploaded only audit tooling, preserving the 188 fitted source hashes. Recovery worker 782403 is queued behind the now-running sector-ownership map/post-map flow, then runs baseline/strict four-corner audits using the existing fitted database. Added explicit CPU/tape/turbosound scopes to those diagnostics. Three host orchestration regressions pass: missing dependency fails before fit, recovery reuses fit/STA and preserves original status/SDC, incomplete STA is rejected. No second fit or assembly is started. Detailed paths and post-audit hash verification are pending.

## 11 October 2026: MMIO baseline fit completed

At the 01:54 UTC scheduled check the diagnostic fit had completed in 01:41:15 with 0 errors and 11 warnings. Fitted usage is 14,006 ALMs / 18,480 (76%), 168 / 308 RAM blocks (55%), 1,312,784 memory bits (42%), 14 DSPs and 2 PLLs. Archived fit report/summary hashes match the VM. The Analogue skill's edition parser confirms Lite 25.1std.0, performance retiming/duplication/combinational synthesis enabled, and 291 registers retimed. This supports the applicability of retiming on this exact edition/device/run, without asserting that it fixed timing.

Standard STA remains active, then the worker runs baseline and strict audits at all four corners. Live STA output includes −0.004 ns hold on `ce_7mp`, so no timing pass is claimed. Source verification after the complete worker and detailed fitted paths remain required. The sector ownership map remains queued and is not part of this fitted baseline. No assembly/deployment or new fit was started. Concise evidence: `research/baseline-repair/mmio-response-repair/fit-review.json`; next step: retrieve finished STA and baseline/strict endpoint reports, then select a measured correction.

## 11 October 2026: scheduled continuation and boot preparation

User authorized 15-minute VM checks and continuation of the roadmap; future fit runs require an estimate and 30-minute checks. Heartbeat `spectrumdeck-vm-and-implementation` is active; immutable job identities and decision gates are in `VM_CONTINUATION.md`. At 01:39 UTC the MMIO fitter was active at 94 minutes, 99.9% CPU, with sector-ownership map still queued. No fitted result or new fit was available.

Prepared `boot_session.c/.h` from the reviewed skill/APF boot contract. Asset tasks start only after Reset Exit, follow font/palette/catalog order and carry epoch/sequence identities. Missing catalog enters held recovery with explicit native boot; Play/native release requires independently verified guest prerequisites. Resets, stale results, deadlines and counter exhaustion fail closed. C sanitizer fixtures pass; freestanding RV32I compilation has no undefined runtime symbols. This is standalone firmware preparation, not an implemented APF backend or hardware guest hold. See `docs/BOOT_SESSION.md`; actual call-path/Pocket qualification remains open. No running candidate source was modified.

## 10 October 2026: M0 baseline repair and M1 ROM experiment started

Working fork: workspace root, branch `spectrumdeck/baseline-repair`, upstream `https://github.com/dave18/OpenFPGA_ZX-Spectrum.git`, base commit `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b`. This is a local development fork; no GitHub repository, PR or release has been published. Research snapshots and the original 18-file build archive remain unchanged.

### First changes

| Change | Purpose | Evidence / remaining gate |
|---|---|---|
| Explicit `.text.start`, linker `KEEP`, `ENTRY(_start)` and address assertion | Startup must match PicoRV32 reset at zero regardless of object filenames/paths | Corrected ELF `_start` and entry both zero; boot harness reaches guest-reset write |
| `tools/build_firmware.py` | Repeatable firmware build with independent ELF/symbol guard, complete ROM initialization and input/tool manifest | LLD build produces 14,069-byte binary; padded 16 KB initializer has 4,096 words |
| Synchronous registered-data `sprom.v` with M10K preference | Recover logic previously used for combinational firmware ROM | Equivalent simulation behavior; actual inference/resource report pending Quartus |
| Explicit blank `keyboard.mif` | Replace missing-file fallback with reviewed deterministic OSD initialization | Same intended zero contents as prior Quartus fallback; not a recovered keyboard picture. Device test remains open |
| QSF constraint/reference cleanup | User SDC loads through APF once; remove references that loaded no absent source | Source diff is minimal; synthesis/timing reports must confirm warnings/loading |
| Generated `ce_7mp` clock declaration | Model the actual 7 MHz, one-parent-cycle pulse against its 112 MHz generating clock | Clock inventory specifies `{1 3 33}`; fitted node matching/waveforms still need TimeQuest |
| Simulation/export/Quartus scripts | Test before synthesis, freeze exact source/firmware inputs, preserve status and logs | Source export contains 178 checksummed inputs; isolated VM map job running |

The first constraint pass intentionally leaves pixel clocks, related-PLL asynchronous groups and broad timing exceptions visible for the next audit. It does **not** establish timing closure. No companion renderer, catalog or game-launch UI has yet been implemented in HDL/firmware.

### Important correction to the earlier investigation

The preserved diagnostic firmware ELF places `_start` at `0x274c` and `make_upper` at zero. The absolute object paths used in the GNU-linker substitution did not match the script's `start*(.text)` ordering. PicoRV32 resets at zero, so this initializer is not a runnable reproduction. Original placement/slack reports still describe that diagnostic input; they must not be presented as a tested working upstream build. This finding says nothing about the correctness of upstream's distributed bitstreams or its ordinary LLD build.

The linker section/entry assertion and independent symbol check fix the local build and prevent recurrence. A regression specifically rejects the earlier ELF. The new CPU harness verifies meaningful startup progress, rather than relying on a linker exit code.

### Verification completed

`python3 tools/test_baseline.py` passes:

1. All 256 test ROM addresses, plus 10,000 mixed chip-enable/reset/output-enable transitions, match the upstream ROM's observable behavior.
2. Two PicoRV32 instances (old/new ROM) execute the same compressed/integer probe with varied memory wait states; load/store and multiplication signature passes in 114 CPU cycles / 16 accepted transactions.
3. Both execute the corrected actual firmware and reach the guest-reset status write with matching bus-visible behavior in 54,400 CPU cycles / 12,748 accepted transactions.
4. The reset-vector guard rejects the archived invalid ELF.

The harness initializes RAM to zero and models the 16:1 parent/CPU clock relationship; APF, Spectrum/ULA/audio/media and physical timing are not simulated. Icarus warns about upstream's descending-array `$readmemh` convention; both implementations use the same convention and compare identically. These passes qualify the ROM/startup experiment, not the complete core.

Python scripts compile; `git diff --check` passes with the upstream CRLF convention preserved. Detailed simulation and build records are in [research/baseline-repair](research/baseline-repair/).

### Quartus experiment

Candidate snapshot exported after passing tests. Firmware hex SHA-256: `44d21b50476bbf2bcd9432b6fb57599f7846dc957b02e1c0f66302341bd451a7`.

VM directory: `/tmp/spectrumdeck-m0m1-20261010.dhBW0k`.

Command: `python3 tools/run_quartus.py map --quartus-bin /home/taualpha/intelFPGA_lite/25.1std/quartus/bin` (isolated uploaded tree). Started 10 October 2026, 08:38 UTC / 09:38 Lisbon. It writes `build/quartus/map-status.json` and `map.log`; the outer driver log is `map-driver.log`. Original source/tool/firmware manifest is local in `research/baseline-repair/input-manifest.json`.

**Status at handoff: synthesis running.** Its elaboration log now reports inferred `altsyncram` for `core_top:ic|sprom:pico_rom|mem_rtl_0`, so Quartus recognizes the new memory structure. Final mapping, resource savings and timing are not yet established; wait for the completed reports. The earlier synthesis took 16m36s and full compilation 1h51m50s; those are historical runtimes, not a guaranteed ETA for this candidate.

### Next concrete work

1. Recover map summary/report and inspect ROM RAM inference, initialization and hierarchy. Compare raw ALUT/RAM figures with the diagnostic report cautiously: firmware layout/linker/padding also changed. For an isolated savings comparison, synthesize the same corrected firmware using the legacy ROM as a control.
2. Verify fitted clock-pin names and `ce_7mp` waveform; audit duplicate SDC loading, pixel clocks, related PLL groups and all broad multicycle/false paths. The PicoRV32 hierarchy's blanket two-cycle exceptions particularly need review: its registers advance on native CPU clock edges, unlike a clock-enabled T80 path.
3. Run a full combined fit/timing build after the reviewed constraint pass. Archive all corners, detailed paths, coverage and resource deltas.
4. Test the corrected baseline on actual Pocket before closing M0. Then proceed to M2's independent SRAM colour screen and 20-cover fixture.

### Reproduce locally

```sh
python3 tools/build_firmware.py
python3 tools/test_baseline.py
python3 tools/export_quartus_input.py
```

Use installed RISC-V-capable LLVM Clang, LLD and LLVM objcopy/nm; use Icarus Verilog for tests. Paths can be supplied through the `SPECTRUMDECK_*` variables in the scripts. On this machine, matching LLD 23.1.1 was staged only in ignored `build/toolchain`; its verified Homebrew bottle SHA-256 is `f45771107f9000a99613b4d8596f5a08554dcbf10e4d563037bae8d0c4ed86ba`. Bottle dependency paths were relocated to the existing LLVM and local LLD libraries; no system package was upgraded. New environments should use their installed matching toolchain rather than assume this private staging path exists.

For Quartus, extract the export in an isolated folder, then run `tools/run_quartus.py map` or `full` with `--quartus-bin`. The verified firmware manifest is included. `tools/audit_timing.tcl` is the starting report script after fitting; its expected node names are assertions to validate, not proof that an unrun script succeeds.

## 10 October 2026: synthesis recovered, clock audit and pause repair

### Completed ROM synthesis evidence

The first corrected candidate map finished successfully at **08:53 UTC / 09:53 Lisbon**, exit 0, 257 warnings, 15m30s driver wall time. Quartus Lite 25.1std.0 Build 1129 maps the 4,096×32 supervisor ROM to M10K with **131,072 embedded bits, zero combinational ALUTs and zero dedicated logic registers in its hierarchy**. The generated MIF was recovered and every one of its 4,096 words matches the verified firmware hex.

Total synthesis estimate is **14,353 ALMs needed**, versus 16,591 in the earlier diagnostic map; total block memory is 1,307,744 bits. This comparison includes changed firmware layout/initialization and is not an isolated legacy-ROM control. Neither the estimated ALM count nor ROM hierarchy ALUT reduction establishes fitted free space. Physical block allocation, routing and timing remain open.

Archive: [quartus-map](research/baseline-repair/quartus-map/), including reports/status/logs, ROM MIF verification and checksums. Initial snapshot/source manifest remains unchanged.

### Actual TimeQuest audit and corrected interpretation

Ran post-map TimeQuest on the candidate. It matched the actual divider pins and loaded the user SDC once through APF. The first pulse declaration matches the parent relationship and 6.25% duty cycle. Replaced independent pixel base clocks with generated clocks, grouped related main PLL outputs/descendants together, retained independent bridge/audio-reference families, removed blanket PicoRV32 and 56→112 MHz multicycle allowances, and moved uncertainty derivation after generated clocks.

The installed Lite SDC API rejects get_clocks -include_generated_clocks. Replaced that attempted syntax with explicit clock-family patterns and reran successfully; both attempt logs are preserved. All three generated divider clocks match the expected edges and master. Propagated period is 142.848 ns due to the APF reference-period rounding.

**Important correction:** the earlier direct RTL search missed CPUClk's indirect clock path through ce_cpu_p. Removing the fabricated 3.5 MHz base declaration exposed one unclocked endpoint: **pause_z80**. TimeQuest confirms the indirect clock consumer. This failed clock-coverage gate was preserved and the automated driver demonstrably rejects it before fitting.

The revised pre-fit estimate exposes -11.648 ns worst setup from img_mounted[1] to ULA configuration/palette registers. This is not a routed result. It identifies paths to inspect after fitting, rather than justification to reinstate asynchronous cuts. External timing coverage remains incomplete: 28 inputs and 214 outputs lack delay constraints in the mapped netlist, including bidirectional/unused pins.

Detailed retained exception/interface scopes, warnings, reports and corrections: [constraint review](research/baseline-repair/constraint-audit/REVIEW.md). This is a partial audit, not sign-off.

### Pause RTL repair and verification

Moved pause_z80 from posedge ce_cpu_p to posedge clk_sys with if(ce_cpu_p). This removes the dynamic fabric clock while retaining the positive guest-enable handoff. A supervisor write coincident with that enable is now sampled on the next parent edge, rather than relying on derived-clock delta ordering.

The dedicated regression extracts the actual source divider and both old/new pause blocks. It passes **50,000 guest-enable comparisons and 117 pause/release requests**, across normal plus four turbo modes, with omitted normal pulses representing contention; it also checks same-enable request sampling and holding while guest enables stop. Legacy equivalence is limited to requests stable before the positive enable. T80 instruction execution, complete contention logic, pause/audio transients and actual Pocket behavior are not simulated. This repair does not implement coherent system pause or qualify save states.

Re-ran the ROM/probe/actual-firmware/reset-vector regressions: all four still pass. Python compilation and git diff --check pass. Upstream CRLF source format is preserved.

### Fresh gated build started

Because pause logic changed, the existing map database cannot qualify this candidate. Started a fresh isolated build with **179 verified inputs**:

- VM directory: /tmp/spectrumdeck-pause-repair-20261010.OKGdfu
- Driver PID at launch: 745061
- Command: python3 tools/run_candidate_flow.py --quartus-bin /home/taualpha/intelFPGA_lite/25.1std/quartus/bin
- Flow: map → post-map audit → generated-waveform/no-clock coverage gate → fit → standard timing analysis → detailed fitted audit
- Record: [pause-clock-repair](research/baseline-repair/pause-clock-repair/)

The process is running at handoff. It records per-stage status/logs and stops on tool or clock-gate failure. Successful flow completion is explicitly diagnostic: remaining timing exceptions, active I/O delays, all required timing corners and device validation must be reviewed before release. No new bitstream has been assembled or flashed.

The tools now support separate map/fit/sta/asm stages and report complete Quartus version output. The original map status retained its old first-line-only version field; the archived map summary contains the complete version.

### Next gates

1. Recover the fresh map and clock-coverage result; verify the indirect pause clock is gone. If the gate fails, fix the actual endpoint before fitting.
2. Recover fitted resources, all-corner STA, detailed setup/hold paths and coverage. Inspect the newly visible supervisor/configuration crossings and pixel/output paths.
3. Narrow or remove remaining unjustified T80/peripheral multicycle and reset/configuration/pause false paths; classify external delays from actual interface requirements.
4. Assemble only a clearly labeled diagnostic candidate once reviewed; run the corrected baseline on Pocket.
5. After M0/M1 gates, start the independent colour renderer/20-cover library spike.

### VM status check — 10 October 2026, 11:03 Lisbon

The isolated pause-repair candidate has completed synthesis successfully (exit 0, 906.54 seconds) and passed the post-map clock-coverage gate: no_clock, multiple_clock and generated_clock each report zero problems. The clock report contains no ce_cpu_p/CPUClk clock rows. Fitting is active: quartus_fit PID 745678 had run for about 36 minutes at 100% CPU when checked, with its latest log showing placement preparation after physical optimization. Fitted resource and timing reports are not available yet. The existing driver proceeds to STA and the detailed fitted audit after fitting; no new build was started.

Snapshot: [latest-vm-check.json](research/baseline-repair/pause-clock-repair/latest-vm-check.json). Access uses the VM's existing localhost SSH forward on port 2222; the UTM guest agent is unavailable. No programming file was assembled or deployed by this check.

### Continued baseline review

The user installed qemu-guest-agent successfully. UTM can now read the VM hostname and query network addresses. The installed UTM 4.7.5 `--hide` option produces host AppleEvent errors; omitting it fixes those errors. SSH remains the reliable report-transfer path.

The candidate has passed placement and is routing. Recovered nine completed synthesis/post-map artifacts into [map-evidence](research/baseline-repair/pause-clock-repair/map-evidence/), with SHA256 checksums. Its clock-coverage gate remains clean; worst post-map setup estimate is −11.318 ns, not a routed timing result.

Source review found ungated tape activity/transfer registers, TurboSound sampling/mixer pipeline registers and SAA1099 sampling registers inside broad two-cycle scopes. Reviewed the actual T80pa phase wrapper, including CEN_pol, rather than inferring its behavior from T80se or pause alone. Findings and limits: [EXCEPTION_FINDINGS.md](research/baseline-repair/constraint-audit/EXCEPTION_FINDINGS.md).

Added `tools/run_strict_timing_audit.py`: it prepares a separate SDC entry point without the 44 legacy multicycle commands, preserves the other constraints and original source files, and compares baseline/strict timing on the finished placement. It deliberately retains false paths and analyzes the default corner, so it cannot certify full timing closure. Input-generation checks, Python compilation and diff whitespace checks pass. Queued VM worker PID 748861 only proceeds after the original flow terminates with standard STA completed; its waiting state was verified. Reports go to `build/strict-timing-audit/`. No additional fit or bitstream assembly was started.

### Companion host preparation — 10 October 2026

Implemented `tools/catalog.py` and `schemas/catalog-v1.schema.json`: deterministic index compiler, SHA-256 media verification, root-bounded paths, defensive index/artwork readers, section/record/string/ownership checks and version handling. Recipe/preset/dependency/compatibility fields remain zero. Covers must resolve against a checked artwork container before compilation succeeds. Format identifiers are declarations, not automatic-loading qualification.

Implemented `tools/font_atlas.py`: independently rasterized 9/10/12/14/18 px Geist Pixel Square, integer advances and signed bearings, LSB-first packed rows, per-size checksums/metrics, 196 codepoints and explicit visible fallback. Generated files total 36,159 bytes; OFL retained. All selected accents/arrows are present; only U+FFFD needs the `?` source fallback. Conservative 12 px line height is 17 px; final Pocket legibility remains open.

Implemented `tools/build_library_fixture.py`: 20 original geometric cover tiles, 20 invented titles, 21 non-playable media fixtures, stable game UUIDs and exact release hashes, one shared palette, 4,448-byte index and 167,528-byte artwork file. Generated native/3× library and cover-sheet previews using decoded binary glyphs. Fixed an overlapping fixture status label found during visual inspection. No game programs/ROMs or third-party cover art were included.

Validation: 13 unittest cases pass, with deterministic roundtrip checks, malformed files with recomputed CRCs, unsafe paths, digest/identity/default failures, missing artwork, larger minor strides, tile CRCs, glyph bounds/padding/bit order and a 10,000-title reference decode. A test initially targeted the unchanged game-offset field instead of the release-offset field; corrected that corruption fixture. Host reference decoding does not prove bounded firmware RAM use. Asset documentation: [COMPANION_ASSETS.md](docs/COMPANION_ASSETS.md).

VM remained in fit and strict comparison remained waiting at the start of this work. No new Quartus job, bitstream assembly or Pocket deployment was initiated. M0/M1 timing and physical-device gates remain open.

End-of-work VM check: fitter PID 745678 remained active at 99.9% CPU after 1h28m27s; flow status still lists fit as active after successful map/clock coverage. No routed resource or timing result is available. Catalog CLI compilation also succeeded and reproduces index SHA-256 `6252395fb6504f0d3b5f8ae9c539ce668ed1becc54ad03b57f43e970ce418e22`; `git diff --check` passes.

### Pixel font correction and replacement investigation

User rejected the appearance of the Geist atlas. Measured supplied Square outlines using FontTools 4.66.1: UPM 1,000; all 3,582 ASCII points lie on a 38-unit grid; dominant native size 26.315789 px, 19-pixel capitals. The previous arbitrary 9–18 px sizes lose subpixel design cells and are rejected. 234 of 18,472 mapped points are off the dominant grid, so the result is not a universal guarantee for every extended glyph.

Downloaded official pinned Departure Mono 1.500 (font OFL) and Tamzen 1.11.6 (source font licence retained). Compared twelve Geist sizes, Departure 11/22, and five native Tamzen BDF faces. Found default outline hinting/bounds do not preserve exact doubling for 36 of 194 nonempty Departure glyphs; added an exact rectilinear cell rasterizer and offline 2× heading. Tamzen conversion preserves source bitmaps directly. Sources, hashes, missing glyphs and image proofs are in [font-review](design/typography/font-review/REVIEW.md).

Proposed Tamzen 20 bold headings / 14 bold titles / 12 regular body/footer, with 14 regular larger-text body; Departure 11/22 is the alternative. Tamzen arrows require separate original icons; missing symbol coverage is explicitly reported. No shared Figma styles were changed. Added a native/integer-zoom comparison page and five meaningful font tests; all five pass, together with all 13 existing companion-asset tests. Pocket readability and the final font selection remain open.


### Accepted typography pairing / 10 October 2026

Accepted typography (10 October 2026): **Departure Mono 22 px for the SpectrumDeck wordmark**; **Tamzen 20 px bold headings, 14 px bold game titles, 12 px body/controls and 9 px nonessential micro labels**. Larger-text body uses Tamzen 14 px regular. Tamzen uses distinct native bitmap strikes; Departure Mono is baked from its exact 11 px outline grid at 2×. No runtime font rescaling. Seven selected atlases total 58,640 bytes and include original arrow icons, explicit metrics, source hashes and retained licences. The selected host assets and previews are implemented. Figma font application is pending font availability in its font service; the Moodboard records this choice. Physical Pocket legibility remains a hardware gate.

Browser walkthrough and ten screen bounds passed after embedding selected editable fonts. Selected typography adds three tests; 21 host tests pass in total. Figma preflight made no font/style mutations because all selected families are unavailable. A native development plugin is supplied for local application; an editable decision card is added to Moodboard.


### VM check — 10 October 2026, 13:03 Lisbon

SSH access works. The same candidate remains in fitting, now routing after successful placement. Fitter PID 745678 has run for approximately 2h36m at 99.8% CPU; no completed fit/STA result. The strict timing audit waits for the candidate. Available memory is 6.4 GiB; disk is 96% used with 2.6 GiB free. No build restarted or bitstream deployed. Updated latest-vm-check.json records this check. CPU activity alone does not establish routing progress or timing closure.


### VM check — 10 October 2026, 14:24 Lisbon

Candidate still routing: fitter elapsed 3h57m, CPU time 3h57m at 99.8%, RSS approximately 2.28 GiB. No fit completion or timing result; routing log unchanged since 10:12 UTC. Strict audit still waiting. Available memory 6.3 GiB, disk free 2.6 GiB. Snapshot updated; running processes left intact.


### VM check — 10 October 2026, 14:56 Lisbon

Routing operations have ended (reported 3h29m48s). Fitter remains active at approximately 4h29m total/99.8% CPU; no fit summary or exit result is available. Warning 16684 reports severe congestion and possible setup/hold failures. Info 188005 reports excessive hold-delay routing demand; fitter reduced some delays to help convergence, potentially causing hold failures. Routing-conflict counts decreased from 3579 to 785 to 94 in hourly log samples. This is progress, not timing qualification. Standard STA and strict audit still wait. VM has 6.4 GiB memory available, 2.6 GiB disk free. No restart or deployment.


### VM check — 10 October 2026, 15:05 Lisbon

Fitter remains active at 4h38m39s / 99.8% CPU. No new fit log entries since 13:46 UTC, when routing ended. Candidate status is still fit/running and strict audit still waiting; no final fitter or STA result yet. Disk remains 2.6 GiB free. No process changes.


### VM check — 10 October 2026, 15:21 Lisbon

Fitting completed successfully (exit 0), 4h41m09s, 12 warnings. Resources: 14028/18480 ALMs (76%), 169/308 RAM blocks (55%), 1307744/3153920 memory bits (41%), 14/66 DSP blocks (21%). Standard STA is active. Preliminary Slow 1100mV 85C results explicitly fail timing: worst setup -23.440 ns, hold -7.891 ns, recovery -5.676 ns. These are preliminary corner results, not final all-corner sign-off. Strict audit still waiting. Completed fitter reports and a labeled preliminary STA summary archived under fit-evidence/. No assembly or deployment.


### VM check — 10 October 2026, 15:42 Lisbon

Standard STA completed in 32m08.61s (driver elapsed), exit 0, with timing failures and incomplete setup/hold constraints. Completed summaries across Slow 85C, Slow 0C and Fast 0C give worst setup -23.440 ns (clk_74a, Slow 85C), hold -10.283 ns (clk_74a, Fast 0C), recovery -5.945 ns (ce_7mp, Slow 0C). Successful tool exit does not qualify timing. Detailed fitted audit is running; strict comparison still waiting. Completed STA reports archived under sta-evidence/. No bitstream assembly or deployment.

### VM check — 10 October 2026, 15:57 Lisbon

Candidate flow completed at 14:45 UTC; strict timing comparison completed at 14:54 UTC. No fit/STA/audit processes remain active. Both audit directories recovered locally. At the comparison's default corner, worst setup changes from -23.440 ns with existing exceptions (ce_7mp bridge write strobe to clk_74a dataslot metadata) to -42.216 ns without 44 legacy multicycle lines (u765 RAM write-enable to RPM timer). Worst hold remains -7.891 ns on a ce_7mp-to-clk_74a dataslot offset crossing. CPU scoped setup changes from +1.798 to -7.130 ns; tape +4.081 to -4.847 ns; SAA1099 +13.163 to -4.693 ns. This comparison does not establish that every removed exception is invalid; validate actual enables and path semantics individually. Fitted coverage has zero no_clock/multiple_clock/generated_clock issues, but lists 28 missing input-delay and 214 missing output-delay entries, including potentially unused ports requiring classification. Timing closure remains failed. No assembly or deployment. Parsed comparison saved as strict-timing-comparison.json.


### Completed result review and recovery sequence — 10 October 2026

Reviewed bridge RTL against fitted endpoints and strict comparison. Raw write strobe/payload sampling remains after request synchronization; related supervisor/bridge transfers dominate the existing setup/hold failures. The strict u765 path corresponds to variable division for track rotation timing. No claim that every legacy multicycle is invalid; narrow enable proofs remain required. Added docs/TIMING_RECOVERY_PLAN.md with evidence, explicit mailbox/reset/exception work packages, tests and exit gates. ROADMAP.md now reflects completed failing audits and the ordered recovery plan; M0/M1 remain open. No RTL changed or new fit started by this review.

### Sequential timing recovery implementation — 10 October 2026

Recovered focused recovery/removal and bidirectional bridge reports from the original fitted database. Added coherent acknowledged command/status mailboxes with epoch rejection, synchronous local reset release, bridge-local filename parameters, supervisor-domain metadata staging, and IOCTL edge/error handling. Replaced u765's variable track-time division with a registered exact ROM lookup and removed broad u765 internal destination exceptions. Narrow mailbox payload/control/reset constraints assert endpoint coverage. Remaining legacy exception families are explicitly unqualified in docs/BRIDGE_MAILBOX_REPAIR.md.

Five RTL fixtures pass: mailbox transfers/backpressure/reset/clock ratios; bridge adapter held strobes/epoch/status; actual APF handler; extracted actual IOCTL block at 0/1/1023/1024/1025 bytes, carry, stalls and errors; all 256 lookup divisors at three parameter settings. Existing pause and real-firmware/ROM regressions pass. u765 Verilator elaboration passes with existing warnings. Two early synthesis snapshots failed due to lookup state/busy scope; logs are preserved under attempt-1/ and attempt-2/. Corrected attempt-3 launched at 15:32:05 UTC, PID 758748, in /tmp/spectrumdeck-bridge-repair-20261010.aBAr0R/attempt-3 with 185 verified inputs. It is a diagnostic map/fit/STA flow, with no assembly/deployment.

During the build, implemented a freestanding catalog-v1 reader with a fixed five-row page, streamed UTF-8/CRC checks and immutable-generation backend contract. AddressSanitizer/UBSan tests compare empty/20/10000-title catalogs against the Python oracle and reject 80 malformed inputs. RV32I object compilation passes; native page size 1468 bytes, release 296 bytes; compiler stack measurements recorded. APF transport, budgeted mounting and runtime integration remain open. The existing 21 host asset/typography tests pass using the bundled Python plus FontTools dependencies (system Python alone lacks FontTools). ROADMAP.md reflects implemented work and remaining gates.

Sequential strict audit queued as PID 759136 after normal flow; it compares 38 remaining multicycle lines, retaining mailbox/reset constraints and reporting recovery/removal. Latest snapshot at 15:36:37 UTC: attempt-3 still in timing-driven synthesis, no map completion; VM disk 2.5 GiB free. The candidate snapshot is immutable. The host-only catalog reader received a string I/O classification refinement after export; its final source hashes are recorded separately under research/companion/catalog-reader/. An extended-stride/minor-version fixture also passes.

### Build check — 10 October 2026, 17:18 Lisbon

Attempt-3 synthesis completed in 14m33s with zero errors (261 warnings). Post-map clock/endpoint audit and clock-coverage gate passed. Fitting began 15:48 UTC; at the check it had run 30m16s at 100% CPU and completed placement preparation. No fitted timing result yet. Strict comparison remains waiting. VM has 7.1 GiB available memory and 2.4 GiB free disk. Preliminary post-map status-mailbox hold slack is -11.916 ns, dominated by 12.147 ns estimated clock skew under the explicit min-delay constraint; this needs fitted skew/protocol-constraint review, not a claim of timing closure. No source or process changes. Estimated remaining diagnostic flow approximately 3–6 hours, using the previous 4h41m fitter and 32m STA plus audits; placement/routing variability makes this tentative.

### Build check — 10 October 2026, 18:08 Lisbon

Attempt-3 placement completed successfully (14m13s). Routing began at approximately 16:33 UTC and remains active; fitter total elapsed 1h20m09s, CPU time 1h20m03s at 99.8%, RSS approximately 2.14 GiB. No completed fitter summary or STA result. Last fit log update is routing start, approximately 35 minutes before this check; CPU activity does not prove routing convergence. Normal STA and strict comparison remain queued. Available memory 6.4 GiB; disk free 2.4 GiB. Snapshot archived, no process/source changes. Prior broad completion window of 20:30–23:30 Lisbon remains tentative.

### Independent foundations during routing — 10 October 2026

Continued the agreed sequence without changing the isolated Quartus candidate. Catalog mount now advances under a caller read-count budget, keeps validity false until final header verification, supports cancellation and caches one five-row page with header rechecking on hits. Sanitizer/oracle tests cover empty/extended-stride/20/10000-title libraries, zero/three-read budgets, mount publication changes, cache invalidation and 80 malformed cases; RV32I compilation passes. Backend callbacks/deadlines and APF integration remain open.

Added input-profile authoring schema and generic QAOP+Space fixture, exact-release resolution/editable copying, source-set ownership, neutral handoff, chord arbitration, layers, hold/pulse/toggle/bounded sequence reference behavior. Added indexed/coverage renderer oracle with bounded queue, clipping, glyph/blit/palette operations and frame-boundary front/back ownership; native Tamzen/Departure Mono golden preview visually inspected. Added offline folder/unpacked-pack ingestion with unknown preservation, metadata grouping, hash deduplication and verified A/B generation publication/fallback. Published 20 original titles / 21 non-playable releases as a self-contained host fixture.

All 40 host unit tests pass, including new input/renderer/publication tests. Publication tests include source changes, locks, pre/post-commit interruption and corrupt index/media recovery; these are local filesystem tests, not physical SD power-loss qualification. Results/source identity saved in research/parallel-foundations/test-results.json. docs/PARALLEL_FOUNDATIONS.md records contracts and unfinished runtime/UI/Pocket Sync work; ROADMAP.md updated. Latest brief VM check: fitter still routing at 1h47m43s / 99.8% CPU; no final fit/STA result. No assembly/deployment.

### Shell/preset continuation and completed fit — 10 October 2026

Added host ProfileStore A/B fixed-allocation save envelopes with header/payload CRCs, inactive-slot write/flush/readback, generation conflict detection and previous-generation fallback. EditSession supports apply/undo/cancel/reopen and preserves RAM edits as Session only on failure. Added identity-based LibrarySession navigation/filter/search/release selection, qualified-launch/native requests, operation sequences, matching acknowledgements, cancellation/timeout and destructive stop confirmation. CompanionSession integrates game/tray/editor ownership, neutral transitions, saved release profiles and explicit save/discard. Runtime APF transport, compact records and real graphical/editor integration remain open; host JSON/full-catalog allocations are not a firmware memory plan.

58 host tests pass, including combined controller/store lifecycle tests. Updated ROADMAP.md, docs/SHELL_SESSION.md and recorded final source hashes/results. No FPGA inputs changed.

Candidate fit completed successfully: 2h23m10s, zero errors/11 warnings, 14088/18480 ALMs, 15334 registers, 170/308 RAM blocks, 1312864 memory bits, 14 DSPs, 2 PLLs. Summary recovered under fit-evidence/. Compared with prior candidate: +60 ALMs, +716 registers, +1 RAM block; fit elapsed is shorter but this does not establish sole causality. Standard all-corner STA is active. At 18:24:12 UTC (19:24 Lisbon), STA elapsed 12m42s; only Slow 85C was available: setup -3.766 ns, hold +0.143, recovery +2.856, removal +0.849, minimum pulse width +0.744. Preliminary summary archived separately; no timing qualification or deployment. Fitted/strict audits remain queued.

### Completed timing evidence and input-crossing repair — 10 October 2026, 19:58 Lisbon

Recovered completed attempt-3 fit, all four STA corners and the fitted default-corner endpoint audit. Worst setup −4.066 ns (Slow 0C), hold −0.045 ns (Fast 0C); recovery/removal are positive in all reported corners. Slow 85C worst setup paths are raw APF reset→vhd_en (−3.766 ns), controller key→first synchronizer (−3.713 ns) and IOCTL address/control→SDRAM (−3.141 ns and others). Explicit command/status mailbox paths are positive at this corner; other corners await focused reports. No-clock/multiple-clock/generated-clock checks have zero issues; active I/O omissions remain. Evidence is under research/baseline-repair/bridge-mailbox-repair/.

Added local clk_sys guest reset release and replaced independent controller-bit sampling with an acknowledged 16-bit changed-level snapshot. APF receiver RTL requires at least 1632 clk_74a cycles per received word; the supported-domain mailbox completes below 120 source edges in the conservative simulation. Each running-clock snapshot is coherent; stopped receiving clocks coalesce to the latest level and cannot preserve intervening taps. Narrow mailbox bounds and first-stage control exceptions extend to the controller, with exactly 12 reset-release registers required. Guest clock enables and frequency are unchanged. Seven actual RTL/consumer fixtures pass, including 300 controller words/chords/releases, 20 stopped-clock MMC resets, existing APF/IOCTL/lookup cases; the 50000-comparison pause regression also passes.

Queued sequential worst-corner endpoint audit as PID 765413 on the unchanged attempt-3 database, after strict comparison. Exported 186 verified inputs to /tmp/spectrumdeck-input-repair-20261010.rWA8gR; PID 765680 waits for the corner audit before synthesis and post-map clock/mailbox endpoint checks only. No fit/assembly/deployment queued. Evidence, input hashes and job identity archived under research/baseline-repair/input-crossing-repair/. Next repair is the matched IOCTL payload/control/strobe fast-domain handoff with all memory/snapshot/tape/disk consumers covered; remaining legacy exceptions and small fast-corner holds require actual endpoint review.

### Download handoff repair and completed audits — 10 October 2026, 20:54 Lisbon

Recovered completed strict/corner timing reports and reset/controller synthesis/post-map evidence. Both command/status payload mailboxes pass setup/hold in the newly inspected Slow 0C and Fast 0C corners; Fast 0C command hold is +0.092 ns. Small remaining holds are video RGB→APF DDIO (−0.045 ns) and Pico work-RAM bypass→CPU read latch (−0.029 ns). With 38 legacy multicycle lines removed, default-corner setup is −6.426 ns in T80 MCycle→F, tape scoped setup is −3.382 ns, SAA1099 −2.295 ns. These require scoped functional proofs, not automatic rejection or reinstatement of broad constraints. Reset/controller map and post-map clock/mailbox endpoint gate completed at 19:29:09 UTC; source was not fitted.

Added ioctl_guest_port, registering the full download/address/data/id/index/write tuple in clk_sys with a matched level and single-cycle write pulse. Guest bus ownership, ROM/tape SDRAM mux, snapshot/tape routing and disk buffer inputs consume this tuple; source IOCTL FSM, supervisor MMIO and bridge RAM addressing remain in their existing domain. Capture is normally timed because clocks are related; no new download false path or multicycle added. New audit scopes report capture and downstream setup/hold endpoints.

Eight RTL fixtures and pause regression pass. Connected test uses the extracted actual IOCTL source, actual guest-memory mux and SDRAM FSM, comparing old/new physical write commands across 0/1/1023/1024/1025-byte boundaries, ROM/tape addresses, held-write waits, errors and reset. Real Z80/SNA decoders give equal register values and write traces on synthetic partial snapshots with simulated memory waits. Icarus requires declaration/output net-driver compatibility wrappers; the decoder and controller FSMs remain unchanged. Complete snapshots/media compatibility, other active guest masters and hardware timing remain unqualified.

Exported 187 hash-verified inputs to /tmp/spectrumdeck-download-repair-20261010.RkUaFz. Synthesis/post-map endpoint and clock gate started at 19:54:09 UTC, PID 767626, without fit/assembly/deployment. Input, simulation, verification and job records archived under research/baseline-repair/download-port-repair/. Next: inspect new capture paths, repair video/Pico RAM holds, and narrow/prove CPU/tape/audio exceptions before a revised all-corner fit.

### Video and supervisor RAM hold repair — 10 October 2026, 21:01 Lisbon

Download revision remains in synthesis, started 19:54:09 UTC. Investigated fitted Fast 0C holds using the installed Quartus Cyclone V DDIO model and real supervisor RAM wiring. Video RGB→DDIO holds fail up to −0.045 ns on coincident ce_7mp/pix_clk rising captures; Pico work-RAM bypass→read latch fails −0.029 ns across clk_sys→ce_7mp.

Added a preserved 27-bit falling-pixel-edge handoff for RGB/DE/HS/VS, leaving the formatter, pixel clocks and APF DDIO wiring unchanged. A test extracts the real formatter and compares the complete old/new DDIO-captured word across 10000 pixel captures / 19998 checked DDR halves, including changing blanking slot data. The installed vendor atom and fitted rising-edge path establish the capture-phase assumption; no physical I/O timing claim.

Moved the four work-RAM byte-bank clocks to clk_pico, retaining the original spram module and CPU ready logic. Actual PicoRV32 + real spram fast-versus-local clock tests compare every accepted address/strobe/read-or-write-data tuple, CPU addresses/valid/trap/pass and transaction counts. Probe exercises byte/halfword/word stores and loads; real firmware startup accepts 12748 identical transactions in both domains. Varied waits take 54400 CPU cycles; the production ready equation takes 51185 cycles. Firmware initializer remains unchanged. RAM is initialized to zero in the harness, as in earlier tests; hardware RAM initialization is not added.

Nine RTL fixtures, seven ROM/CPU/RAM cases plus archived-startup guard, and the pause regression pass. New audit scopes require all 27 video staging registers and supervisor endpoints, reporting setup/hold into and out of the handoff. No timing exceptions added. Exported 188 verified inputs to /tmp/spectrumdeck-hold-repair-20261010.5hKEvP; PID 768341 queued at 20:01:33 UTC waits for download map/post-map completion before synthesis/post-map only. Evidence under research/baseline-repair/hold-repair/. Full fit, legacy CPU/tape/audio/disk constraint qualification, active I/O timing and Pocket tests remain open.

### SAA bus repair and download synthesis review — 10 October 2026

Download map/post-map clock gate completed at 20:11:17 UTC. Archived the reports: 14556 registers, 1312864 block-memory bits, 14 DSPs, two PLLs, ALMs unavailable. Download capture setup estimate is +1.407 ns, while downstream snapshot header and SDRAM saved-address estimates still fail (worst −2.743 ns). This passes clock coverage, not timing closure. Hold revision has started synthesis; prior fitted evidence remains unchanged.

The actual SAA1099 register-write block is outside the audio CE guard. Added a complete chip-select/address-selection/write/data/reset capture on clk_aud, preserving receiver write history and discard behavior with one audio-edge latency. Removed the legacy SAA setup-2/hold-1 destination pair; 36 multicycle lines remain for scoped review. No replacement exception. TimeQuest now requires and reports SAA capture/receiver setup and hold endpoints.

Tests extract the actual register-control block and compare 173 state bits and write pulses with the intended one-edge delay. Three clock phases each pass 321 selected writes and 2192 audio-edge traces, including all selectors, deselection, varying write length and a held write across reset with independent all-zero state check. All ten RTL fixture types pass in twelve executions. Full audio generator equivalence, physical timing and Pocket audio remain unqualified.

Queued 189 hash-verified inputs at 20:12:39 UTC under /tmp/spectrumdeck-saa-repair-20261010.xLiVNG, driver 769068, waiting for the hold revision. Scope is synthesis and post-map endpoint/clock checks only. Evidence and contracts: research/baseline-repair/saa-bus-repair/ and docs/SAA_BUS_REPAIR.md. Next: inspect both queued results, address downstream download decode estimates, then complete scoped CPU/tape/other audio/disk constraint review before an all-corner fit. No assembly/deployment.

### Snapshot header decode continuation — 10 October 2026

The −2.743 ns post-map header-length path has eight logic levels. Separated the two header-length updates into constant-address predicates with constant bounds, retaining initial-download priority, byte-12 PC-zero selection, byte-30 eight-bit overflow and valid low-seven-bit aliases at 140/158. Other register/decompression behavior is unchanged; no latency or timing exception added.

Preserved the actual upstream loader as a renamed test reference. Differential simulation compares all public outputs and header/v1 state on 504163 cycles over 123745 bytes: all 256 lengths, overflow and aliases, out-of-bounds positions, full 48K Z80/SNA files, v1 RLE/literals/termination and RAM-ready stalls. Each complete file independently checks 49152 memory writes and known CPU registers. All eleven fixture types / thirteen executions pass. Added explicit header-register setup/hold audit scope.

Queued 189 verified inputs at 20:21:39 UTC under /tmp/spectrumdeck-header-repair-20261010.bQJKym, driver 769586, waiting for the SAA synthesis gate. No full fit or deployment. The remaining −2.117 ns SDRAM path traverses ROM decode (fanout87), another selector and saved-address enable; capture of a matched route predicate is the next specific experiment, with source-capture timing and request/read-hit regressions required. Arithmetic alone does not address that reported control path. Contracts and archived source/tests/job: docs/SNAPSHOT_HEADER_REPAIR.md and research/baseline-repair/snapshot-header-repair/.

### Matched ROM route and recovered hold synthesis — 10 October 2026

Video/RAM synthesis and post-map clock gate completed at 20:28:42 UTC. Archived 14583-register summary and endpoint reports. Video capture setup/hold estimates +67.964/+73.423 ns, output +70.138/+71.796 ns. Broad supervisor setup +0.482 ns; hold −4.250 ns from u765 LBA into PicoRV32, with +5.940 ns estimated clock skew. These are status/MMIO paths, separate from the repaired work-RAM crossing, and remain for contract/fitted review. Clock gate passes; timing closure does not. SAA synthesis is now running; snapshot-header revision waits behind it.

Registered the ROM identity/download predicate with the existing guest tuple; core memory selection uses it without an additional cycle. Ordinary timing, no new exception. Source capture now includes identity decode and must pass its own timing; physical improvement is not assumed. All twelve RTL fixture types / fourteen executions pass. Actual IOCTL+SDRAM regression uses the new route. Additional actual-mux differential fixture passes 134161 comparisons, all65536 identities active/inactive, 1029 ROM cycles, route transitions/carries/held writes/reset. Other guest masters are idle in the wrapper.

Queued 189 verified inputs at 20:30:24 UTC under /tmp/spectrumdeck-rom-route-repair-20261010.m1pu8L, driver770179, waiting for the snapshot-header map/post-map gate. Reports and source/test identities: research/baseline-repair/rom-route-repair/ and docs/ROM_ROUTE_REPAIR.md. No fit, assembly or deployment. Next: inspect SAA/header/route synthesis, then review MMIO transfer and remaining CPU/tape/audio/disk constraints before the all-corner fit.

### Scoped MMIO fitted comparison — 10 October 2026

Reviewed the actual PicoRV32 read mux/ready equation and disk request/firmware polling paths. The −4.250 ns post-map hold includes +5.940 ns estimated skew; earlier fitted worst holds involve video/work RAM. Source code does not justify a universal stable-payload exception. ce_7mp is a 1/16 pulse: its negative edge is only one fast interval after rising, not a supervisor half-period. No speculative pipeline or new timing exception added.

Added run_mmio_timing_audit.py: immutable fitted predecessor inputs, separate output, six hashes, baseline/strict SDC, four corners, explicit u765/SD/WD1793/speed-to-Pico scopes. WD LBA is combinational, so its prepared scope was corrected to scan/buffer/block/select backing registers before execution and correction hashes recorded. Python compilation/isolated constraint preparation pass; TimeQuest execution is still pending. Added separate MMIO scopes to normal audit_timing.tcl for future candidates; existing frozen queued sources are unchanged.

Queued at 20:34:48 UTC under /tmp/spectrumdeck-mmio-audit-20261010.iwmeCD, driver 770496, serialized after ROM-route synthesis. Reads the existing attempt-3 fitted database; no build/assembly/deployment. Results are diagnostic for the predecessor, with retained false paths/I/O gaps, and do not qualify current hardware. Details and provenance: docs/MMIO_TIMING_REVIEW.md and research/baseline-repair/mmio-review/. Next: inspect the SAA/header/route synthesis and MMIO comparison, decide any required response capture from fitted evidence, and continue remaining constraint proofs.

### Compact controls and keyboardless launch — 10 October 2026

Implemented canonical CRC-protected SDCP presets: exact/generic identity, UTF-8 labels, layers/chords, all action behaviors, escape reservation, indexed fixed-size actions/bindings/steps and bounded text. Existing host input ownership/scheduling is preserved; recipe-only matrix gate neutralizes game sources. Added logical Spectrum key names and selected-row active-low reference, including simultaneous shifts; ghosting and physical injection remain adapter work.

Implemented validated SDLR recipe schema/containers and bounded acknowledged LaunchSession. Admission requires exact release/ROM/model/format qualification from the caller; records cannot self-qualify. Commands and conditions use unique caller-supplied epochs, commands also use monotonic sequence; stale/duplicate results are rejected. Held/run preconditions, condition/command/total timeouts, neutral success, immediate key release and acknowledged HOLD_GUEST cancellation/failure are explicit. Provided unqualified placeholder-hash 48K LOAD-token/quote/Enter tape and snapshot templates; no universal ASCII macro or actual ROM/game qualification. CLI compiles/inspects with decoder readback.

Added no-heap, endian-safe C readers with canonical strings and semantic/count/reserved/CRC checks plus indexed views. Freestanding RV32I compile passes. Sanitizer differential validation passes 1140 cases (12 accepted,1128 rejected); maximum 512-step profile included. Python host suite passes 72 tests, including 14 new controls/launch tests. Earlier first discovery failed only because fontTools was absent from default Python; complete run used the existing /tmp/spectrumdeck-font-research-deps and bundled Python. Outputs: 296-byte QAOP profile, 464-byte synthetic tape recipe,176-byte synthetic snapshot recipe. Hashes/logs/contracts archived under research/companion/controls-launch/ and docs/CONTROLS_LAUNCH.md.

Firmware/APF input and launch runtime, actual SD persistence, allocation/paging, recipe/profile catalog pointers and real-title/Pocket qualification remain open. Existing catalog auto-launch fields and host JSON override storage are unchanged. No FPGA candidate exported or modified for this host work. Latest VM check: SAA synthesis/post-map complete, header synthesis running, ROM-route and predecessor MMIO audit waiting sequentially.

### Reviewed compressed pack import — 10 October 2026

Implemented `tools/pack_import.py`: folder/ZIP/streamed TAR (plain, gzip, bzip2, xz), disposable bounded extraction, hash-bound JSON preview, explicit candidate-path/skip decisions, conservative unresolved-format defaults, SHA-based duplicate reporting and additive import into the existing verified A/B publisher. Existing release identity/format/defaults survive; title/details conflicts retain prior metadata and are reported. Unknowns remain reachable with assumed models and identification hashes. Publication records archive provenance and choices. The legacy one-folder rebuild command remains available.

Archive validation rejects traversal/absolute/drive/control paths, links/devices, encrypted ZIP, case/path collisions, CRC failure and declared/actual size mismatch. Limits cover input size, member count, file size and expanded total. Existing library/source/sidecar changes invalidate review; library is rechecked before staging and inside the exclusive publication lock. Selected input and retained media copies are hash checked. No profile override writes, network, nested archive recursion, automatic untrusted sidecar/artwork application or media qualification.

Full host suite: 85 tests pass, including 13 reviewed-import tests plus 6 existing publication tests. CLI ZIP fixture demonstration publishes 20 original non-playable titles/21 releases with zero unidentified entries. Logs, preview, publication report and input hashes archived in `research/companion/pack-import/`; usage/limits in `docs/PACK_IMPORT.md`. Pocket Sync/Extism UI, optional artwork enrichment, SD/APF runtime selection and real-title/Pocket qualification remain open. No FPGA inputs modified or new VM candidate exported for this task.

### Desktop pack-import UI prototype — 10 October 2026

Added `design/pack-import/`: interactive source/review/publication/result flow using Tamzen body/headings, Departure Mono wordmark, manual-derived paper/ink and chapter rules. Sample pack includes format conflict, duplicate aliases, an unidentified release and an excluded file. Explicit keep/format/skip decisions update the summary and guard publication. Unsafe archive and stale destination recovery preserve library expectations. Publication is clearly simulated; no archive extraction, SD writes or Python bridge.

Real version-1 importer preview JSON can be loaded and its candidate choices edited/exported; export retains the fingerprint and all other preview fields. The real CLI remains responsible for checking source/destination freshness and publishing. UI accepts up to 16 MiB preview JSON. Added the desktop entry link to both the existing Pocket proposal and its generator. Functional model, flow/state inventory, accessibility targets and limitations are in `design/PACK_IMPORT_UI_SPEC.md`.

Eleven Playwright checks pass: format guard/choice, stale recovery, skipping, simulated publication/report, unsafe archive recovery, real preview input, immutable-field preservation on export, 390px reflow, malformed JSON recovery and keyboard focus. Native fonts and desktop/mobile screenshots rendered and desktop layout visually reviewed. Initial browser launch required the installed Chromium 1248 path and execution outside the process sandbox; an asynchronous upload timing assertion was corrected before the passing run. Results/screenshots: `design/pack-import/checks.json`, `review-preview.png`, `mobile-preview.png`. Browser opening queued in Codex. No Figma sync, screen-reader conformance or Pocket hardware validation claimed.

### Pocket Sync WASI integration — 10 October 2026

Inspected installed Pocket Sync 6.4.0 (read-only; currently awaiting card connection) and pinned upstream host/plugin source revisions. Actual host mounts are `pocket` and plugin-specific `host`; normal UI installation requires a GitHub release. Implemented Rust WASI/Extism plugin with native-testable verification/publication library and zero allowed network hosts. Menus inspect current library or verify/confirm/publish a local prepared bundle. Fixed source-message discrepancy: actual Serde Kill is JSON string `"Kill"`, not the reference README's map example.

Added `pocketsync_bundle.py`: takes the same hash-bound preview and options, stages an exact prior generation in a private mirror, imports additively, exports complete verified generation plus expected-prior record without publishing to the source/card. Rust rechecks exact prior under lock, preserves previous media inventory, verifies binary index structures/CRCs/media bindings and SHA inventories, copies/fsyncs/reverifies and commits the older A/B slot. Idempotent retry and failure inspection are explicit. Bounds and cancellation/durability limitations documented. The path `Assets/spectrumdeck/common/library` is experimental desktop staging, not a qualified APF runtime layout.

Release WASM builds (~432 KiB); artifacts are `build/pocketsync-plugin/plugin.wasm` / `plugin.json`. 88 Python tests and 2 Rust tests pass; 12 real WASI scenarios pass on disposable mounts in Extism 1.41.0, including additive publication, presets, stale rejection and corruption. Final binary hash and logs archived in `research/companion/pocketsync/`. Fixture bundle prepares 20 original non-playable titles/21 releases. Rust path/section arithmetic hardened before final rebuild/run. Native Extism exports were isolated to the WASM target for native verification tests. Runtime execution requires JIT outside the process sandbox. No real card, installed-app configuration or FPGA sources modified; no release uploaded. Installed-app runtime loading, SD/FAT power-loss durability and core runtime selection remain untested.

User asked whether the importer can use a language accepted by Pocket Sync: yes, Rust is the preferred full WASI port. Current Rust plugin publishes Python-prepared bundles. Full scanner/archive/compiler port and native prompt-driven review remain next, with Python retained as a byte-level migration oracle; HTML remains a separate richer curator. Details: `docs/POCKET_SYNC_INTEGRATION.md`.

### Pocket Sync 7.0.1 update verification — 10 October 2026

Read installed app plist after user update: 7.0.1, same bundle identifier. Fetched upstream v7.0.1 tag c8a3875f853750eb3f51d77a9a9501f98f5a4ef2 and compared src-tauri/src/commands/plugins.rs against the prior pinned source: no differences. Rust/WASI host ABI needs no changes. Documentation/provenance updated; no installed-app configuration or card writes. Installed-host plugin loading remains untested.

### Standalone plugin repository prepared — 10 October 2026

User requested a separate plugin repository. Prepared standalone Rust source, lockfile, MIT licence, Python tools, 22 Python tests, 2 Rust tests, 12 WASI integration scenarios, recovery docs, CI and release notes in `build/pocket-sync-repository`. Validated standalone source/test layout and final WASM. Release assets plus inspectable source archive are in `build/pocketsync-plugin`; file list/hashes are `research/companion/pocketsync/repository-publication-plan.json`.

Verified GitHub CLI authentication as alfatreze. Planned public repository `alfatreze/spectrumdeck-pocket-sync` and v0.1.0 release. Automatic approval review rejected the combined public creation/push command because the user authorized a separate repository but had not explicitly authorized public disclosure of the payload. No repository was created or source pushed. Local preparation completed; public creation/source publication/release upload await explicit approval. Do not bypass the rejection.

### Separate MIT plugin repository published — 10 October 2026

User explicitly approved public publication and MIT licensing. Created https://github.com/alfatreze/spectrumdeck-pocket-sync, pushed standalone source at fb5f496, and published v0.1.0 with plugin.wasm and plugin.json. Verified public visibility, GitHub MIT classification, latest-release discovery (non-draft/non-prerelease) and both asset names/digests. Experimental limitations are stated in README/release notes. Pocket Sync install URL is the repository URL. Installed-host loading and real-card operation remain untested.

### Native Pocket Sync library creation released — 10 October 2026

Implemented Rust card-folder scanner, UUIDv5 release/game identity, NFKD/casefold title aliases and binary catalog compiler in the standalone plugin. Native menu scans card-relative loose media, chooses an assumed model, reports counts/exclusions and confirms first/additive publication. SHA aliases deduplicate; conflicting extensions skip for reviewed desktop resolution. No Python required for this flow. Original files/presets/defaults preserved, generated folders excluded; stale scans rechecked and publication remains locked/verified. Bounds and unsupported archives/metadata documented.

22 Python tests, 7 Rust tests and 18 actual WASI scenarios pass, including first publication on an empty card, stale review, additive native import, UUID/model parity, cancellation and no-change scans. Rust/Python catalog bytes match 3 generations including uint32 maximum, 10 Unicode titles and 19 releases each. Released v0.2.0 under existing public/MIT authorization: commit 61fcb16, latest-release API verified both assets and matching WASM digest e3f23092a6aabeb7dea38c3c10bb72ba6836681c8836b050d0818928d265b99a. Parent integrations snapshot updated; no FPGA inputs or user card modified. Native archives/metadata/release decisions, actual card interruption and APF consumption remain open.

### Plugin cover published — 10 October 2026

Created original manual-inspired library-stack cover with Departure Mono SD pixel monogram, red/paper/ink palette and four-colour signature. Native 120px grid, 480px PNG master, editable SVG, retained font OFL. Published assets and logo_url pinned to v0.2.1 in the MIT plugin repository (commit 9c378b8). Rebuilt 0.2.1 WASI binary and all 18 integration scenarios passed; no runtime behavior change. Latest-release assets verified. Cover source snapshot is design/plugin-cover/. Pocket Sync Refresh downloads the updated metadata. Initial system Python image URL verification hit its missing CA trust; verification used the system curl TLS tool instead.

### 11 October 2026 — CPU-owned OSD transaction repair

Implemented supervisor_osd_port and production ready/mux/RAM wiring. Actual PicoRV32 aligns all memory addresses; reads assemble four byte lanes, stores serialize selected lanes. Registered output waits and held/cancel/reset publication are tested through extracted production wiring. The real CPU probe passes8196 reads/8194 stores across4096 bytes; protocol cases cover held requests, boundaries, reset, changed addresses and pixel bit order. Stale-address/premature-ready negatives fail as required; wrong-clock is a structural ownership guard. Native main.c OSD operations are writes, contrary to the earlier review; native startup itself has zero OSD accesses before its marker. No native glyph read-modify-write claim remains. MMIO/native/bridge/control/SAA/snapshot/SDRAM regressions and1140 control parser differential cases pass. Source-license inventory regenerated; new adapter is MIT, inherited generated RAM unchanged.

Prepared immutable204-input PLL/32KiB+OSD candidate, preserving all prior203 sources in the predecessor. Map-only worker820687 started17:58:21UTC in /tmp/spectrumdeck-supervisor-osd-map-20261011.03zlfgns after1197MiB free-space and SHA verification. Estimate15–25minutes; fit not queued. Next inspect CPU port/mixed-width RAM and clock/timing reports, then remaining strict guest/sound/control paths. Behavioral RAM model, no primitive collision or physical qualification; no new timing exception, assembly or deployment.

### 11 October 2026 — OSD map verified, control review retained

Map completed18:16:05UTC in17m44s;95 selective report hashes/all204 inputs verified with QSF-only version metadata change.15177 registers (+128), unchanged1575008 memory bits,14DSP/2PLL; mixed-width OSD geometry/initializer and32KiB supervisor memory inference retained.112/56/7MHz mapped waveforms unchanged. Unplaced supervisor input setup+125.138ns versus previous−4.456ns; hold+.049ns. Zero generic clock gaps,28/214 I/O delay gaps remain. No physical closure inferred. `tools/review_supervisor_osd_map.py` validates hashes, resource/memory rows and exact main PLL output clocks (excluding its internal VCO).

Supplemental read-only worker821461 started18:20:47UTC: strict/proposed diagnostic input preparation, baseline/strict four-corner endpoints now including OSD adapter, then actual backward clock trace. External tools recorded, frozen source preserved, no fit/assembly. Source review of T80 IR/IncDecZ polar-enable/reset boundaries and JT12 falling-to-rising enable paths recorded; no guessed exception or phase change. Next verify actual new clock ownership and detailed endpoints, then select justified timing recovery/diagnostic fit.

### 11 October 2026 — OSD ownership qualified; diagnostic fit launched

Completed supplemental audit18:30:04UTC;296 retrieved report/status hashes and204 unchanged inputs verified. All17787 logical register clocks reconciled;3522supervisor keepers,106adapter/48OSDportA at7MHz,16OSDportB atpix_clk,852APFnonmailbox atclk74a. Guest/video preserved. Two internal PLL trace nodes remain explicitly classified. Every baseline/strict corner OSD setup positive (min132.463ns); OSD Slow0 hold−.052ns and strict CPU/sound/SAA/disk/TAP estimates remain physical gates. Detailed review retained, no exception adopted.

Measured3–6hour fit+audit estimate documented and communicated before launching worker822556/Quartus822579 at18:54:37UTC in existing204-input root;1067MiB free and no other Quartus jobs at launch. Fit driver adds OSD/CPU/sound/SAA scopes to all four baseline/strict corners, validates all script anchors/dependencies before fit and retains1GiB launchguard. Host prepare-only and corrupt-input negative preflight pass. Assembly/deployment excluded.

Useful firmware verification during fit: production native CPU fixture now runs through first menu rendering,6608OSD stores and exact border glyph bytes checked. Startup-only0accesses and synthetic8196read/8194store cases retained. This fixture uses16KiBproduction image, not a claim of full32KiBcandidate firmware/APF qualification. Frozen candidate not altered.

### 12 October 2026 — Legacy wrapper default comparison during map

Instruction-bus worker848873 remains healthy in its map stage. Added --legacy-default to the golden comparison helper, omitting both optional generic and input in the experimental wrapper caller. Original-versus-default comparisons pass39770port/indexed-opcode edges with600port-read samples, and28860interrupt edges with256IM2sequences. CPU hashes and compiled experimental wrapper match the preceding split-bus evidence. Retrieved archiveSHA256 and all generated source hashes verified in research/companion/instruction-bus/default-compatibility-review.json. This is ideal VHDL compatibility evidence; actual GS wiring, Quartus mixed-language elaboration and physical timing remain gates. No frozen source, constraint, job or production HDL changed; no fit/assembly/deployment.

### 12 October 2026 — Instruction/peripheral mapped audit queued

Map848873 remains healthy. Prepared read-only three-mode four-corner instruction audit with guarded main DI/IR/WZ/MCycle/flags, PSG, GS and disk scopes; compares ordinary peripheral-latch and raw instruction consumers separately. Host204-input prepare-only and unreviewed-QSF negative pass. Queued externalworker849983 at01:39:34UTC to wait for successful map/genericclockgate, then run the audit. Actual installed TimeQuest collection validation pending; empty paths are not sufficient cone proof. Source/QSF reference guards permit only reviewed LAST_QUARTUS_VERSION metadata. Same30minute heartbeat updated with job/status/next gates. No CPU proposal, source input mutation, fit, assembly or deployment.

### 12 October 2026 — Instruction-bus map and diagnostics reviewed

Map completed01:42:43UTC in19m38s; three-mode four-corner audit completed01:54:04UTC. Report retrieval had been prevented by automatic approval review's usage-limit failure; execution resumed after service access recovered, no approval bypass.458archive entries/457report hashes and204sources verified locally, only QSF version metadata changed. Main InstructionBus1/GSdefault0 bindings confirmed.15157mapped registers; memory/DSP/PLL and all six supervisor memory rows unchanged. All48PSG→IR/WZ reports empty, ordinary PSG→DI_Reg minimumsetup+2.527/hold+.882ns. StrictCPU and ordinary memory/address-data diagnostics remain open; asynchronous mailbox unplacedhold negative retained, no exceptions guessed. No physicalclosure claim. Sequential supplemental worker899973 started06:01:23UTC for supervisor/OSD/SAA/sound fourcorner diagnostics then every-register clock-source trace; frozeninputs preserved, nofit/assembly.

### 12 October 2026 — Clock ownership recovered and reviewed

Supplemental endpoints completed06:07:52UTC; subsequent clock stage failed because its driver was absent from the immutable export. Failure preserved; external driver recovery901001 completed06:30:37UTC without adding inputs to the candidate.247supplemental hashes/204sourcevector and fourclockreport hashes verified.17767logical register clocks reconcile:3522supervisor7MHz,367mainCPU112MHz,361GSCPU56MHz,852APFnonmailboxclk74a; OSDCPU/pixelports and guest/video cadence retained. Two internalPLL trace nodes unresolved asbefore; no multipleclocks. Supervisor/OSD input estimates positive, audio estimates retained asunplaceddiagnostics. Analyzer-only worker901374 started06:33:57UTC for three scoped CPU DATA proposal pairs acrossfourcorners; prepare-onlyguard passed. No CPUproductionconstraint or fit/assembly.

### 12 October 2026 — CPU residual groups retained; diagnostic physical fit started

Analyzer901374 completed06:37:27UTC,133reports/204inputs hashverified. MCycle→F diagnostic two-cycle pair improves slowsetup to+.119/+1.090ns, IR→F/IncDecZ remainnegative unplaced; globalIR→WZ/RegsH remain. NoCPUconstraint adopted. Actualsource capture-group observer passes1804registerfile writes over40001edges, IR/MCycle age>=19ns; zeroreset-activewrites inthisstimulus is a prooflimit, not exhaustive resetqualification. Source/generatedhashes verified and originalfailureevidence retained.

Reported2–6hour measured fit+audit estimate beforelaunch and saved fit-preparation.json. Diagnosticworker903446 started07:33:04UTC in existingimmutableinstructionbusroot,25488MiBfree/noothermap-fit-STA/all204sourcesverified. Usesexistingcandidateconstraints, noCPUproposals; resource/STA/baseline/strict allfourcorners andOSD/CPU/audio scopes. Noassembly/deployment. Nextinspectactualphysicalpaths/memory/coverage; failedscopeguardsrequireactualfittednode report-only recovery, not guessedexceptions. Same30minuteheartbeat updated; independentcompanion/APFwork remainsavailable.

### 12 October 2026 — Deferred strings prepared while diagnostic fit runs

Implemented bounded asynchronous string continuation with stable pending requests, streamed canonical UTF-8, preceding-NUL/length/capacity/range validation, snapshot header checks, remount detection and output publication only onOK. Error/cancel clears partial output; transport drain remains backend-owned. ASan/UBSan passes191lengths through4096bytes, UTF-8 chunk boundary/malformed cases, per-readI/O/change and cancellation, budgets/remount/scan-only guards. Existingasyncmount and10000title/80malformedcases pass. FirstRV32compile usedAppleclang withoutRISC-V support; corrected to existingHomebrewLLVM and passes, stringstep128byteframe. Hostprimitive only, no asyncpage/release/backend integration ordevicequalification; frozenfit unchanged.

### 12 October 2026 — Physical fit completed, detailed audits continue

Fit completed09:11:20UTC in1h38m06s,13827ALMs/16038regs/202M10K/1575008bits/14DSP/2PLL. StandardSTAcompleted; siximmutable fit/STA/statushashes and204sources verified. SupervisorROM32M10K/workRAM4x8M10K/OSD4M10K/noMLAB; AUTOrequested RAM interpreted via actualphysicalcounts. Standardminsetup-.020ns (baselineSlow85u765state[5]→hds),hold+.096/recovery+3.193/removal+.244/pulse+.744; no timingacceptance. Originalfourcorner baseline/strictaudits stillrunning. Firstfitreport parsing encounterednonUTF8degreebyte and incorrectassumed RAMcolumnpositions; corrected usingactualtable rows/latin1 andexplicitphysicalcounts beforeevidence publication.

Queuedread-only worker90697609:33:26UTC for targetedfittedinstruction/peripheral three-modefourcorneraudit afteroriginalauditcompletion. Fittedmode prepare-only/incompletefitnegativeguardpassed; noCPUproposals adopted,fitrerun orassembly. Nextcompletephysicalcorner/criticalendpoint reviewandordinaryu765control/CPUproducerproof. Same30minuteheartbeatupdated.

### 12 October 2026 — Full physical review identifies ordinary read gates

Alloriginalfourcorners andtargetedfittedread audits completed09:43:56UTC.1241reporthashes/all204unchangedinputs verified. BaselineSlow0+.139/Slow85-.020ns;strictSlow0-5.869/Slow85-5.661;fastsetup and allreportedhold/recovery/removalpositive. Supervisor/OSD/internalsound/SAAinputscopes positive; ordinaryPSG→DI_Reg fails-1.186ns, address/peripheral→DI_Reg-2.475ns andDI_Reg→CPUWZ-.228ns remain. RawPSG→IR/WZ absentinall48reports, distinctfrom ordinaryreads. Nofit/assemblyqueued.

Actualinputcapturephaseobserverpasses2141non-M1 addressages>=19ns in40001edges, while1586M1capturesinclude1043recentaddresses. This rejectsblanketaddress/data MCP justification; source/generatedhashes preserved ininput-capture-review.json. Newperipheral review specifiesactualYM/T80producerphaseproof versus56MHzsource-ownedread-returnregister, plusseparateu765state→hdsreset/headpredicateproof andCPUdatahandoff. No timingexceptionadopted. Next usefulwork is correction/proof andindependenthostAPFcontinuation, notpollingcompletedjobs.

### 12 October 2026 — Source-owned PSG read return tested and mapping

BuiltactualGHDLsplit-busT80/fullVerilatorTurbosound-JT12-YM closed-loop fixture. Optional56MHzPSGreadreturn preservesFMdirectstatus. Bothphasealignments pass16001edges/109selectedreads/108datawrites withall16registers/bothchipscovered and visibleCPUstate/checkedbuscontrols equal. Repeatedreset/WAIT/syntheticpause/restore andsource0066resetbehavior included; staleFFnegativecaught. Idealclock/fixturelimits retained, notfulldevice/FM/GPIO qualification. Passivewrappercapturemarker andunuseddividerdefault3 are simulation-only. Unsupportedexport,requiredparameterandspacedMakefailures retained; workingbridge usesexistingVMGHDL/localVerilator andowned-childdeadline. No systempackagesinstalled orfittedsourcechanges.

Prepared204-inputcandidate fromhash-verifiedfrozenbase;exactfourRTLchanges, clock/reset/cadence/firmware/constraints/APF preserved, inheritedlicensesretained. Reported15–25minmapestimate beforeworker910523 launch10:53:17UTC in /tmp/spectrumdeck-psg-read-return-map-20261012.1xsaobpj;25140MiBfree/nootherQuartusmap-fit-STA/allhashesverified. Maponly; nofit/assembly. Nextverifyactualreadreturn56MHzclock/firstcapture/ordinaryCPUtiming and allretainedresources/consumers; existingCPU/address/u765gates remain.

12 October11:23UTC: PSG source-clock return map completed20m22s;96reports/204inputs hashverified, QSFmetadata only,15176regs/1575008bits/14DSP/2PLL. Launched read-only endpoint worker911953 withpreflighted guards for16returnregs/source-firstcapture/ordinaryDIReg andbaseline/strict/qualifieddisk fourcorners. Nofit orclosureclaim; backward clockidentity andremainingCPU/address/u765 gatesnext.

12 October11:25UTC heartbeat: PSGendpoint911953 healthy;16returnguard passes, partialbaselineSlow0 holdpositive (firstcapture+.826/returnDIReg+.678),notfullclosure. Queue912190 runsbackwardevery-register clockidentity onlyafterendpointsuccess. NoextraQuartusfit/inputmutation; logs/workeridentity recorded.

12 October11:54UTC: PSGendpoint/clocktrace completed and420reports/204inputs verified. Strictfourcorner firstcapture+13.174setup/+.651hold, returnDIReg+5.254/+.599. Bothchips16returnFF56MHz, actual17786registerinventory/commonclock identities reconciled;3522priorparserguardfailure preserved andexacttargetlengthnoderepresentatives explain+3supervisorcount. RemainingA→DIReg/DIReg→WZ/IRdecode ordinarytiming andAPFbundleddataCDC open; source/capturegroup reviewnext, nofit/deploy.

12 October12:27UTC: M1capture-suppression temporarygoldens passports/arithmetic/IM2 withactualfrozenCPU; stale0negative detected. Extendedcaptureageassertion findsactualMCycle2/TState3 Aage10ns at351665ns (DIRSet0,WAIT1,A0000), so non-M1classification cannotjustifyblanketaddress2cycle. Preservedsource/generatedhashes andfailures; noproductionchange/map/fit. Nextpreviousrestore/reset/enablehistory andactualintegrationcontract/sourceconsumerproof.

12 October continuation: restorehistoryrootconfirmed; source-reviewed fourreceivingedge modelpasses1857nonM1ages/39770edges. TargetedIN/JPactualCPUproof observes961directWZcaptures each,639/642youngdataagesminimum10ns, passes39770edges/3121reads and1962ordinaryAages. Thus ordinaryDIReg→WZ requiresrealone-cycle repair, notbroadMCP. Missingcoverage/60sectimeout preserved; bounded120sreruncompleted. NoCPU/SDC/map/fitadoption. Source/generation hashes andnextpriority/muxreview recorded.

12 October13:05UTC: selectedcombinational16+signed8carrydecomposition foractualAdd3DI0→WZ15 criticalpath; all19WZwriteprioritiespreserved,threeexpressionsonly. ActualVHDL397312pairspass,CPU39770ports/indexed/JR1065reads+28860IRQ256sequencespass. Immutable204-inputmap916859 launched13:05:20UTC afterhashes/disk/noQuartusguards,reported15–25minestimate. OnlyT80.vhdchanges fromPSGbase; noM1suppression,exception,fit ordeploy. NeedactualmappedQoR/clock/ordinarypathreview beforefit.

12 October13:25UTC: arithmeticmapcompleted20m08s,96report/204inputhashesverified,15173regs/unchanged1575008bits14DSP2PLL/sixmemoryrows/PLLwaveforms. Guardedqueue917288nowendpointSTA thenclocktrace; noQoR/closureclaimyet. Independentactualu765head16seededbranches+2nativeREAD_IDpass, resetfirstCEheadholds,sourceCE6400cases reviewed. Nohdsconstraintproposal/fit/deployadopted. Logs/evidence/nextscopereviewsupdated.

12 October13:33UTC heartbeat: WZendpointhealthy; queuedguardedread-only headDATA proposal918206 aftercompleteWZendpoint/clockreview. Actualpriorstate6/head1scope, strict/proposedfourcorners/control-outputordinary checks; noSDCadoption/fit. Worker/script hashes recorded.

12 October14:01UTC:582reports/204inputshashverified, arithmeticworstWZ-.731→-.080ns mapped/PCallcornerspositive; current64GS RAMclocks traced56MHz/commonclockscopesretained. Headproposalpairpositivebutotherheadinput/output remainnegative. Read-only fittedhead919661 launched14:19:58UTC oldfitroot, nofitrerun/sourceexception. Remainingactualcarry/control/address/CDC/IOgates recorded.


12 October14:31UTC continuation: fitted-head919661 completed14:24:28UTC;128reports/204inputs verified, archiveff5319a8f03f9131eb798520d750c78649ee7787e0d6dc43f7038752e4962cbd. Exactstate6/headD1; proposedpair allcorner setupminimum8.908/hold1.200ns, but ordinaryRAMresponse→head−1.671 andhead→state−2.245 remain. No adoption; RAM read/write everyfastedge means CEspacing alone cannotprove its response age. Physicalscope is originalinstructionbus reference, not currentPSG/WZ qualification.

Isolated simulation worker920535 now runs in /tmp/spectrumdeck-nibble-carry-proof-20261012; status.json/worker.log. Runner /tmp/spectrumdeck-run-nibble-proof.py, identity research/companion/wz-nibble-carry/worker.json. Tests low-byte4+4 carryselect prototype against originalsignedarithmetic397312actualVHDL cases and frozenPSGbase actualCPU ports/indexed/JR/IRQ goldens with120s-owned deadlines. tools/prepare_t80_displacement.py nibble_carry=True and testtool --byte-displacement --nibble-carry are opt-in only; default and allfrozen mapped/fitted inputs unchanged. Initialtransferarchivefilename assertion preserved, recoveryusesexisting fixturepaths. Nextretrieve/sourcehashvalidate simulations before candidate/map selection; synthesis may rejoincarry, noQoRclaim. CurrentWZmap remains−.080ns onecorner; source-specificCPU/address/diskRAM/control/CDC/I/Oproofs open. No newfit/assembly/deploy; same30minheartbeat. Anynewfit requires reviewedfunctional/map/manifest/clockevidence andpriorreported measured estimate (latest1h38m06, prior1h27m35–4h41m plusaudits/placement variability).


12 October14:57UTC continuation: nibblecarry simulation920535 completed14:42:16UTC. ActualVHDL397312pair matrix, CPUports39770edges1065reads/instruction39770edges/IRQ28860edges256IM2 pass; tools/fixtures/generatedVHDL andsixfrozenPSG CPUsourcehashes verified. Archivef992e24c98fe6aadde775c6e461a672bb26c16ac530696479b28e8dcfc4f737d, evidence research/companion/wz-nibble-carry/functional-review.json, rawbuild/nibble-carry-proof-retrieved. Definedbinary/idealCPU evidence only, nohardware/GS/fullopcode/4state claim.

Reported15–25minmap/postmapestimate before launch (recent18–20min measuredmaps). Immutable204-input nibblecandidate onlyT80.vhd differs fromPSGbase; noM1suppression/clocks/reset/enable/priority/firmware/SDCchanges. Worker921293 started14:57:18UTC in /tmp/spectrumdeck-wz-nibble-carry-map-20261012.lr0euf7b, statusbuild/quartus/candidate-flow-status.json/logbuild/map-worker.log;24753MiBfree/noQuartusjobs/allhashesverified. Archive6b250441604019080df3b49c6f8d0a09056808017e9eab17cbb6de4d9397c4f7. Maponly/nofit/assembly. Read-only endpoint/clock queue waitsfor successfulmap; build/nibble-review-queue-status.json/logbuild/nibble-review-queue-worker.log, external /tmp/spectrumdeck-nibble-map-review-queue.py. It reuses knowninstalled actualcollections/detailedfourcornerbaseline/strict/qualifieddisk diagnostics, then backwardclocktrace; preserve anyscopefailure and recoveronlyactualnodeevidence. Outputs build/wz-displacement-map-review and build/wz-register-clock-source-review withinnewroot. Oncompletionretrieve/hashreports/204inputs, compareactualcarry/muxQoRagainstlow9WZroot andreconcileallclocks/resources/GSaliases. NoQoRclaim untilmeasured; headRAM/control/address/CPU/CDC/I/Ogatesremain. Nonewfit beforeproof/map/manifest reviewandreportedmeasuredestimate.


12 October15:31UTC review: nibblemap921293 completed15:17:05UTC in19m47s; endpoint/clockqueue921514 completed15:29:56UTC.556reporthashes/all204inputs verified; archivefa57c926c78acb0f931141d48bfd2a785e31ec6248d8e9ffe44bf05948952e38. Evidence research/companion/wz-nibble-carry/{map-review,register-clock-review}.json/rawbuild/nibble-map-retrieved.15176mappedregs/1575008bits/14DSP/2PLL andall6supervisormemoryrows unchanged.17778logicalclocks/3525supervisor; allcommonlow9 consumerclocks unchanged, actual64GS RAMpins56MHz. Exact6added4removedtargetlength representatives andreturnedi_srt0 account+3; noinputchange. Genericclockchecks0; I/Ogaps28/214remain.

Measuredtradeoff: strictWZ Slow0+.167/Slow85+.618 (prior−.080/+.518), holdmin1.140. PCSlow0−.286/Slow85+.489 (priorallcornerPCmin1.008); slowPCcriticalDIReg4→PC15/11 Add11/sd_add_disp+PCmux,data8.949ns. NewWZdata8.496 versusprior8.743. OrdinaryA14→DI7−.807/globalIRdecode−11.227/unplacedCDCremain. Notphysicalclosureandnotnetallconsumeracceptance; nofit. CurrentphysicaldiskheadRAMinput−1.671/head→state−2.245/referenceCPUfailures remaingates.

Nextisolatedhybridgoldenworker923032 in /tmp/spectrumdeck-wz-pc-hybrid-proof-20261012/status.json,worker.log; runner /tmp/spectrumdeck-run-hybrid-proof.py. Keeps previouslow9 PCexpression andnibblecarryonlytwosignedWZexpressions throughseparatecombinhelpers; noassignmentpriority/reset/enable/clock/SDC/firmware changes. tool --byte-displacement --nibble-carry --pc-low9, identityresearch/companion/wz-pc-hybrid/worker.json. ActualVHDLnibblematrix andactualoriginalCPUports/instruction/IRQgoldens withowned120sdeadlines. Retrieve/hashsource/tools/generated/results oncompletion; passingindividualhelpers cannotguaranteecombinedmappingQoR. Newmaponlyafterproof/newimmutablemanifest, measured15–25minestimate; nofitbefore reviewedmap+reportedfitestimate. Preserveallfrozenroots/failures. Continue sourceCPUaddress/reset/restore/headRAM/CDC/I/OandindependenthostAPFwork. Same30minheartbeat.


12 October16:01UTC continuation: hybridCPUproof923032 completed15:38:20UTC.397312nibblematrix plusactualfrozenCPU39770portedges1065reads/instruction39770edges/IRQ28860edges256IM2 pass; allsource/generated/tools/fixturehashes verified; exactPC low9 helper/twoWZnibble expressions checked. Archiveaa9bb609b1cb18c3cc589e81f29518af345f0f6aca5846745203c19eb8a400b9; research/companion/wz-pc-hybrid/functional-review.json/rawbuild/hybrid-proof-retrieved. Definedbinary/idealCPU only, individualfunctionproof doesnotimplycombinedmappedQoR.

Reported15–25minmapestimate beforelaunch.204-input immutablehybridcandidate onlyT80.vhd changes fromPSGbase, noM1suppression/reset/enable/clock/priority/SDC/firmwarechange. Map923993 started16:03:35UTC in /tmp/spectrumdeck-wz-pc-hybrid-map-20261012.nz_zu5rg, build/quartus/candidate-flow-status.json/logbuild/map-worker.log,24581MiBfree/nootherQuartus/allhashesverified. Archive1905265867505774e5cf688afb29ee3869ae0f7eb9a4e4cd6eadba42e7290e56. Queue924148 started16:04:25UTC, build/hybrid-review-queue-status.json/logbuild/hybrid-review-queue-worker.log; external /tmp/spectrumdeck-hybrid-map-review-queue.py uses knowninstalled endpoint+clock drivers andguards. Actualauditoutputsbuild/wz-displacement-map-review/status.json andbuild/wz-register-clock-source-review/status.json innewroot. Oncompletionretrieve/hashallreports/204inputs,compareactualWZandPCcarry+muxpaths/allcorners, resources/memory/MainGSbindings/clockconsumerdelta; do notreuseprevious17778counts orassumehybridretainsindividualQoR. Nofit/assembly/deploy; anyfurtherfitneedsreviewedproof/map/manifest andpriorreportedmeasuredestimate. LocalLisbonmapETA17:18–17:28, auditsroughly17:30–17:45; estimatesnotdeadlines.

Independentactualu765RAMresponseproofcompleted: actualRELOAD_TRACKINFO changes address/head/buff_wait onCE, CE-offparentedge capturesfreshRAMandclearswait, nextCE usesfreshzero/nonzero response torestoreheadoradvance. Twofirst-consumption cases atONEparentedge afterRAMresponse, all16headcases/2nativeREAD_IDretained. Stale1RAMresponse injectedatcapture producesexpectedfreshzero failure; positive/negativeactualRTL/sourcehashesmatchnewcandidate. Evidence research/companion/u765-head/ram-response-review.json; rawbuild/u765-ram-address-response-proof and-stale-negative. Startingreloadstate/metadata seeded, notfullDSK/APF/scanexclusion/device proof. This rejects justifyingRAMoutput2cycle fromstateCEspacingalone; noSDC/productionadoption. Test-helperinitialquoteSyntaxError fixedbeforesimulation; initialwrite-response-onlyfixture preserved separately. Nextactualscan/write/reloadexclusion,fittedRAMzero-predicate/clocktoQ+route andhead→state/reset/controlproof; CPUaddress/IR/CDC/I/OandindependenthostAPFworkremain. Same30minheartbeat.


12 October check: hybrid map923993 andendpoint/clockqueue924148 completed16:23:34/16:36:02UTC (Lisbon17:23/17:36).556reporthashes/204inputs verified; archive5785d974ed55fe8e6d71c66cd38b750b20c917747ebce39f489b94c759ca0524. Research/companion/wz-pc-hybrid/{map-review,register-clock-review}.json/rawbuild/hybrid-map-retrieved.15172mappedregs/1575008bits/14DSP/2PLL/sixsupervisormemoryrowsunchanged;17774logicalclockregs/3522supervisor,exact1added5removednibblealiases/allcommonclocksunchanged/64actualGS RAMclk0pins56MHz. TwointernalPLLnodes unresolved asbefore;clockgaps0/I/O28/214remain.

HybridNOTselected: strictSlow0WZ−.499/Slow85−.069,PC+.142/+.637,holdpositive; ordinaryA→DI−2.358/globalIRdecode−10.790 unplaced. Priorlow9comparison WZ−.080 withPCmin1.008 isbettercombinedhandoffbaseline; nibbleallthreeWZ+.167 butPC−.286. Functionalhelperequivalence doesnotretaincombinedsynthesislogic/sharing/muxQoR. Stop furtherarithmetic-only variants until actualwhole-cone/controlproof or physicalevidence justifiesnextcorrection. Allfrozenattempts remain; nofit/deploy launched. Next actualsingle-cycleRAM/CPUordinaryhandoff repair/capturegroups/resetrestore/sourceaddress/CDC/I/O contract review, notpollingcompletedjobs. OldFDC RAMoutputfirstconsumptiononeedge meansdonotextendCEstatepairtothisdata; RAMpredicate structuralcorrection requiresrealRAM/writer/latency/hold/functional comparisons andmapmemorypacking. CPUdata2cycle/PSGfalsepath/hierarchyMCP remainunadopted. Futurefitrequiresreviewedcandidate/proofs/map/manifest andpriorreportedestimate1h27m35–4h41mplusaudits/placementvariability. Same30minheartbeat continuesauthorizedwork.


12 October17:01UTC continuation: VMidle/noQuartus/24405MiBfree, nocompleted-jobpoll. IsolatedFDCstoredpredicateprototype stores17-bit(nonzero,offset16) word, reads/writesflaganddataatsameparentedge andsamewritebypass; exactlytwo offsetzero conditions replaced. Productionu765/source/constraints unchanged. ActualVerilator66560writes/66560reads/all1024addresses/bothdrives/2048resetread checks pass; intentionalstaleflag0withword1 counterexample detected. Existing16headwritercases/2nativeREAD_ID/twoactualRELOADaddress-firstconsumption cases pass ontransformedcontroller, namedproceduralscopeonlyverified; noextra sequentialcycle. Sourcehashesmatchlow9candidate. Evidence research/companion/u765-offset-predicate/functional-review.json; rawbuild/u765-offset-predicate-proof/-stale-negative/-head-proof. Helpers tools/prepare_u765_offset_predicate.py/tools/test_u765_offset_predicate.py; test_u765_head.py --predicate-experiment opt-in, nofrozenmutation.

NOTreadyformap: testsqualifywritteninitializedrows, not cold/unwrittenword-tag correlation oractualimageacquisitionlifetime. SourceCOMMAND_IDLE inhibitscommandswhilescanstatesnonzero; scanstartsunderidle/sd_busy/scan_lock andpublishesimage_ready afterheaderprocessing. Needactualimage-scan/buffer/ack/headerfixturesprovingconsumedrowswritten beforelookup acrossbothdrives/single-double-side/malformedzero-tracks/remount/reset; preserveoriginalunknown/failurelimits, noassumedRAMpowerupzero. Thenwhole-controller/goldencomparison andimmutablemapresourcepacking/predicatewritefirstcapture/read/headpaths/hold/clockchecks.17-bitstorage maychangeinference/packing; noresourceortimingclaimuntilmapped/fitted. All arithmeticattemptspreserved, stoparithmetic-onlyvariants; CPU/CDC/I/OandhostAPFworkremain. Noactivejobs/newmap/fit/assembly/deployment, nohumangateyet. Same30minheartbeat.
