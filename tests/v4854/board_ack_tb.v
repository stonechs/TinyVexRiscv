
`timescale 1ns/1ps
module tb;
parameter BOUNDS=0;
reg clk=0, rst=1, hold_soc=0, valid=0, wr=0, rd=0, capture=0;
reg [32:0] token=0;
always #5 clk=~clk;
wire [31:0] a0,a1,d0,d1,ret0,ret1;
wire [3:0] sel0,sel1;
wire we0,we1,cyc0,cyc1,ack0,ack1,err0,err1;
wire toggle0,toggle1,complete0,complete1,busy0,busy1;
wire ae0,ae1,be0,be1,ov0,ov1,done0,done1;
reg [31:0] ram0=0,ram1=0;
function [31:0] memword(input [31:0] a);
  memword = 32'h91e10da5 ^ (a * 32'h10204081);
endfunction
always @(posedge clk) begin
  if(cyc0 && hold_soc && a0[1:0]==0 && (!BOUNDS || a0<12288)) ram0<=memword(a0);
  if(cyc1 && hold_soc && a1[1:0]==0 && (!BOUNDS || a1<12288)) ram1<=memword(a1);
end
ack_old #(.CHECK_BOUNDS(BOUNDS)) oldack(clk,rst,hold_soc,cyc0,a0,ack0,err0);
ack_new #(.CHECK_BOUNDS(BOUNDS)) newack(clk,rst,hold_soc,cyc1,a1,ack1,err1);
jtag_user1_word_loader_ram #(.MEM_BYTES(12292),.WORD_ADDR_WIDTH(12),.BUFFER_READ_DATA(0),.BOUNDS_CHECK(BOUNDS),.CHECK_ALIGNMENT(1),.DEFER_READ_ADDRESS_INCREMENT(1))
 oldram(clk,rst,capture,token,valid,wr,rd,a0,d0,sel0,we0,cyc0,ram0,ack0,err0,ret0,toggle0,complete0,busy0,ae0,be0,ov0,done0);
jtag_user1_word_loader_ram #(.MEM_BYTES(12292),.WORD_ADDR_WIDTH(12),.BUFFER_READ_DATA(0),.BOUNDS_CHECK(BOUNDS),.CHECK_ALIGNMENT(1),.DEFER_READ_ADDRESS_INCREMENT(1))
 newram(clk,rst,capture,token,valid,wr,rd,a1,d1,sel1,we1,cyc1,ram1,ack1,err1,ret1,toggle1,complete1,busy1,ae1,be1,ov1,done1);
reg last_toggle=0;
integer n=0, reads=0, writes=0, errors=0, seed=7844, i;
initial begin
  repeat(3) @(negedge clk);
  rst=0;
  for(i=0;i<20000;i=i+1) begin
    @(negedge clk);
    // The real bridge holds service ownership stable throughout a bus transaction.
    if(!newram.wb_cycle_pending) hold_soc=($random(seed)&7)!=0;
    valid=($random(seed)&3)==0;
    capture=!busy1 && (($random(seed)&7)==0);
    wr=($random(seed)&1)!=0;
    rd=!wr;
    case($random(seed)&7)
      0: token={1'b1,8'h01,24'h000003};
      1: token={1'b1,8'h01,24'h004000};
      2: token={1'b1,8'h01,24'h002ffc};
      3: token={1'b1,8'h01,24'h002000};
      4,5: token={1'b1,8'h03,24'h0};
      default: token={1'b0,32'h12345678 ^ $random(seed)};
    endcase
    @(posedge clk); #1;
    if ({a0,d0,sel0,we0,cyc0,toggle0,busy0,ae0,be0,ov0,done0,oldram.read_address_increment_pending,oldram.address_valid,oldram.wb_cycle_pending}
      !== {a1,d1,sel1,we1,cyc1,toggle1,busy1,ae1,be1,ov1,done1,newram.read_address_increment_pending,newram.address_valid,newram.wb_cycle_pending})
      $fatal(1,"control mismatch at %d old=%h new=%h",i,a0,a1);
    if (complete0 !== complete1) begin
      // ACK may differ before the pending flag. Completion must remain equal.
      $fatal(1,"completion mismatch at %d",i);
    end
    if (toggle0 != last_toggle) begin
      reads=reads+1;
      if(ret0 !== ret1) $fatal(1,"read mismatch at %d",i);
    end
    last_toggle=toggle0;
    writes=writes+done0; errors=errors+ae0+be0+ov0; n=n+1;
  end
  if(reads<100 || writes<100 || errors<100) $fatal(1,"insufficient coverage");
  $display("PASS actual ACK bounds=%d cycles=%d reads=%d writes=%d errors=%d",BOUNDS,n,reads,writes,errors);
  $finish;
end

endmodule
