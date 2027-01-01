// Let ABC map the mux functions. Forced vendor pairs may share LUT
// drivers, which nextpnr's wide-LUT packer requires to be exclusive.
(* techmap_celltype = "MUX2_LUT5 MUX2_LUT6 MUX2_LUT7 MUX2_LUT8" *)
module unmap_wide(input I0, I1, S0, output O);
    assign O = S0 ? I1 : I0;
endmodule
