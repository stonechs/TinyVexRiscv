// Functional test of the default Gowin post-route netlist, no SDF.
// Inject instructions and RF reads. Keep the actual stall logic, EX/MEM
// feedback and both the write data and enable of the physical RF.
`timescale 1ns/1ps
module routed_feedback_tb;
  murax_tangnano4k_jtag dut(.clk27M(1'b0), .reset_n(1'b1),
    .tck_pad_i(1'b0), .tms_pad_i(1'b0), .tdi_pad_i(1'b0));
  // Filler during reset and while Decode is held.
  localparam [31:0] NOP = 32'h00006013;
  reg clk = 0, reset = 1;
  reg [31:0] inst = NOP, a = 0, b = 0;
  wire [31:0] wb = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .DI;
  wire write = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .CEA;
  wire issue = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .CEB;
  wire [4:0] rd = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .ADA[9:5];
  integer seed = 606, k, checks = 0;
  reg signed [63:0] sx, sy;
  reg [63:0] ux, uy;

  function integer duration(input integer n);
    duration = 1 + (n > 16 ? 32-n : n);
  endfunction

  task pulse;
    begin #20; clk = 1; #20; clk = 0; #20; end
  endtask

  task check(input [31:0] op, input [31:0] expected, input integer cycles);
    integer j;
    begin
      if (issue !== 1) $fatal(1,"missing RF read enable before op=%h",op);
      inst = op;
      pulse();
      // IRAM holds the current op through its falling-edge write.
      for (j = 1; j <= cycles; j = j+1) begin
        if (write !== 0 || issue !== 0) $fatal(1,"RF active in EX op=%h step=%0d",op,j);
        pulse();
      end
      if (write !== 1 || rd !== 3 || wb !== expected)
        $fatal(1,"op=%h a=%h b=%h we=%b rd=%d result=%h expected=%h",op,a,b,write,rd,wb,expected);
      checks = checks+1;
      // Issue the next operation directly from this MEM cycle.
    end
  endtask

  // Bind the four physical DO ports. Gowin can route individual bits
  // (e.g. opcode[5]) under unrelated aliases such as APB PWRITE.
  wire [31:0] bank0 = {24'b0,inst[7:0]};
  wire [31:0] bank1 = {24'b0,inst[15:8]};
  wire [31:0] bank2 = {24'b0,inst[23:16]};
  wire [31:0] bank3 = {24'b0,inst[31:24]};
  initial begin
    force dut.sys_clk = clk;
    force dut.loader_status = 0;
    force dut.\murax/resetCtrl_systemReset = reset;
    force dut.\murax/system_instructionRam/ram_ram_0 .DO = bank0;
    force dut.\murax/system_instructionRam/ram_ram_1 .DO = bank1;
    force dut.\murax/system_instructionRam/ram_ram_2 .DO = bank2;
    force dut.\murax/system_instructionRam/ram_ram_3 .DO = bank3;
    force dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .DO = a;
    force dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s0 .DO = b;
    #200;
    repeat (3) pulse();
    reset = 0;
    repeat (4) pulse();
    if (issue !== 1) pulse();
    b = 32'h89abcdef;
    a = 0;     check(32'h022081b3,a*b,8);
    a = 127;   check(32'h022081b3,a*b,8);
    a = 128;   check(32'h022081b3,a*b,16);
    a = 32767; check(32'h022081b3,a*b,16);
    a = 32768; check(32'h022081b3,a*b,32);
    a = -1;    check(32'h022081b3,a*b,32);
    for (k = 0; k < 64; k = k+1) begin
      a = $random(seed);
      b = $random(seed);
      b[4:0] = k[4:0];
      sx = $signed(a); sy = $signed(b);
      ux = a; uy = b;
      check(32'h002081b3,a+b,1);
      check(32'h402081b3,a-b,1);
      check(32'h0020c1b3,a^b,1);
      check(32'h0020e1b3,a|b,1);
      check(32'h0020f1b3,a&b,1);
      check(32'h0020a1b3,sx<sy,1);
      check(32'h0020b1b3,a<b,1);
      check(32'h002091b3,a<<b[4:0],duration(b[4:0]));
      check(32'h00009193 | (k[4:0] << 20),a<<b[4:0],duration(k[4:0]));
      check(32'h0020d1b3,a>>b[4:0],duration(b[4:0]));
      check(32'h0000d193 | (k[4:0] << 20),a>>b[4:0],duration(k[4:0]));
      check(32'h4020d1b3,$signed(a)>>>b[4:0],duration(b[4:0]));
      check(32'h4000d193 | (k[4:0] << 20),$signed(a)>>>b[4:0],duration(k[4:0]));
      check(32'h022081b3,ux*uy,a < 128 ? 8 : a < 32768 ? 16 : 32);
      check(32'h022091b3,(sx*sy)>>32,33);
      check(32'h0220a1b3,(sx*uy)>>32,33);
      check(32'h0220b1b3,(ux*uy)>>32,33);
    end
    pulse();
    if (write !== 0) $fatal(1,"duplicate write");
    $display("PASS post-route feedback and RF write checks=%0d",checks);
    $finish;
  end
endmodule
