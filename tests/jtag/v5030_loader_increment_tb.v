`timescale 1ns/1ps

// The board loader accepts an ACK one clock after each request. Exercise
// both increment points and verify wrap versus rejection at the last word.
module loader_increment_case #(
  parameter DEFER = 0, BOUNDS = 0, WIDTH = 12
)(output reg done);
  localparam WORDS = 1 << WIDTH;
  reg clk = 0, rst = 1, capture = 0, valid = 0, ack = 0, writing = 1;
  reg [32:0] token = 0;
  wire [31:0] address;
  wire cycle, address_error;
  integer i, pass;
  always #5 clk = ~clk;

  jtag_user1_word_loader_ram #(.MEM_BYTES(WORDS * 4), .WORD_ADDR_WIDTH(WIDTH),
    .DEFER_READ_ADDRESS_INCREMENT(DEFER), .BOUNDS_CHECK(BOUNDS)) dut(
    .i_clk(clk), .i_rst(rst), .i_read_capture(capture), .i_token(token),
    .i_token_valid(valid), .i_write_mode(writing), .i_read_mode(!writing),
    .i_wb_ack(ack), .i_wb_error(1'b0), .i_wb_rdt(32'd0),
    .o_wb_adr(address), .o_wb_cyc(cycle), .o_address_error_set(address_error));

  initial begin
    done = 0;
    @(negedge clk);
    rst = 0;
    for (pass = 0; pass < 2; pass = pass + 1) begin
      writing = (pass == 0);
      token = {1'b1, 8'h01, 24'd0};
      valid = 1;
      @(negedge clk);
      token = 0;
      for (i = 0; i < WORDS; i = i + 1) begin
        valid = 1;
        #1;
        if (address !== (i << 2) || cycle !== 1'b1)
          $fatal(1, "request width=%d defer=%b bounds=%b word=%d addr=%h", WIDTH, DEFER, BOUNDS, i, address);
        @(negedge clk);
        valid = 0;
        ack = 1;
        @(negedge clk);
        ack = 0;
        if (DEFER && !writing) begin
          if (address !== (i << 2)) $fatal(1, "early read increment");
          capture = 1;
          @(negedge clk);
          capture = 0;
        end
        if (address !== (((i + 1) % WORDS) << 2)) $fatal(1, "increment at %d", i);
      end
      if (BOUNDS) begin
        valid = 1;
        @(negedge clk);
        if (cycle !== 1'b0 || address_error !== 1'b1) $fatal(1, "expected bounds rejection");
        valid = 0;
      end
    end
    done = 1;
  end
endmodule

module loader_increment_tb;
  wire [3:0] done;
  loader_increment_case #(0, 0) immediate_wrap(done[0]);
  loader_increment_case #(1, 0) deferred_wrap(done[1]);
  loader_increment_case #(0, 1) immediate_bounds(done[2]);
  loader_increment_case #(1, 1) deferred_bounds(done[3]);
  initial begin
    wait (&done);
    $display("PASS JTAG loader 32768 increments across ACK, Capture, wrap and bounds");
    $finish;
  end
  initial #1100000 $fatal(1, "loader timeout");
endmodule
