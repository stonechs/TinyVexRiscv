`timescale 1ns/1ps
// Drive conflicting CPU and loader addresses. Check the actual BSRAM
// pins as well as the bus, including the high bits outside the array.
module address_select_tb;
  GSR GSR(.GSRI(1'b1));
  reg hold;
  reg [31:0] pc, data, loader;
  wire [31:0] expected_i = hold ? loader : pc;
  wire [31:0] expected_d = hold ? loader : data;
  integer i, mode;
  MuraxJtag dut(.io_mainClk(1'b0), .io_asyncReset(1'b0),
    .io_loaderHold(hold), .io_loaderAdr(loader), .io_loaderCyc(1'b0),
    .io_loaderWe(1'b0), .io_loaderSel(4'hf), .io_loaderDat(32'b0),
    .io_jtag_tck(1'b0), .io_jtag_tdi(1'b0), .io_jtag_tms(1'b0),
    .io_gpioA_read(1'b0));
  initial begin
    force dut.system_cpu_iBus_cmd_payload_pc = pc;
    force dut.system_dataMaster_cmd_payload_address = data;
    for (i = 0; i < 4096; i = i + 1) begin
      loader = i << 2;
      pc = {18'b0, i[10:0], i[11], 2'b00};
      data = {18'h16968, i[9:0], i[11:10], i[1:0]};
      for (mode = 0; mode < 2; mode = mode + 1) begin
        hold = mode[0];
        #2;
        if (dut.system_instructionRam.ram_ram_0.AD[13:3] !== expected_i[12:2] ||
            dut.system_spRam.gowinSp16.AD[13:4] !== expected_d[11:2] ||
            dut.system_ramBus_cmd_payload_address !== expected_d)
          $fatal(1, "address mismatch hold=%b pc=%h data=%h loader=%h", hold, pc, data, loader);
      end
    end
    $display("PASS address selection checks=8192");
    $finish;
  end
endmodule
