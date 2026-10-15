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
