`timescale 1ns/1ps
// Use real register reads/writes and loads, injecting only Decode.
module serial_mul_tb #(parameter FIXED_MEM = 0);
  GSR GSR(1'b1);
  reg clk = 0, reset = 1;
  localparam [31:0] NOP = 32'h00000013;
  reg [31:0] insn = NOP, x, y, response;
  reg [31:0] issued_insn;
  integer wait_left = 0, steps = 0, products = 0, pairs = 0;
  integer mul_cycles = 0;
  integer right_mul_feedback = 0, right_shift_feedback = 0;
  integer shift_steps = 0, shift_cycles = 0, shifts = 0;
  wire shift_op = issued_insn[13:12] == 2'b01 &&
      (issued_insn[6:0] == 7'h13 ||
       (issued_insn[6:0] == 7'h33 && !issued_insn[25]));
  integer short_mul = 0, medium_mul = 0, full_mul = 0, high_mul = 0;
  integer issued = 0, writes = 0;
  reg [36:0] expected [0:4095];
  reg [31:0] edges [0:7];
  integer i, j, seed = 602;
  always #5 clk = ~clk;
  reg [31:0] held = 32'h13;
  // Model the board IRAM: ready is tied high and both outputs are
  // captured on the falling edge of an accepted fetch.
  reg fetch_valid = 0;
  always @(negedge clk or posedge reset) begin
    if (reset) fetch_valid <= 0;
    else fetch_valid <= dut.iBus_cmd_valid;
  end
  always @(negedge clk) if (!reset && dut.iBus_cmd_valid) held <= insn;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1), .iBus_rsp_payload_inst(held), .iBus_rsp_valid(fetch_valid), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(wait_left == 1),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(response));

  // A high product reaches every count, including zero and the final
  // drain at 31. Check the encoded state as well as architectural results.
  reg [31:0] counts_seen = 0;
  if (FIXED_MEM) begin : check_unified
    wire [5:0] state = dut.execute_FazyShift_state;
    always @(negedge clk) if (!reset) begin
      if (^state === 1'bx) $fatal(1,"undefined state");
      if (state[5]) counts_seen[state[4:0]] = 1;
      else if (state != 0 && state != 2 && state != 4)
        $fatal(1,"unexpected non-branch state %b",state);
      if (state == 2 && (!dut.iBus_cmd_valid || !dut.memory_arbitration_isFiring))
        $fatal(1,"MEM failed to retire and fetch");
    end
  end

  always @(posedge clk) if (!reset) begin
    // Right steps reuse the writeback data cone, never the RF write port.
    // A delayed load must have retired before these cycles can start.
    if (dut.execute_RUNNING && !dut.execute_DOUBLE) begin
      if (dut.memory_MEMORY_ENABLE !== 1'b0 ||
          dut.lastStageRegFileWrite_valid !== 1'b0 ||
          dut.lastStageRegFileWrite_payload_data !== dut.memory_REGFILE_WRITE_DATA)
        $fatal(1,"right feedback is not the unmodified accumulator");
      if (dut.execute_IS_MUL) right_mul_feedback = right_mul_feedback + 1;
      else right_shift_feedback = right_shift_feedback + 1;
    end
    if (dut.decode_arbitration_isFiring) issued_insn <= held;
    if (dut.dBus_cmd_valid) begin
      if (dut.dBus_cmd_payload_wr || wait_left > 1) $fatal(1,"bad bus command");
      response <= dut.dBus_cmd_payload_address[2] ? y : x;
      wait_left <= FIXED_MEM ? 1 : 3;
    end else if (wait_left != 0) wait_left <= wait_left - 1;
    // Derive the expected EX steps from the issued word and rs2,
    // independently of the shared multiplier/shift continuation signal.
    if (dut.execute_arbitration_isValid && shift_op &&
        !dut.execute_arbitration_isStuckByOthers) begin
      if (shift_steps == 0) begin
        shift_cycles = 1 + (issued_insn[5] ? dut.execute_RS2[4:0] : issued_insn[24:20]);
        if (shift_cycles > 17) shift_cycles = 34 - shift_cycles;
      end
      shift_steps = shift_steps + 1;
      if (dut.execute_arbitration_isFiring !== (shift_steps == shift_cycles))
        $fatal(1,"shift %h step=%0d expected=%0d",issued_insn,shift_steps,shift_cycles);
      if (shift_steps == shift_cycles) begin
        shifts = shifts + 1;
        shift_steps = 0;
      end
    end
    if (dut.execute_arbitration_isValid && dut.execute_IS_MUL &&
        !dut.execute_arbitration_isStuckByOthers) begin
      // Sample the operand only after a pending producer has written back.
      if (steps == 0) begin
        if (|dut.execute_INSTRUCTION[13:12]) mul_cycles = 33;
        else if (dut.execute_RS1 < 128) mul_cycles = 8;
        else if (dut.execute_RS1 < 32768) mul_cycles = 16;
        else mul_cycles = 32;
      end
      steps = steps + 1;
      // Derive the bit number independently of the RTL counter. High
      // products visit index zero on entry and again on the drain cycle.
      if (dut.execute_FazyShift_index !==
          (mul_cycles == 33 ? (steps - 1) % 32 :
           steps == 1 ? 31 : mul_cycles - steps))
        $fatal(1,"bad multiply index op=%h step=%0d index=%0d",
               dut.execute_INSTRUCTION,steps,dut.execute_FazyShift_index);
      if (dut.execute_FazyShift_drain !== (steps == 33))
        $fatal(1,"bad drain step=%0d",steps);
      if (dut.execute_MUL_SUB !==
          (steps == 32 && (^dut.execute_INSTRUCTION[13:12])))
        $fatal(1,"bad signed partial product op=%h step=%0d",
               dut.execute_INSTRUCTION,steps);
      if (dut.execute_arbitration_isFiring !== (steps == mul_cycles))
        $fatal(1,"bad multiply duration rs1=%h step=%0d expected=%0d",
               dut.execute_RS1,steps,mul_cycles);
      if (steps == mul_cycles) begin
        case (mul_cycles)
          8: short_mul = short_mul + 1;
          16: medium_mul = medium_mul + 1;
          32: full_mul = full_mul + 1;
          33: high_mul = high_mul + 1;
        endcase
        products = products + 1;
        steps = 0;
      end
    end
  end

  always @(negedge clk) if (!reset) begin
    if (dut.execute_FazyShift_running && dut.memory_arbitration_isValid !== 0)
      $fatal(1,"intermediate result entered MEM as valid");
    // Free-running count bits are only safe when serial EX owns the pipe.
    if (dut.execute_FazyShift_running && dut.execute_arbitration_isStuckByOthers !== 0)
      $fatal(1,"external stall during serial iteration");
    if (dut.execute_FazyShift_running && dut.execute_arbitration_isValid !== 1)
      $fatal(1,"serial iteration outside EX");
    // The RAM output must not change
    // the decoded instruction during EX or leak into the retiring opcode.
    if (dut.execute_arbitration_isValid && dut.execute_INSTRUCTION !== issued_insn)
      $fatal(1,"EX %h expected %h",dut.execute_INSTRUCTION,issued_insn);
    if (dut.memory_arbitration_isValid && dut.memory_INSTRUCTION !== issued_insn)
      $fatal(1,"MEM %h expected %h",dut.memory_INSTRUCTION,issued_insn);
    if (dut.lastStageRegFileWrite_valid) begin
      if (writes >= issued || {dut.lastStageRegFileWrite_payload_address,
          dut.lastStageRegFileWrite_payload_data} !== expected[writes])
        $fatal(1,"write %0d expected=%h rd=%0d data=%h",writes,expected[writes],
               dut.lastStageRegFileWrite_payload_address,dut.lastStageRegFileWrite_payload_data);
      writes = writes + 1;
    end
  end

  task send(input [31:0] op, input [31:0] result);
    begin
      insn = op;
      @(posedge clk);
      while (!dut.decode_arbitration_isFiring) @(posedge clk);
      if (op[11:7] != 0) begin
        expected[issued] = {op[11:7], result};
        issued = issued + 1;
      end
      #1;
    end
  endtask

  task check_pair(input [31:0] lhs, input [31:0] rhs);
    reg signed [63:0] sx, sy, ux, uy;
    begin
      x = lhs; y = rhs;
      sx = {{32{lhs[31]}},lhs}; sy = {{32{rhs[31]}},rhs};
      ux = {32'b0,lhs}; uy = {32'b0,rhs};
      send(32'h00002083, x);                 // lw x1,0(x0)
      send(32'h00402103, y);                 // lw x2,4(x0)
      // Alternate back-to-back products with ordinary users of the same
      // carry chain. A signed final subtract must not leak into ADD or SLT.
      send(32'h022081b3, ux * uy);           // mul x3,x1,x2
      if (pairs[0]) send(32'h40208233, x-y); // sub x4,x1,x2
      send(32'h022091b3, (sx * sy) >> 32);   // mulh
      if (pairs[0]) send(32'h00208233, x+y); // add x4,x1,x2
      send(32'h0220a1b3, (sx * uy) >> 32);   // mulhsu
      if (pairs[0]) send(32'h0020a233, sx < sy); // slt x4,x1,x2
      send(32'h0220b1b3, (ux * uy) >> 32);   // mulhu
      if (pairs[0]) send(32'h0020b233, ux < uy); // sltu x4,x1,x2
      pairs = pairs + 1;
    end
  endtask

  initial begin
    repeat (2) @(negedge clk);
    #1 reset = 0;
    edges[0]=0; edges[1]=1; edges[2]=2; edges[3]=32'hffffffff;
    edges[4]=32'h80000000; edges[5]=32'h7fffffff;
    edges[6]=32'h80000001; edges[7]=32'haaaaaaaa;
    for (i=0;i<8;i=i+1) for (j=0;j<8;j=j+1) check_pair(edges[i],edges[j]);
    // Cross both thresholds with delayed loads and all four operations.
    check_pair(127,32'h80000001);
    check_pair(128,32'hffffffff);
    check_pair(32767,32'h89abcdef);
    check_pair(32768,3);
    // Exercise every dynamic rs1 bit index in both scan directions.
    for (i=0;i<32;i=i+1) check_pair(32'h1 << i,32'h89abcdef);
    for (i=0;i<128;i=i+1) check_pair($random(seed),$random(seed));

    // The adder must see zero on B for both shift encodings. Keep the
    // upper bits of rs2 nonzero and check all 32 immediate/register amounts.
    for (i=0;i<32;i=i+1) begin
      x = 32'h89abcdef;
      y = 32'hffffffe0 | i;
      send(32'h00002083, x);
      send(32'h00402103, y);
      send(32'h002091b3, x << i);                    // sll x3,x1,x2
      send(32'h0000d193 | (i << 20), x >> i);        // srli x3,x1,i
      send(32'h4020d1b3, $signed(x) >>> i);          // sra x3,x1,x2
      send(32'h00009193 | (i << 20), x << i);        // slli x3,x1,i
      send(32'h0020d1b3, x >> i);                    // srl x3,x1,x2
      send(32'h4000d193 | (i << 20), $signed(x) >>> i); // srai x3,x1,i
      send(32'h00208233, x+y);                       // add x4,x1,x2
    end

    // Chain shifts and multiplies with rd aliasing each source. Discard x0.
    send(32'hffd00093,-3);  // addi x1,x0,-3
    send(32'h00500113,5);   // addi x2,x0,5
    send(32'h022080b3,-15); // mul x1,x1,x2
    send(32'h00109093,-30); // slli x1,x1,1
    send(32'h02208133,-150);// mul x2,x1,x2
    send(32'h40115113,-75); // srai x2,x2,1
    send(32'h02208033,0);   // mul x0,x1,x2
    send(32'h022101b3,5625);// mul x3,x2,x2
    send(32'h00118213,5626);// addi x4,x3,1
    // Alternate the saved right-shift fill bit and signed/unsigned load
    // controls. The first shift after a delayed load must start from rs1.
    x = 32'h8081feff;
    send(32'h00002083,x);            // lw x1,0(x0)
    send(32'h41f0d193,32'hffffffff); // srai x3,x1,31
    send(32'h00000203,32'hffffffff); // lb x4,0(x0)
    send(32'h01f0d193,1);            // srli x3,x1,31
    send(32'h00104203,32'hfe);       // lbu x4,1(x0)
    send(32'h4010d193,32'hc040ff7f); // srai x3,x1,1
    send(32'h00201203,32'hffff8081); // lh x4,2(x0)
    send(32'h0010d193,32'h4040ff7f); // srli x3,x1,1
    send(32'h00205203,32'h8081);     // lhu x4,2(x0)
    // Bit 25 is an immediate bit for SLTI and SLTIU.
    send(32'h02002193,1);            // slti x3,x0,32
    send(32'h02003193,1);            // sltiu x3,x0,32
    // An odd OP funct7 is classified on issue. All 508 encodings
    // outside Zmmul must leave rd untouched, including DIV and REM.
    for (i=1;i<128;i=i+2) for (j=0;j<8;j=j+1) begin
      if (i!=1 || j>=4) begin
        insn = {i[6:0],5'd2,5'd1,j[2:0],5'd3,7'h33};
        @(posedge clk);
        while (!dut.decode_arbitration_isFiring) @(posedge clk);
        #1;
        if (dut.execute_IS_MUL !== 0 || dut.execute_REGFILE_WRITE_VALID !== 0)
          $fatal(1,"unexpected odd OP decode %h",insn);
      end
    end
    repeat (4) send(NOP,0);
    if (FIXED_MEM && !(&counts_seen)) $fatal(1,"missing serial states %h",~counts_seen);
    if (shifts != 6*32 + 6 || shift_steps != 0)
      $fatal(1,"incomplete shift duration checks=%0d",shifts);
    if (!right_mul_feedback || !right_shift_feedback)
      $fatal(1,"missing right feedback coverage");
    $display("Right feedback checks MULH=%0d shifts=%0d",right_mul_feedback,right_shift_feedback);
    $display("Shift duration checks=%0d",shifts);
    if (writes != issued || products != pairs*4+4 || steps != 0 ||
        !short_mul || !medium_mul || !full_mul || high_mul != pairs*3)
      $fatal(1,"incomplete writes=%0d issued=%0d products=%0d",writes,issued,products);
    $display("MUL cycles 8/16/32/33: %0d/%0d/%0d/%0d",short_mul,medium_mul,full_mul,high_mul);
    $display("PASS serial multiply pairs=%0d products=%0d writes=%0d",pairs,products,writes);
    $finish;
  end
  initial begin #1000000; $fatal(1,"timeout"); end
endmodule
