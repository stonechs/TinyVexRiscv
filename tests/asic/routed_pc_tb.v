`timescale 1ns/1ps
// Emulate only the synchronous instruction RAM output. Observe its actual
// address/enable and the falling-edge writes of the unforced SDPB pair.
module routed_pc_tb #(parameter integer PC_WIDTH = 13);
  // The 8 KiB RAM aliases the last PC word at 8188. The link keeps
  // the full RV32 sum of that word address and four.
  localparam [31:0] WRAP_LINK = 32'd1 << PC_WIDTH;
  murax_tangnano4k_jtag dut(.clk27M(1'b0), .reset_n(1'b1),
    .tck_pad_i(1'b0), .tms_pad_i(1'b0), .tdi_pad_i(1'b0));
  reg clk = 0, reset = 1;
  reg [31:0] inst = 0;
  wire fetch = dut.\murax/system_instructionRam/ram_ram_0 .CE;
  wire [12:0] pc = {dut.\murax/system_instructionRam/ram_ram_0 .AD[13:3],2'b0};
  wire [31:0] wb = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .DI;
  wire write = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .CEA;
  wire [4:0] rd = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .ADA[9:5];
  integer writes = 0;
  always @(negedge clk) if (!reset && fetch) begin
    case (pc)
      0:  inst <= 32'h02f06293; // ori x5,x0,47
      4:  inst <= 32'h001282e7; // jalr x5,1(x5), link = 8, target = 48
      48: inst <= 32'h00128313; // addi x6,x5,1
      // All five shared offset bits are set. Check that neither link
      // leaks them, including the carry at the last PC word.
      52:   inst <= 32'hfc9ff3ef; // jal x7,-56
      8188: inst <= 32'hfc000467; // jalr x8,-64(x0)
      8128: inst <= 32'hfc0000e3; // beq x0,x0,-64
      8064: inst <= 32'h060004b3; // reserved odd funct7, no write
      8068: inst <= 32'hfc000493; // addi x9,x0,-64
      8072: inst <= 32'h0000006f; // jal x0,0
      default: inst <= 32'hfff00513; // wrong path
    endcase
  end
  always @(negedge clk) if (!reset && write) begin
    case (writes)
      0: if (rd !== 5 || wb !== 47) $fatal(1,"bad base x%0d=%h",rd,wb);
      1: if (rd !== 5 || wb !== 8) $fatal(1,"bad link x%0d=%h",rd,wb);
      2: if (rd !== 6 || wb !== 9) $fatal(1,"bad target x%0d=%h",rd,wb);
      3: if (rd !== 7 || wb !== 56) $fatal(1,"bad JAL link x%0d=%h",rd,wb);
      4: if (rd !== 8 || wb !== WRAP_LINK) $fatal(1,"bad wrap link x%0d=%h",rd,wb);
      5: if (rd !== 9 || wb !== 32'hffffffc0) $fatal(1,"bad immediate x%0d=%h",rd,wb);
      default: $fatal(1,"unexpected write x%0d=%h",rd,wb);
    endcase
    writes = writes + 1;
  end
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
    #200;
    repeat (3) begin #20 clk = 1; #20 clk = 0; end
    #10 reset = 0;
    repeat (32) begin #20 clk = 1; #20 clk = 0; end
    #10;
    if (writes != 6) $fatal(1,"incomplete writes=%0d pc=%h",writes,pc);
    $display("PASS post-route JALR alias, negative redirects and link writes=%0d",writes);
    $finish;
  end
endmodule
