# Structure-Aware Fuzzing (`tests/fuzz/`)

Structure-aware fuzzers for C binary parsers (`catalog_reader`, `controls_launch`, `native_ioctl_service`) and host pack/catalog decoders.

Rules:
- Mutate parsed header fields (bounds, `2^32` wrap-around checks like `offset + count * size <= limit`, edge lengths) and **repair CRCs** so inputs reach deep checks.
- Guard buffers with `PROT_NONE` reservations / AddressSanitizer and verify fuzzer efficacy against injected parser bugs.
