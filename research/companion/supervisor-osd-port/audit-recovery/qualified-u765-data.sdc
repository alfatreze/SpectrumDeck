# Candidate-only integration fragment, not loaded by current source/QSF.
# Evidence: fitted-enabled-review.json + fitted-u765-cadence.json + actual
# u765-enable-proof/functional-results.json. Ordinary reset/other fanout remains.
# Same 112MHz launch/latch; source assignments and destination captures all CE;
# accepted CE events cannot be adjacent, including legal turbo transitions.
set qualified_u765_bytes [get_registers {ic|u765|i_bytes_to_read*}]
set qualified_u765_seek_data [get_pins {ic|u765|i_seek_pos*|d}]
if {[get_collection_size $qualified_u765_bytes] != 16 || [get_collection_size $qualified_u765_seek_data] != 32} {
    error "Requalify changed u765 data source/destination scope"
}
set_multicycle_path 2 -setup -from $qualified_u765_bytes -to $qualified_u765_seek_data
set_multicycle_path 1 -hold -from $qualified_u765_bytes -to $qualified_u765_seek_data
