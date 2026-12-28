`timescale 1ns/1ps
module shared_alu_tb;
  GSR GSR(1'b1);
  reg clk=0, sub=0, advance=1;
  reg [31:0] a,b,held;
  reg [32:0] reference;
  wire [32:0] live;
  wire [31:0] word;
  integer i,j,n=0,seed=4860;
  ExMulShift dut(.logicData(~b),.csrData(32'b0),.sum(a),.factor(32'd1),
    .rhs(b),.sub(sub),.live(live),.useLogic(1'b0),.slt(1'b0),.less(1'b0),
    .fill(1'b0),.sign(1'b0),.op(2'b0),.zeroShift(1'b0),.mul(1'b0),
    .shift(1'b0),.left(1'b0),.arithmetic(1'b0),.ordinaryReady(1'b1),
    .advance(advance),.writeData(word),.io_mainClk(clk),.resetCtrl_systemReset(1'b0));
  initial begin
    for(i=0;i<4096;i=i+1) begin
      a=$random(seed); b=$random(seed);
      case(i%16)
        0: a=0;
        1: b=0;
        2: b=a;
        3: b=~a;
        4: a=32'h80000000;
        5: b=32'hffffffff;
        6: a=32'h7fffffff;
      endcase
      for(j=0;j<4;j=j+1) begin
        sub=j[1]; advance=!j[0];
        reference=sub ? {a>=b,a-b} : {1'b0,a}+{1'b0,b};
        #2;
        if(live!==reference || (n && word!==held))
          $fatal(1,"EX a=%h b=%h sub=%b live=%h ref=%h",a,b,sub,live,reference);
        if(sub && ((!live[32] ^ (a[31]^b[31])) !== ($signed(a)<$signed(b))))
          $fatal(1,"signed less mismatch");
        if(advance) held=reference[31:0];
        clk=1; #2;
        if(word!==held) $fatal(1,"MEM n=%d got=%h held=%h",n,word,held);
        clk=0; #2; n=n+1;
        if(advance) b=~b;
      end
    end
    $display("PASS shared DSP ADD SUB comparison and hold checks=%0d",n);
    $finish;
  end
endmodule
