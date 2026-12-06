# Debug-only SDC for ENABLE_JTAG_DEBUG=1 Virtual JTAG builds (KB-246).
# Not included in release ap_core.qsf so production builds emit zero KB-027 ignored-filter warnings.
# When running a debug JTAG fit, include this file alongside core_constraints.sdc.

if {[get_collection_size [get_clocks -nowarn {altera_reserved_tck}]] > 0} {
    set_clock_groups -asynchronous \
        -group [get_clocks {altera_reserved_tck}] \
        -group [get_clocks {ic|mp1|*|outclk[2]}]
}
