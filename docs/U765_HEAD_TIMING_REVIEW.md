# Disk state-to-head timing boundary

12 October2026. Functional/source preparation only; no timing exception adopted.

The prior physical baselineSlow85 state[5]→hds path fails-.020ns at112MHz. Unlike byte-count/seek, state has a reset assignment outside CE. All92state assignments reviewed: exactlyone outside the functionalCE branch, reset→COMMAND_IDLE. All eighthds assignments are in that CE branch and none belongs to COMMAND_IDLE. Keep actualreset/enable/hold/setup and downstreamhead/RAM paths ordinary until a reviewed narrowdata pair qualifies.

Actualcontroller tests sensitized READ_ID1, RW_DATA_EXEC8, SETUP0/7, RELOAD_TRACKINFO, RELOAD_TRACKINFO1 and both RELOAD_TRACKINFO4 outcomes:16seededhead cases, CE-off hold, reset holdshead and a deliberately adjacentfirstpostresetCE doesnotwritehead. Two nativeREAD_ID packets reach the headwrite through actualport strobes/opcode/headbyte. Tests use actualcontroller/RAM/trackROM; internalstate/metadata seeded for broadbranch coverage, drive0 only, notfullDSK/APF/devicequalification.

Frozen core generates ce_u765 as a registered counter/turbo predicate gatedbycpu_en. Allinitial/requested turbo masks are1/3/7/15/31, eachwithbit0=1. Counterincrements everyparentedge, so a validmask alwaysblocksoddcountervalues; dynamicmask/enablechanges cannotcreateadjacent assertedregisteredCE. Source-derived6400adjacent counter/mask/enable combinations pass. This is source-contract enumeration, not a full synthesized timing/CDC/hazard proof.

Normalstate launches/head captures areCE spaced. Freshresetstate is IDLE, which doesnotconsumehead data, includingfirstadjacentCE. That supports investigating a narrowstate-register→hds DATA-pin pair while leaving synchronousreset/control/clock-enable and allotherconsumers timednormally. Do notcopy the existingbyte-count→seek pair blindly. Before adoption require actualmapped/fittedstate/headdata collectionnames andholdrelationships, earliestcapture/command/reset coverage andfourcorners in aseparateproposal analyzer. A read-only proposal is queued after the WZ endpoint/clock review; no production adoption. Source/generatedevidence in research/companion/u765-head/functional-review.json.

Read-only queue918206 started13:33:49UTC in the WZmaproot. Analyzer compares strict/proposed2setup/1hold from actual6state registers to1hds DATApin; allcontrol/output/globalreset paths retain ordinary timing. Exactcollection counts derivefromprioractualclocktrace; currentexecution mustqualifynames andholdedges. QueuewaitsforWZendpoint andclocksuccess, aborts onfailure. This is diagnostic work, not a constraint endorsement.

## Completed mapped diagnostic

Allfour proposedstate→head DATA setup/hold positive,min+7.936/+2.581ns. Strictpair Slow0-.992/Slow85-.447ns. Otherheadinputsetup still-4.947ns andhead-outputsetup-.851ns unplaced; passingthepairdoesnotclose thewholeheadregister orcontrol. Exactstate0..5 andic|u765|hds|d printedbyinstalledSTA; all204inputsunchanged. No productionadoption.

Read-only physicalreferenceworker919661 started14:19:58UTC in preserved /tmp/spectrumdeck-instruction-bus-map-20261012.y303rxrv. Current inherited outputname is build/u765-head-fitted-fitted-proposal-review/status.json (double fitted dueanalyzernameconstruction), logbuild/head-fitted-worker.log. Reusescompletedfit, nofitrerun/source mutation. Oncompletionretrieve/hashreports/204inputs andinspect actualphysicalscope/hold/control/outputcorners; anyscopefailure mustbe preservedanddiagnosedfromactualnodes.

## Completed physical reference diagnostic — 12 October, 14:24 UTC

Worker919661 completed using the original instruction-bus fitted database. All128 selected reports and204 source hashes verified against that original immutable candidate; only reviewed QSF version metadata differs. The exactsixstate nodes and hds DATApin are printed. Proposed state→head setup is positive in allfourcorners (minimum+8.908ns); holdminimum+1.200ns, setuprelationship17.856ns and holdrelationship0ns. No production adoption.

Ordinary head-input setup still fails−1.671ns Slow0/−1.563ns Slow85. The detailed physical path starts at an inferred track-offset M10K timing proxy (porta_we_reg), traverses portadataout/WideOr23/always1/Selector132, and ends at hds|d; this is an actual RAM response path, not evidence that the source register is a functional write-enable value. RAM reads/writes run on every parent clock outside CE. RELOAD_TRACKINFO1 uses image_track_offsets_in!=0 to decide head restore, guarded by buff_wait/sd_busy. State/head CE spacing alone cannot justify a RAM-source timing exception. CPU M1/address/IORQ/RD handoffs into head also remain ordinary.

Head→state[4] setup fails−2.050ns Slow0/−2.245ns Slow85. All reported head hold checks pass, but the selected setup proposal leaves both ordinary groups unchanged and global strict CPU negatives remain. Review RAM address/write/response stability and first actual head capture, including reset/reload/buffer concurrency, and head-to-state capture separately before any further constraint. Use actual production RAM wiring and counterexamples; do not extend this DATA pair to the hierarchy. Evidence: research/companion/u765-head/fitted-proposal-review.json, raw build/head-fitted-retrieved. No fit rerun, assembly or device qualification.

## RAM output first consumption

The actual source reload-address/buff_wait fixture observes fresh RAM zero and nonzero responses consumed one parent edge after the RAM output changes. State CE spacing doesnotextendthis response interval: enabled RELOAD_TRACKINFO changes address/clearshead/setswait, CE-off edge capturesRAM and clearswait, nextCE consumesresponse. Stale-response injection fails as expected. Startingstate/metadata/PCN areseeded; legal image-scan/write concurrency and full DSK/APF/device behavior remain separate gates. This evidence retains the real RAMoutput one-cycle requirement and forbids extending the state→head DATApair to RAM. See ram-response-review.json and tests/tb_u765_head_ram_response.sv. No production change.
