`timescale 1ns/1ps
module serial_interlock_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, valid=0, response=0, cmd_ready=0;
  reg [31:0] insn=32'h13;
  integer delay_count=0, cmd_delay=3, loads=0, stores=0, bubbles=0, retired=0;
  always #5 clk=~clk;
`ifdef ATTO_SERIAL
  reg expected_ex=0, expected_mem=0;
  integer cycles=0, issued=0, last_issue=0, ex_wait=0, mem_wait=0;
  // This stream has no redirects. Every accepted Decode must run in EX
  // next cycle, then in MEM, with no overlap even for independent insns.
  always @(posedge clk) if (!reset) begin
    if ({dut.execute_arbitration_isValid,dut.memory_arbitration_isValid}
        !== {expected_ex,expected_mem})
      $fatal(1,"stage occupancy mismatch at cycle %0d",cycles);
    expected_ex <= (dut.execute_arbitration_isValid && dut.execute_arbitration_isStuck)
                || (valid && !dut.decode_arbitration_isStuck);
    expected_mem <= (dut.memory_arbitration_isValid && dut.memory_arbitration_isStuck)
                 || (dut.execute_arbitration_isValid && !dut.execute_arbitration_isStuck);
    if (dut.execute_arbitration_isValid && dut.execute_arbitration_isStuck)
      ex_wait <= ex_wait+1;
    if (dut.memory_arbitration_isValid && dut.memory_arbitration_isStuck)
      mem_wait <= mem_wait+1;
    if (valid && !dut.decode_arbitration_isStuck) begin
      if (issued > 0 && !dut.memory_arbitration_isFiring)
        $fatal(1,"successor issued before or after retirement");
      if (issued > 0 && issued < 5 && cycles-last_issue != 2)
        $fatal(1,"expected two-cycle spacing, got %0d",cycles-last_issue);
      issued <= issued+1;
      last_issue <= cycles;
    end
    cycles <= cycles+1;
  end
`endif
`ifdef ATTO_ZERO_PRELOAD
  reg [53:0] previous_product;
  always @(posedge clk) if (!reset && (!dut.execute_arbitration_isValid || dut.execute_arbitration_isStuck)) begin
    if (dut.execute_FazyMul_unit.upper.CE !== 1'b0) $fatal(1,"DSP updated on idle or stall");
    previous_product = dut.execute_FazyMul_unit.upper_DOUT;
    #1;
    if (dut.execute_FazyMul_unit.upper_DOUT !== previous_product) $fatal(1,"DSP lost held result");
  end
`endif
  VexRiscv dut(
`ifdef ATTO_SHARED_LOAD
    .loadPending(response || delay_count != 0),
`endif
`ifdef FAZY_IRQ
    .areaInterrupt(1'b0),
`endif
    .io_mainClk(clk),.resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset),.debug_bus_cmd_valid(1'b0),
    .dBus_cmd_ready(cmd_ready),.dBus_rsp_ready(response),
    .dBus_rsp_error(1'b0),.dBus_rsp_data(32'h81ab3456));
  always @(posedge clk) begin
    response <= 0;
    if (!reset && dut.dBus_cmd_valid && !cmd_ready) begin
      if (cmd_delay == 0) cmd_ready <= 1;
      else cmd_delay <= cmd_delay-1;
    end
    if (dut.dBus_cmd_valid && cmd_ready) begin
      cmd_ready <= 0;
      cmd_delay <= 3;
    end
    if (delay_count != 0) begin
      delay_count <= delay_count-1;
      if (delay_count == 1) response <= 1;
    end
    if (!reset) begin
      if (dut.serialStall && dut.memory_arbitration_isValid)
        $fatal(1,"EX and MEM simultaneously valid");
      if (dut.serialStall && !dut.execute_arbitration_isStuck) begin
        if (!dut.decode_arbitration_isStuck && dut.decode_arbitration_isValid)
          $fatal(1,"Decode advanced while EX occupied");
        bubbles <= bubbles+1;
      end
      if (dut.memory_arbitration_isFiring) retired <= retired+1;
      if (dut.dBus_cmd_valid && cmd_ready) begin
        if (dut.dBus_cmd_payload_wr) begin
          stores <= stores+1;
          if (dut.dBus_cmd_payload_data !== 32'h81ab3456)
            $fatal(1,"store after load has stale data");
        end else begin
          loads <= loads+1;
          delay_count <= 5;
        end
      end
    end
  end
  task send(input [31:0] instruction);
    begin
`ifdef ATTO_HELD_IRAM
      // Mirror SP read enable. Writeback still sees the old DO at this edge.
      do @(negedge clk); while (!dut.iBus_cmd_valid);
      insn<=instruction; valid<=1;
`else
      @(negedge clk); insn=instruction; valid=1;
`endif
      do @(posedge clk); while (dut.decode_arbitration_isStuck);
    end
  endtask
  initial begin
    force dut.decode_INSTRUCTION=insn;
    force dut.decode_arbitration_isValid=valid;
    repeat(4) @(negedge clk);
    reset=0;
    send(32'h00700093); // addi x1,x0,7
    send(32'h00108133); // add x2,x1,x1
    send(32'h00110193); // addi x3,x2,1
    send(32'h00400213); // addi x4,x0,4, independent
    send(32'h00022283); // lw x5,0(x4), delayed command and response
    send(32'h00502023); // sw x5,0(x0)
    send(32'h00528333); // add x6,x5,x5
    @(negedge clk); valid=0;
    repeat(15) @(negedge clk);
`ifdef ATTO_SERIAL
    if (issued != 7 || bubbles != 7 || ex_wait == 0 || mem_wait == 0)
      $fatal(1,"schedule coverage issued=%0d EX wait=%0d MEM wait=%0d",issued,ex_wait,mem_wait);
    $display("PASS two-cycle spacing, EX wait=%0d MEM wait=%0d",ex_wait,mem_wait);
`endif
    if (dut.RegFilePlugin_regFile[1] !== 7 ||
        dut.RegFilePlugin_regFile[2] !== 14 ||
        dut.RegFilePlugin_regFile[3] !== 15 ||
        dut.RegFilePlugin_regFile[4] !== 4 ||
        dut.RegFilePlugin_regFile[5] !== 32'h81ab3456 ||
        dut.RegFilePlugin_regFile[6] !== 32'h035668ac ||
        loads != 1 || stores != 1 || retired != 7)
      $fatal(1,"RF or transaction mismatch loads=%0d stores=%0d retired=%0d x6=%h",
        loads,stores,retired,dut.RegFilePlugin_regFile[6]);
    $display("PASS serial interlock bubbles=%0d retired=%0d loads=%0d stores=%0d",
      bubbles,retired,loads,stores);
    $finish;
  end
  initial begin #5000; $fatal(1,"serial interlock timeout"); end
endmodule
