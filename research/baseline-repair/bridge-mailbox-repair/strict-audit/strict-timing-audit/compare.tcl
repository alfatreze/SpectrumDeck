package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set output "/tmp/spectrumdeck-bridge-repair-20261010.aBAr0R/attempt-3/build/strict-timing-audit"
foreach mode {baseline strict} {
    create_timing_netlist
    if {$mode eq "baseline"} { read_sdc } else { read_sdc "$output/strict-apf.sdc" }
    update_timing_netlist
    set dir "$output/$mode"
    file mkdir $dir
    report_clocks -file "$dir/clocks.rpt"
    report_sdc -file "$dir/constraints.rpt"
    check_timing -file "$dir/coverage.rpt"
    report_timing -setup -npaths 20 -detail full_path -file "$dir/setup.rpt"
    report_timing -hold -npaths 20 -detail full_path -file "$dir/hold.rpt"
    report_timing -recovery -npaths 20 -detail full_path -file "$dir/recovery.rpt"
    report_timing -removal -npaths 20 -detail full_path -file "$dir/removal.rpt"
    set scopes [list \
        [list cpu_from from {ic|cpu|*}] \
        [list cpu_to to {ic|cpu|*}] \
        [list tape_from from {ic|tape|*}] \
        [list turbosound_to to {ic|turbosound|*}] \
        [list saa1099_to to {ic|saa1099|*}]]
    foreach scope $scopes {
        lassign $scope label direction pattern
        set nodes [get_registers $pattern]
        set count [get_collection_size $nodes]
        puts "SPECTRUMDECK_SCOPE $mode $label $count"
        if {$count == 0} { error "Empty timing scope: $pattern" }
        report_timing -setup -$direction $nodes -npaths 10 -detail full_path -file "$dir/$label-setup.rpt"
        report_timing -hold -$direction $nodes -npaths 10 -detail full_path -file "$dir/$label-hold.rpt"
    }
    delete_timing_netlist
}
project_close
