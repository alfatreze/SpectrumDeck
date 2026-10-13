# Extracted diagnostic supervisor

13 October2026. `companion_diagnostic_supervisor.sv` is a reusable supervisor
subsystem, not an APF `core_top`, a Quartus project or a deployable Pocket build.
It composes actual PicoRV32, synchronous sprom, four byte-banked spram memories,
relative diagnostic transport bus/frontend/guarded reader/timebase, typed PAD
crossing, ABI2 title/status bus and frame-coherent catalog raster/font renderer.
The unchanged real exported APF bridge and tagged broker/payload/result/release/
drain composition remain outside this module at explicit ports.

Parameters supply both24-bit CPU window selectors, bridge payload base, clock
frequencies and ROM/font initializer paths. Defaults disable CPU execution.
Window selectors must be distinct and outside the fixed ROM/RAM ranges. ROM
is exactly00000000..00003fff; work RAM is exactly10000000..10003fff. Unknown
access returns zero and raises sticky `decode_fault`; address bits above the
16KiB boundary cannot alias either memory. RAM byte lanes retain the tested
registered-address primitive. No automatic transport reset or fault clear.

An optional parent-controlled extension bus supplies selected/ready/data for
otherwise unmapped requests; internal regions always take priority. The native
proof uses it for explicit synthetic firmware markers at60000000. Its immediate
acknowledgement changes marker overhead from the prior fixture, not the tested
firmware binary or memory implementation. Shipping firmware must remove these
markers or specify a real diagnostics peripheral. Caller must supply locally
released resets belonging to one joint drained lifetime. Cancellation continues
through the frontend; it is not an independent reset mechanism.

`tools/test_companion_supervisor_system.py` verifies the prior66-source native
proof and all13 generated artifact hashes before replaying its exact linked
firmware through this subsystem. Actual CPU owns all accesses; RAM is poisoned
only by test fixture initialization. Unseeded catalog CRC/page/title acquisition,
B cancel/late drain/A retry and153600 complete CANCELED/READY pixels pass the
independent font/Unicode oracle.25 commands,1319373cycles to firmware marker,
1537440 to display observation,640 observed stack bytes and89018 maximum whole
loop-step cycles. ROM13896/global2820 bytes remain those of the frozen ELF.
This finite247-byte one-game case does not establish a frame deadline.

`tools/test_companion_supervisor_decode.py` separately forces CPU output wires
to exercise the decode/configuration guard: byte-bank writes, ROM/RAM out-of-
range alias denial, unknown zero/fault, default-disabled CPU and reset of an
unoccupied fault state. It is structural simulation, not firmware execution or
occupied reset qualification. Deliberately replacing exact RAM range decoding
with the old high-nibble decode fails `RAM alias escaped`.

`supervisor-source-manifest.json` hashes57 sources across the resolved subsystem,
external tested transport, unchanged APF boundary, firmware libraries and
font/license obligations. The tool deliberately emits no QSF or SDC. It records
which clock consumers, resets, source/IP/initializer/license and physical
boundaries remain unresolved, rather than inheriting full-core constraints.

The existing generated main PLL reference has112/56/7MHz outputs; it is not an
adopted diagnostic clock configuration. Existing `mf_audio_pll_0002.v` has
12.288MHz and3.072MHz outputs with phase0, so it cannot supply the required
same-frequency90-degree video clock. Generate and review distinct vendor IP
before binding the APF DDIO clock. CPU/ROM/RAM retain ordinary timing; pixel
posedge ROM/metadata to negedge RGB retains half-cycle checks. Each real
bundled-data mailbox needs exact physical bounds and synchronizer-only
exceptions; no hierarchy-wide async grouping or CPU multicycle is supplied.

Next bind the unchanged APF wrapper/PAD receiver, physical clocks/reset/boot,
bridge endian/read mux and accepted-epoch host completion contract. Resolve
runtime slot/file-size/firmware entrypoint, safe unused pins and silent audio.
Then close the source/QIP/SDC/initializer manifest, review map resources/clocks/
I/O/CDC and report measured fit estimate before physical qualification. Current
host/receiver words are emulated, allocations synthetic and clocks ideal.
No fulltop/Pocket/occupied-reset/arbitrary late-write/physical CDC/timing/packing
qualification, map/fit/assembly/deployment or recurring automation was added.


14:14Lisbon update: opt-in LIFECYCLE_CONTROL now connects acknowledged ordered
APF Run/Stop commands to CPU admission/cancel/reset, with copy/publication/full
transport quiescence before restart. New pixel PLL IP and clock/silence wrapper
are prepared. See DIAGNOSTIC_CLOCK_LIFECYCLE.md; physical top and clock/timing/
reset/host/device qualification remain open. Prior source/runner evidence is
preserved; source manifest V2 records the new subsystem revision explicitly.
