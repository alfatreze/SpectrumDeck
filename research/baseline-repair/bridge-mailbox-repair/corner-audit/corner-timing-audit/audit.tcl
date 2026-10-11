package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist
read_sdc
foreach model {slow fast} {
    set_operating_conditions -model $model -temperature 0 -voltage 1100
    update_timing_netlist
    set dir "/tmp/spectrumdeck-bridge-repair-20261010.aBAr0R/attempt-3/build/corner-timing-audit/$model-1100mV-0C"
    file mkdir $dir
    foreach check {setup hold recovery removal} {
        report_timing -$check -npaths 20 -detail full_path -file "$dir/$check.rpt"
    }
    foreach box {command_box status_box} {
        set source [get_registers "ic|icb|transfer|$box|held_data*"]
        set target [get_registers "ic|icb|transfer|$box|dst_data*"]
        if {[get_collection_size $source] == 0 || [get_collection_size $target] == 0} {
            error "Missing mailbox endpoints: $box"
        }
        foreach check {setup hold} {
            report_timing -$check -from $source -to $target -npaths 10 -detail full_path -file "$dir/$box-$check.rpt"
        }
    }
    check_timing -file "$dir/coverage.rpt"
}
delete_timing_netlist
project_close
