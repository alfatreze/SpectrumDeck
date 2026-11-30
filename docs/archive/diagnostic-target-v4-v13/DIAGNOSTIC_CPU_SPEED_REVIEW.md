# Supervisor speed and incremental title conversion

15 October 2026. The faster CPU option is useful enough to prepare as an isolated candidate, subject to new map/physical evidence. No deployed or frozen clock configuration changed.

## Implemented firmware change

The catalog loop now converts at most32source bytes per call, carrying UTF-8 state across calls. Output row count stays zero until every row validates. Partial conversion returns PENDING before any title word or READY status is submitted. Conversion begin/failure additionally clears at most190glyph cells. Cancellation, remount and other non-READY states abandon the cursor; replacement clears the old image and rewrites all48staging words. Input and application/transport service run before conversion on every call.

The synchronous codec API remains available and unchanged for existing callers. The new cursor adds28bytes to this probe's global allocation. RV32I static frames are0bytes for begin,32for incremental step and48for the catalog loop, excluding nested calls. The linked workload's observed SP high-water remains688bytes.

ASan/UBSan tests pass the original full Unicode scalar/prefix/tail/alias oracle against both codecs, budgets1..33, zero budget, UTF-8 splits, every malformed tail-byte position, unterminated/empty pages, cancellation at all39partial full-page chunks, replacement, input failure/rearm, old bank failure/retry/selection coverage and drain tests. A generated early-row-count mutant fails the unpublished-output assertion. A test harness return-type issue and a mistaken neutral-rearm expectation are preserved; only fixtures were corrected for those failures.

## Measured clock comparison

The independently decoded five-row/255-byte-title catalog,256-byte CRC reads, native linked Pico/APF/metadata/input/title/raster fixture and full-frame oracles pass at both modeled speeds. The firmware binary is byte-identical between them. Fixture differences are limited to supervisor clock period and the millisecond-clock frequency parameter. Each profile completes211host commands and16full catalog reads; all153600checked pixels agree with the independent oracle.

| Profile | Maximum observed whole call | Nominal time |
|---|---:|---:|
| Previous monolithic conversion,7MHz | 139077cycles | 19.87ms |
| Incremental conversion,7MHz | 124539cycles | 17.79ms |
| Identical incremental firmware,14MHz | 124539cycles | 8.90ms |

The current maximum enters and exits MOUNTING, with zero title-step PC residence. The title transition spike has been removed; mount work is now the measured maximum. This classifies the measured phase, rather than proving that CRC alone accounts for every cycle. A128-byte mount-read option or bounded CRC continuation could reduce this remaining7MHz interval, but neither change is implemented here.

The models use ideal142ns and71.428ns CPU periods, with nominal7/14MHz timebase parameters; they do not observe those frequencies on hardware. These finite results do not establish a worst case across every catalog, host latency, error or input sequence. The stress probe occupies16176of16384ROM bytes, including long expected-title constants; frozen entrypoint size/headroom must be rebuilt separately before selecting a new firmware image.

## Faster CPU plan

A14MHz diagnostic supervisor is a reasonable next candidate for measured headroom. The current generated main PLL exposes112/56/7MHz outputs and the diagnostic wrapper selects7MHz;14MHz is not currently an exposed output. Use a separately generated vendor PLL configuration with a14MHz output, rather than introducing an ad hoc fabric clock. Update the diagnostic clock/timebase configuration together; keep bridge and pixel rates explicitly unchanged.

Before any physical acceptance, review the new generated PLL settings/clock graph, all CPU/ROM/workRAM/payload read clocks, reset release, mailbox endpoint bounds and fastest/slowest corner requirements. Four-destination-period CDC maxima shrink in absolute time when the destination doubles in rate; recompute their effective values and physical margins. Related PLL clocks stay related. The ordinary bridge-domain payload length result contract must not be widened merely because CPU software runs faster. No new timing exception is implied by the simulation.

Recommendation: retain incremental conversion and prepare14MHz as a separate diagnostic map candidate, comparing clock/resource/ordinary-path evidence against the frozen7MHz reference before a fit. This is a modest frequency experiment, not a claim that14MHz is already supported. Higher rates can wait for that evidence. The unresolved SPI/external I/O contracts and existing fit gates remain applicable.

Evidence: `incremental-titles-results.json`, `incremental-titles-negative-results.json`, `incremental-titles-setup-results.json`, `incremental-budget-7mhz-results.json`, `incremental-budget-14mhz-results.json`, and `cpu-speed-comparison-results.json`. Compiled two-state simulation, modeled host/PAD and synthetic allocations remain limits. No PLL/IP/QSF/SDC/frozen firmware/fit/assembly/card changes or schedule reactivation occurred.

## V12 mapped follow-up

The isolated14MHz vendor-PLL/firmware candidate now maps with only one extra timebase register, unchanged memory/DSP/PLL totals and unchanged existing clock ownership. Strict CPU self-domain default-corner unplaced setup is+53.282ns; actual RAM clock ownership and retained PAD initialization pass. Global strict CDC/reset/interface gates remain open. See `DIAGNOSTIC_14MHZ_MAP_REVIEW.md`; no physical fit or default-clock change occurred.
