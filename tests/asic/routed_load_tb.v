`timescale 1ns/1ps
// Emulate only the synchronous instruction RAM output. Observe its actual
// address/enable and the falling-edge writes of the unforced SDPB pair.
module routed_load_tb;
  murax_tangnano4k_jtag dut(.clk27M(1'b0), .reset_n(1'b1),
    .tck_pad_i(1'b0), .tms_pad_i(1'b0), .tdi_pad_i(1'b0));
  reg clk = 0, reset = 1;
  reg [31:0] inst = 0;
  wire fetch = dut.\murax/system_instructionRam/ram_ram_0 .CE;
  wire [12:0] pc = {dut.\murax/system_instructionRam/ram_ram_0 .AD[13:3],2'b0};
  wire [31:0] wb = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .DI;
  wire write = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .CEA;
  wire [4:0] rd = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .ADA[9:5];
  reg [31:0] rom [0:63], expected [0:63];
  reg [4:0] dest [0:63];
  integer n=0, total=0, writes=0, i;
  task emit_write(input [31:0] op, input [31:0] value);
    begin
      rom[n]=op;
      dest[total]=op[11:7];
      expected[total]=value;
      total=total+1;
      n=n+1;
    end
  endtask
  task check_word(input [31:0] word);
    integer j;
    reg [7:0] b;
    reg [15:0] h;
    begin
      // Real SW and loads through the routed SP pair. A load to x0
      // must complete without a physical write to either RF copy.
      rom[n]=32'h00102023; n=n+1;
      rom[n]=32'h00002003; n=n+1;
      for (j=0;j<4;j=j+1) begin
        b=word>>(8*j);
        emit_write({10'b0,j[1:0],5'b0,3'b000,5'd3,7'h03},{{24{b[7]}},b});
        emit_write({10'b0,j[1:0],5'b0,3'b100,5'd7,7'h03},{24'b0,b});
      end
      for (j=0;j<2;j=j+1) begin
        h=word>>(16*j);
        emit_write({10'b0,j[0],1'b0,5'b0,3'b001,5'd11,7'h03},{{16{h[15]}},h});
        emit_write({10'b0,j[0],1'b0,5'b0,3'b101,5'd19,7'h03},{16'b0,h});
      end
      emit_write(32'h00002f83,word);
    end
  endtask
  always @(negedge clk) if (!reset && fetch) inst <= rom[pc[7:2]];
  always @(negedge clk) if (!reset && write) begin
    if (writes>=total || rd!==dest[writes] || wb!==expected[writes])
      $fatal(1,"write %0d x%0d=%h expected x%0d=%h",writes,rd,wb,dest[writes],expected[writes]);
    writes=writes+1;
  end
  // Bind the four physical DO ports. Gowin can route individual bits
  // (e.g. opcode[5]) under unrelated aliases such as APB PWRITE.
  wire [31:0] bank0 = {24'b0,inst[7:0]};
  wire [31:0] bank1 = {24'b0,inst[15:8]};
  wire [31:0] bank2 = {24'b0,inst[23:16]};
  wire [31:0] bank3 = {24'b0,inst[31:24]};
  initial begin
    for(i=0;i<64;i=i+1) rom[i]=32'h0000006f;
    emit_write(32'h807f00b7,32'h807f0000); // lui x1,0x807f0
    emit_write(32'h1fe08093,32'h807f01fe); // addi x1,x1,510
    check_word(32'h807f01fe);
    emit_write(32'hfff0c093,32'h7f80fe01); // xori x1,x1,-1
    check_word(32'h7f80fe01);
    // Check real byte enables and replicated write data on both SPs.
    // x1 = 0x7f80fe01. Read the entire word after each narrow store.
    rom[n]=32'h00002023; n=n+1; // sw x0,0(x0)
    for (i=0;i<4;i=i+1) begin
      rom[n]={7'b0,5'd1,5'b0,3'b000,3'b0,i[1:0],7'h23}; n=n+1;
      emit_write(32'h00002f83,32'h01010101 >> ((3-i)*8));
    end
    rom[n]=32'h00101023; n=n+1; // sh x1,0(x0)
    emit_write(32'h00002f83,32'h0101fe01);
    rom[n]=32'h00101123; n=n+1; // sh x1,2(x0)
    emit_write(32'h00002f83,32'hfe01fe01);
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
    repeat (150) begin #20 clk = 1; #20 clk = 0; end
    #10;
    if (writes!=total) $fatal(1,"incomplete writes=%0d expected=%0d",writes,total);
    $display("PASS post-route SB/SH/SW and LB/LBU/LH/LHU/LW lanes and x0 writes=%0d",writes);
    $finish;
  end
endmodule
