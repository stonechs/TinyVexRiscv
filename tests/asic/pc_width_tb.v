`timescale 1ns/1ps
// A synthetic instruction bus exercises the entire PC even on an 8 KiB board.
// Check full RV32 writeback independently of the truncated next fetch address.
module pc_width_tb #(parameter integer PC_WIDTH = 13, parameter FIXED_MEM = 0);
  GSR GSR(1'b1);
  reg clk=0, reset=1, ready=1, response=0;
  reg [31:0] inst;
  wire valid;
  wire [31:0] pc;
  localparam [31:0] MASK = (32'hffffffff >> (32-PC_WIDTH)) & 32'hfffffffc;
  reg [31:0] next_pc=0, result, imm, delta, instruction;
  reg [4:0] rd=0;
  integer sent=0, writes=0, retries=0, n;

  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(ready), .iBus_cmd_valid(valid), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(response), .iBus_rsp_payload_inst(inst), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'b0));

  always #5 clk=~clk;
  always @(negedge clk) if (!reset) begin
    response <= valid && ready;
    if (dut.lastStageRegFileWrite_valid) begin
      if (rd == 0 || dut.lastStageRegFileWrite_payload_address !== rd ||
          dut.lastStageRegFileWrite_payload_data !== result)
        $fatal(1,"PC%0d instruction %0d expected x%0d=%h got x%0d=%h",PC_WIDTH,sent,rd,
               result,dut.lastStageRegFileWrite_payload_address,dut.lastStageRegFileWrite_payload_data);
      rd=0;
      writes=writes+1;
    end
    if (valid) begin
      if (pc !== next_pc) $fatal(1,"PC%0d fetch %0d got %h expected %h",PC_WIDTH,sent,pc,next_pc);
      if (!ready) begin
        ready <= 1;
        retries=retries+1;
      end else begin
        if (rd != 0) $fatal(1,"missing write at %0d",sent);
        if (sent == 6*40) begin
          if (writes!=200 || retries!=(FIXED_MEM ? 0 : 120)) $fatal(1,"missing write or retry coverage");
          $display("PASS PC%0d instructions=%0d writes=%0d retries=%0d",PC_WIDTH,sent,writes,retries);
          $finish;
        end
        n=sent/6;
        // One-hot and one-cold U immediates cover every bit from 12 to 31.
        imm=32'h1000 << (n%20);
        if (n>=20) imm=(~imm) & 32'hfffff000;
        next_pc=(pc+4) & MASK;
        case (sent%6)
          0: begin // LUI x1
            instruction={imm[31:12],5'd1,7'h37};
            result=imm;
          end
          1: begin // AUIPC x2
            instruction={imm[31:12],5'd2,7'h17};
            result=imm+pc;
          end
          2: begin // JALR x3,-4(x1), reaching the last word on narrow PCs
            instruction={12'hffc,5'd1,3'b000,5'd3,7'h67};
            result=pc+4;
            next_pc=(imm-4) & MASK;
          end
          3: begin // AUIPC at the redirected address, then sequential wrap
            instruction={imm[31:12],5'd2,7'h17};
            result=pc+imm;
          end
          4: begin // BEQ x0,x0 with positive and negative displacements
            delta=32'd4 << (n%10);
            if (n[0]) delta=-delta;
            instruction={delta[12],delta[10:5],13'b0,delta[4:1],delta[11],7'h63};
            next_pc=(pc+delta) & MASK;
          end
          5: begin // JAL x4 with all upper offset bits and sign extension
            delta=32'd4 << (n%18);
            if (n>=18) delta=-delta;
            instruction={delta[20],delta[10:1],delta[11],delta[19:12],5'd4,7'h6f};
            result=pc+4;
            next_pc=(pc+delta) & MASK;
          end
        endcase
        rd=(sent%6==4) ? 0 : instruction[11:7];
        inst <= instruction;
        if (instruction[6]) ready <= FIXED_MEM;
        sent=sent+1;
      end
    end
  end

  initial begin
    if ($bits(dut.FazyFetch_base) != PC_WIDTH) $fatal(1,"wrong RTL width");
    repeat (4) @(negedge clk);
    #1 reset=0;
    repeat (2000) @(negedge clk);
    $fatal(1,"PC%0d timeout after %0d instructions",PC_WIDTH,sent);
  end
endmodule
