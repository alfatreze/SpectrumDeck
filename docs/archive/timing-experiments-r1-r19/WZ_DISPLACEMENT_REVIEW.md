# Signed-displacement carry decomposition

12 October2026. Isolated map-only experiment, no production source or timing exception adopted.

The mapped strict worst ordinaryinput path is DI_Reg[0]→WZ[15],9.394nsdata/6logiclevels against8.928ns relationship and-.185nsskew, setup-.731ns. Actual full path traverses Add3 carry cells. Direct LDZ/LDW loads have one-fast-edge changed-data consumption, but they do not alone identify the cross-bit carry failure: PC-relative and indexed signed-displacement arithmetic also feedsWZ. All19WZassignment sites were inventoried; changing writer priority would be a different, riskier transformation.

This experiment changes only three existing signed(base16)+signed(displacement8) expressions: relativePC, relativeWZ and indexedWZ. It preserves every assignment's location, clock/reset/enable, priority and register stage. Let base=256h+l, displacement=q-256s, where s is its sign bit. Low9 sum produces c=floor((l+q)/256). Result low=(l+q)mod256, upper=(h+c-s)mod256. Precompute upperh/h+1/h-1 independently, then select by(c,s). The intended benefit is eight lower carry bits plus upper selection rather than a displacement-dependent16bitcarry. Quartus may flatten/rejoin the cone; map and physical reports must demonstrate any improvement.

ActualVHDLfunction passes397312 defined-input arithmetic pairs: exhaustive65536low-byte/displacement combinations at sixupperboundaries, plusall256upperbytes across16carry/sign boundary combinations. This supports the modulo arithmetic identity; no four-state/uninitialized-input or hardware qualification claim. The transformed actualCPU passes39770edges/1065ordinaryport samples (indexedopcodes/relativejump/syntheticWAIT/pause/BUSRQ/qualifiedrestore) and28860IRQedges/256IM2sequences. Originalsource/generatedhashes verified. M1 capture behavior is retained for this experiment: the earlier M1 suppression hypothesis is not included. Golden fixtures are not exhaustive modes/GS/NMI/fullsnapshot proof. Inherited CPU license headers retained; original transformation/test tooling does not relicense inherited RTL.

Immutable204-inputcandidate changes only src/fpga/core/T80/T80.vhd; existingPSGreturn/instructionbus/u765qualifieddata/PLL/OSD repairs preserved. Sharedmain/GS arithmetic changes are combinational; guestcadence, firmware, APF and allconstraints unchanged. Worker916859 started13:05:20UTC in /tmp/spectrumdeck-wz-displacement-map-20261012.0k5mejke,24979MiBfree/nootherQuartusjobs/allmanifesthashesverified. Map/genericclock estimate15–25minutes reported beforelaunch, basedon19–20minute measuredmaps. Nofit/assembly/deployment.

Onmapcompletion retrieve/hashreports/204inputvector, onlyQSFversionmetadata reviewed separately. Inspect actualadders/logic/ALUT/register counts, main/GSbinding and completeclockownership; timeDIReg→WZ/PC plusallordinaryinput/reset/restore/IR/MCycle/GS paths baseline/strict fourcorners. Preservefailedscopeguards and inspectactualnodes for analyzerrecovery. A quicker mapped carry cone does notqualifyphysicaltiming. Addresscapture/M1data-use/snapshotintegration, otherCPU/u765/CDC/I/O gates remainopen. Anynewfitneeds currentmap/proofs/manifest review and measuredreportedestimate.

## Completed mapped endpoint review

12 October14:01UTC check: endpoint13:37:30UTC/clocktrace13:38:51UTC/headproposal13:45:07UTC completed;582reports/all204inputs hashverified in supplement-review.json, rawbuild/wz-supplement-retrieved. StrictDI→WZ setup improves from-.731ns to-.080ns Slow0 (+.518Slow85), allfastpositive; holdminimum+1.100ns. PCinputsetup min+1.008/hold+1.264 allfourcorners. The remainingWZ path crossesAdd9lowercarry followedbymux; data8.743ns versus9.394, stillsixlogiclevels. No physicalclosureclaim. Ordinaryaddress→DI_Reg Slow0-.534ns, IR→IncDecZ/globalSlow0-10.948 andAPFbundleddatahold issues remain.

17775logicalclock registers reconcile;allcommon consumer clocks unchanged, main367/GS361/Pico/OSD/APF andPSG16return scopes retained. Current64GS RAMclock0pins explicitly trace to56MHz. EightpriorWEproxy names disappear, i_srt[0] reportedlostfanout andtargetlengthrepresentatives change; register aliases cannotbe interpretedas addedclockdomains. Physicalwrite/control semantics andI/O/devicegates remain. Nofitqueued.

Next use the remainingactualAdd9 path tochoose furtherlowercarry/select optimization orphysicaldiagnostic fit onlyafter reviewedsource/proofs/manifest andmeasuredestimate. Do notreplace actualone-edge input consumption witha dataexception. CPUcontrol/address/snapshot proof remainsindependent.

Experimental follow-up: low-byte carry-select prototype precomputes upper-nibble sum with/without lower-nibble carry. It remains combinational, opt-in test only; actualVHDL matrix and CPU goldens queued as worker920535. Default low9 implementation/currentimmutablemap preserved. No measured QoR or hardware acceptance for this prototype; Quartus may merge its arithmetic.

Nibble variant goldens completed and source/generated hashes verified; isolated map921293 now measures whether Quartus retains the decomposition. See research/companion/wz-nibble-carry/functional-review.json and map-worker.json. The low9 candidate remains unchanged for comparison. No physical closure or new fit.

## Nibble map tradeoff

The fourcorner mapped WZ setup is now positive (minimum+.167ns), but PC Slow0 setup is−.286ns versuspreviouslow9minimum+1.008ns. DetailedPC path isDIReg4→Add11/sd_add_disp/PCmux→PC15/11,8.949ns; WZdata8.496ns. All556reports/204inputs verified; actualclocks/memoryretained. This rejects treating all-three nibble arithmetic as a net accepted correction. An isolated hybrid goldentest now keeps prior PC low9 and uses nibbleonlyforWZ. Bothhelpers arecombinational; source/priority/control unchanged. Mapping may merge/share them, so require measuredcombinedQoR. No physical timing acceptance orfit yet.

## Hybrid result and stop condition

Hybrid returns PC Slow0 setup to+.142ns, but WZ worsens to−.499ns (Slow85−.069). Full556reports/204inputs verified; clocks andmemoryqualified. It is not selected over prior low9 comparison (WZ−.080, PCmin+1.008). Stop arithmetic-only variations here: helper equivalence doesnotpreservewhole-cone sharing/mux synthesis. Next source-specific ordinaryhandoff/control proof or physical evidence must justify a further correction. All mapped attempts retained; nofit orCPU timingexception adopted.
