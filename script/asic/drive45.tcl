set top $env(TOP)
puts "BEGIN $top"
read_liberty cells.lib
read_liberty dout.lib
read_verilog $top.v
link_design $top
source models.tcl

# IR launches/captures at falling edges, DR at rising edges.
# For a macro RF the read port launches and captures at rising edges
# while the write port captures at the falling edge.
proc timing {p} {
 global model models macro top
 create_clock -period $p -name sys [get_ports clk]
 set_clock_transition 0.05 [get_clocks sys]
 lassign [dict get $models $model] ir dr rf
 foreach kind {IR DR} delay [list $ir $dr] {
   set ins [get_ports -filter "direction == input" $kind*]
   set outs [get_ports -filter "direction == output" $kind*]
   set edge ""
   if {$kind == "IR"} {set edge "-clock_fall"}
   set_input_delay -clock sys {*}$edge -max 0.50 $ins
   set_input_delay -clock sys {*}$edge -min 0.0 $ins
   set_input_transition 0.05 $ins
   if {$top == "soc"} {
     set data [get_ports $kind*_DO_*]
   } elseif {$kind == "IR"} {
     set data [get_ports IR_iBus_rsp_payload_inst_*]
   } else {
     set data [get_ports DR_dBus_rsp_data_*]
   }
   if {![llength $data]} {error "missing RAM data pins"}
   set_input_delay -clock sys {*}$edge -max $delay $data
   set_output_delay -clock sys {*}$edge -max 0.2 $outs
   set_output_delay -clock sys {*}$edge -min 0.0 $outs
   set_load 5 $outs
 }
 if {$macro} {
   set q [get_ports RF_Q_*]
   set rd [get_ports RF_RD_*]
   set wr [get_ports RF_WR_*]
   if {[llength $q]!=64 || [llength $rd]<10 || [llength $wr]<37} {error "bad RF boundary"}
   set_input_delay -clock sys -max $rf $q
   set_input_delay -clock sys -min 0.0 $q
   set_input_transition 0.05 $q
   set_output_delay -clock sys -max 0.2 $rd
   set_output_delay -clock sys -min 0.0 $rd
   set_output_delay -clock sys -clock_fall -max 0.2 $wr
   set_output_delay -clock sys -clock_fall -min 0.0 $wr
   set_load 5 $rd
   set_load 5 $wr
 }
}
set model [lindex [dict keys $models] 0]
timing 40.0
set_false_path -from [get_ports -filter "direction == input" async*]
if {$top == "soc"} {set_false_path -to [get_ports -filter "direction == output" async*]}
check_setup -no_clock -multiple_clock -unconstrained_endpoints

proc slack_at {phase period} {
 timing $period
 report_checks -path_delay max -digits 6 -fields {slew capacitance} -no_line_splits > /tmp/check
 set fh [open /tmp/check r]
 set text [read $fh]
 close $fh
 set start [string first "Path Group: sys" $text]
 if {$start<0} {error "Missing synchronous timing group"}
 if {![regexp {([-0-9.]+) +slack} [string range $text $start end] -> slack]} {error "Missing setup path"}
 if {$period==40.0} {puts $text}
 puts "BRACKET $phase $period $slack"
 return $slack
}
proc check_phase {phase} {
 puts "SETUP $phase"
 set s [slack_at $phase 40.0]
 puts "HOLD $phase"
 report_checks -path_delay min -digits 5 -group_count 1 -no_line_splits
 # First try the half-cycle prediction, then require opposite slack signs.
 set p [expr {40.0-2.0*$s}]
 for {set i 0} {$i<4} {incr i} {
   set a [slack_at $phase [expr {$p-0.005}]]
   set b [slack_at $phase [expr {$p+0.005}]]
   if {$a<0 && $b>0} {
     puts "LIMIT $phase $p"
     return
   }
   set p [expr {$p-($a+$b)/2.0*($b-$a<0.0075?2.0:1.0)}]
 }
 error "Unbracketed setup frequency"
}
puts "REMOVAL"
report_check_types -removal -all_violators -format end -digits 5 -no_line_splits
source cuts.tcl
if {$macro} {
 timing 40.0
 puts "RF_READ"
 report_checks -path_delay max -from [get_ports RF_Q_*] -digits 6 -fields {slew capacitance} -no_line_splits
 puts "RF_ADDR"
 report_checks -path_delay max -to [get_ports RF_RD_ADDR_*] -digits 6 -fields {slew capacitance} -no_line_splits
 puts "RF_WRITE"
 report_checks -path_delay max -to [get_ports RF_WR_*] -digits 6 -fields {slew capacitance} -no_line_splits
 puts "RF_END"
}
foreach model [dict keys $models] {
 check_phase $model
}
puts "SLEW"
report_check_types -max_transition -all_violators -digits 5 -no_line_splits
puts "DONE $top"
