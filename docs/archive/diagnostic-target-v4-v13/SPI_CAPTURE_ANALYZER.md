# SPI capture analyzer

15 October 2026. Offline analysis prepared for the measurement handoff in `DIAGNOSTIC_SPI_HOST_REQUIREMENTS.md`. No real Pocket trace has been supplied or analyzed. The included test evidence is synthetic.

## Input

Export a continuous digital snapshot CSV with these exact columns, in this order:

```csv
time_ns,spiss,spiclk,spimosi,spimiso
```

Time is a finite, nonnegative decimal number in **nanoseconds**, without unit suffixes. Signals must be0 or1. Each timestamp must appear once and timestamps must strictly increase; combine all channels into one snapshot when transitions share an acquisition timestamp. Each row supplies all signal levels. Do not discard short pulses or merge events merely to make the tool accept a trace.

The recording must start with select high, include complete selected transactions, and end after select returns high. A select transition simultaneous with a rising serial clock is rejected as ambiguous. Unknown digital states, truncated selected transactions and invalid timestamps are rejected.

Provide an acquisition metadata JSON file. Replace all placeholders with the actual capture details:

```json
{
  "pocket_model": "REPLACE",
  "os_version": "REPLACE",
  "core_bitstream_sha256": "REPLACE_WITH_64_HEXADECIMAL_DIGITS",
  "acquisition_method": "REPLACE_WITH_INSTRUMENT_AND_SETTINGS",
  "thresholds": "REPLACE_WITH_ACTUAL_CHANNEL_THRESHOLDS",
  "probe_loading": "REPLACE_WITH_PROBE_DETAILS",
  "timestamp_error_ns": "REPLACE_WITH_PER_EDGE_ERROR_BOUND",
  "host_receive_windows_ns": [
    {"start": "REPLACE", "end": "REPLACE"}
  ]
}
```

Windows are ordered, nonoverlapping, start-inclusive/end-exclusive intervals during which the host drives incoming address/write traffic. They must lie within the recording. Explicit ownership annotations are essential: the physical clock also carries FPGA-generated read responses. The analyzer does not detect electrical ownership, contention or OE overlap. Keep the annotation method and original capture with the metadata.

The supplied timestamp error is per edge; an interval's conservative timestamp-only reduction subtracts twice that error and clips at zero. Instrument bandwidth, omitted glitches, channel skew, threshold/probe effects and analog setup/hold interpretation remain separate review obligations. Do not use the adjusted value as a guaranteed hardware bound.

## Run

From the SpectrumDeck repository:

```sh
python3 tools/analyze_spi_capture.py trace.csv metadata.json --output observations.json
```

The output must not already exist. Preserve raw traces and input metadata; the report records their hashes and the analyzer hash. No SDC or fit-readiness decision is emitted.

## Interpretation

The report contains complete observed high/low clock intervals, adjacent rising-edge spacing, select-to-first-edge and last-edge-to-select intervals when the annotation includes those boundaries, and spacing between inferred fourth-edge byte publications. Byte phase is tracked from observed select assertion rather than restarted at each annotation window. Inferred publication spacing is a source-byte-hold proxy from digital edge timing, not an internal source-register or routing measurement.

Data stability is measured separately for both input lines around each host receive rising edge. If a data transition shares the edge timestamp, both observed setup and hold are zero. If no prior or following transition is captured within that selected host window, the interval is marked **censored**: it establishes an observed stable lower bound only, not an exact transition-to-clock margin. Censored and exact samples remain separate in the report.

No interval spans a transaction or ownership boundary. Partially observed pulses are excluded from complete pulse statistics; review sample counts and null values before interpreting a minimum. A valid report does not establish sufficient capture coverage or device reliability.

The evidence remains conditional on the recorded Pocket/OS/core and acquisition. Observed extrema do not guarantee other devices, conditions or future OS behavior. The analyzer cannot supply internal data/control delays, metastability reliability, receiver electrical requirements or manufacturer guarantees. Apply the two-sided capture review and remaining physical gates before any constraint decision.

## Verification performed

Seven synthetic test groups cover independent interval goldens and faster return-clock exclusion, byte-phase retention across a partial annotation window, simultaneous transitions, censored stability, fractional timestamps/error clipping, malformed metadata/timestamps/digital values/truncated transactions, and select/clock ambiguity. A CLI replay passes; a second attempt correctly refuses to overwrite the result.

Run the tests with:

```sh
python3 tests/test_spi_capture_analysis.py
```

Evidence: `research/companion/diagnostic-target/spi-capture-analysis-results.json`; raw `build/spi-capture-analysis-test`. These are software tests, not Pocket measurements. No FPGA, firmware, IP, frozen constraints, fit, deployment or timer changes occurred.
