# SPI receive data capture contract

15 October 2026. Original APF source plus finite digital delay experiments. No production RTL, frozen source or SDC changed.

`io_bridge_peripheral` assembles a byte every fourth rising serial edge. That edge publishes both `rx_byte` and `rx_byte_done`; the following serial edge clears done. The byte is held until the next four-edge assembly. The bridge continuously samples data through `rx_byte_1` and `rx_byte_2`, while `s03` synchronizes done and the parser delays its rising pulse twice. Parser address/write consumers use `rx_byte_2` only under `rx_byte_done_r_2`.

For an ideal done transition first sampled by synchronizer stage1 on bridge edge N:

| Edge | Control observation after edge |
|---|---|
| N | stage1 sees done |
| N+1 | stage2 sees done |
| N+2 | synchronized output rises |
| N+3 | first parser pulse register rises |
| N+4 | second parser pulse register rises |
| N+5 | parser consumes byte2 previously captured on N+4, sourced from byte1 sampled on N+3 |

Thus the relevant byte1 sample occurs three bridge periods after the first control-stage sample, two periods before parser consumption. Earlier byte1 values are overwritten. A late or missed control sample shifts this sequence; the external source must still hold the correct byte through the relevant capture, and the pulse must be observed. This table is ideal RTL scheduling, not a metastability bound or an SDC declaration.

The new test-only delay probe leaves control synchronization unchanged and adds a uniform inertial delay before byte1. Each positive case retains84writes/42bufferedreads/840consumed bytes, serial periods42/70/126ns and seven launch offsets. Added data delays0/28/41ns pass. The observed minimum relevant source-to-byte1 age is44ns, compared with72ns to parser consumption. A56ns late-data mutant fails the independent missing-write observer. Prior early-sample and late-sample poisoning results remain preserved.

These results reject treating the complete data path as unconstrained: correct late data is required. They also show why a synchronous same-edge hold report alone does not describe the asynchronous bundled-data protocol. Neither conclusion authorizes a false path, a guessed multicycle, or a41ns hardware maximum. A physical constraint must account for differential data/control delay, source clock-to-Q, setup/hold, uncertainty and minimum byte-hold time. Control pulse-high and pulse-low durations also require a real host bound. The inherited aggregate throughput comment does not supply those bounds.

Before adopting any scoped constraint, bind all eight source/data1 endpoints in the named mapped candidate, state the minimum host pulse/byte-hold contract, and evaluate the last relevant capture at the fastest and slowest corners. Existing unplaced−4.341ns SPI hold evidence is retained. Fitted pin/routing and synchronizer placement remain post-fit review items. No physical closure or Pocket compatibility claim follows from this experiment.

Evidence: `research/companion/diagnostic-target/spi-data-delay-results.json`; raw `build/bridge-spi-data-delay-final`. The initial forward-declaration elaboration failure and subsequent negative-observer wording correction are preserved separately in `spi-data-delay-setup-attempts.json`. Both corrections affect generated fixtures/observers only.

## V12 mapped endpoint binding and control-lateness follow-up

The strict V12 audit completed in 56.66 seconds with all 57 inputs unchanged. It binds 31 exact registers: eight source bytes bits, eight first-stage bits, eight second-stage bits, source done, four synchronizer registers and two parser pulse registers. The eight source bits and done use `bridge_spiclk`; the other 22 registers use `clk_74a`. The exported APF source hashes match the native delay probes. No timing exception, maximum delay or multicycle command was added to this audit.

| Strict default Slow85 mapped group | Setup ns | Hold ns |
|---|---:|---:|
| Each source data bit → byte1 | +17.035 | −4.341 |
| Source done → control stage1 | +17.035 | −4.341 |
| Each byte1 → byte2 | +12.725 | +0.049 |
| Byte2 → parser, 71 reported paths | +10.535 | +0.229 |
| Pulse2 → parser/control, 81 reported paths | +9.615 | +0.837 |

The asynchronous rows retain the strict reference's artificial same-period/same-edge relationship. Their positive setup values do not prove the bundled protocol; their negative hold values do not justify adding delay to every first-stage data path. The ordinary bridge-domain pipeline and parser paths remain checked. These are unplaced estimates, not fitted margins.

A separate transition-preserving control-delay probe adds 0, 14, 28 and 56 ns before the unchanged done synchronizer. Each retains 84 writes, 42 buffered reads and 840 consumed bytes across the same three ideal serial rates and seven offsets. The observed relevant byte1 ages are respectively 44–56, 58–70, 72–84 and 100–112 ns after publication. A 140 ns control-delay counterexample fails the independent missing-write scoreboard after the byte has advanced. These values are selected test inputs; neither 56 ns nor 140 ns defines a physical safe threshold.

The initial continuous-assignment delay model filtered the 42 ns pulse when its inertial delay exceeded the pulse width. Its failed fixture, tool and logs are preserved. The corrected test uses delayed nonblocking assignments to preserve each transition. At extreme lateness the original age assertion compares against a newer byte publication; that run is also preserved. Only for the final 140 ns counterexample, that age assertion is removed so the independent address/data/command scoreboard establishes failure. No DUT or production APF change was made.

### The two-sided contract still needed

Relative to source byte publication, define:

- `E_min`, `E_max`: earliest/latest effective first-stage control sample that propagates coherently through the remaining synchronizer. These bounds must include actual control clock-to-Q, routing, sampling phase and the assumed synchronizer-resolution behavior.
- `A_max`: latest arrival of this byte at byte1's data input, including source clock-to-Q and routing.
- `N_min`: earliest arrival of the next byte change at that input, including minimum source byte-hold and minimum next-byte data delay.
- `T`: actual bridge period; `S`, `H` and `U_early`, `U_late`: destination setup/hold and the relevant clock/arrival uncertainty allowances.

Under the qualified digital sequence above, the relevant capture is three bridge periods after that effective sample. Necessary data-stability conditions are:

```text
A_max + S + U_early <= E_min + 3*T
N_min             >= E_max + 3*T + H + U_late
```

These inequalities express a review obligation; no numerical physical bound has been assigned. A three-stage synchronizer alone does not give a deterministic upper bound on metastability resolution. The effective-sample bound therefore needs an explicit reliability assumption and physical synchronizer review. Both done-high and done-low durations must permit observation, and input pin setup/hold, select/reset sequencing and bidirectional return/OE timing remain separate requirements. Average bus throughput does not provide those minimum pulse widths or byte spacing.

The next constraint decision requires an actual host pulse/byte-hold specification or measurements, plus physical data/control delays and uncertainties. Increasing the supervisor CPU clock changes none of this bridge-domain protocol. Keep the strict reference and all ordinary paths; do not adopt a blanket SPI false path, guessed multicycle or a minimum route delay based only on the current hold report.

Evidence: `spi-capture-v12-results.json`, `spi-control-delay-results.json` and `spi-control-delay-setup-attempt.json`; raw `build/diagnostic-map-v12-retrieved/spi-capture-review` and `build/bridge-spi-control-delay`. The mapped archive SHA256 is `43a24643da5bd47bbe74e765e1859e4023f54be725e111d284a3bce554f8f2d0`. No fit, assembly, deployment or timer restart occurred.
