# Debug-only SDC for ENABLE_JTAG_DEBUG=1 Virtual JTAG builds (KB-246).
# Not included in release ap_core.qsf so production builds emit zero KB-027 ignored-filter warnings.

if {[get_collection_size [get_clocks -nowarn {altera_reserved_tck}]] > 0} {
    set_clock_groups -asynchronous \
        -group [get_clocks {altera_reserved_tck}] \
        -group [get_clocks {ic|mp1|altera_pll_i|general[2].gpll~PLL_OUTPUT_COUNTER|divclk}]
}
