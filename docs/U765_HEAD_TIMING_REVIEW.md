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
