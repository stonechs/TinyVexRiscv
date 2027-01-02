// Shared zero-wait Harvard memory. Check actual qcore commands on each active edge.
module qbench;
 GSR GSR(.GSRI(1'b1));
 reg clk=0,reset=1,ir=0,dr=0;
 reg [31:0] ins=0,rd=0;
 wire [31:0] ia[0:3],da[0:3],wd[0:3];
 wire [3:0] mask[0:3];
 wire iv[0:3],dv[0:3],we[0:3];
 reg [7:0] i0[0:2047],i1[0:2047],i2[0:2047],i3[0:2047];
 reg [7:0] d0[0:1023],d1[0:1023],d2[0:1023],d3[0:1023];
 reg [31:0] count=0;
 wire [10:0] hi=ia[0][12:2],lo=hi+ia[0][1];
 wire [9:0] index=da[0][11:2];
 wire [31:0] status={d3[0],d2[0],d1[0],d0[0]};
 wire [31:0] result={d3[1],d2[1],d1[1],d0[1]};
 wire [31:0] detail={d3[2],d2[2],d1[2],d0[2]};
 integer expected;
 initial begin
  if(!$value$plusargs("EXPECT=%d",expected)) $fatal;
  $readmemh("i0.hex",i0); $readmemh("i1.hex",i1); $readmemh("i2.hex",i2); $readmemh("i3.hex",i3);
  $readmemh("d0.hex",d0); $readmemh("d1.hex",d1); $readmemh("d2.hex",d2); $readmemh("d3.hex",d3);
  #107 reset=0;
 end
 always #10 clk=~clk;
 always @(negedge clk) if (!reset) begin
   for(integer j=1;j<4;j=j+1)
     if(iv[j]!==iv[0] || (iv[0] && ia[j]!==ia[0])) $fatal(1,"fetch %d at %d: %x %x %b %b",j,count,ia[0],ia[j],iv[0],iv[j]);
   ir<=iv[0];
   if(iv[0]) ins<={i3[hi],i2[hi],i1[lo],i0[lo]};
 end
 always @(posedge clk) if (!reset) begin
   count<=count+1;
   if(count>1500000) $fatal(1,"timeout %h %h",status,ia[0]);
   for(integer j=1;j<4;j=j+1)
     if(dv[j]!==dv[0] || (dv[0] && (da[j]!==da[0] || mask[j]!==mask[0] || we[j]!==we[0] || (we[0] && wd[j]!==wd[0]))))
        $fatal(1,"data %d at %d: addr=%h/%h val=%b/%b wr=%b/%b mask=%h/%h payload=%h/%h",j,count,da[0],da[j],dv[0],dv[j],we[0],we[j],mask[0],mask[j],wd[0],wd[j]);
   dr<=dv[0] && !we[0];
   if (dv[0] && !we[0]) rd<=da[0][31]?count:{d3[index],d2[index],d1[index],d0[index]};
   if (dv[0] && we[0] && !da[0][31]) begin
     if(mask[0][0]) d0[index]<=wd[0][7:0];
     if(mask[0][1]) d1[index]<=wd[0][15:8];
     if(mask[0][2]) d2[index]<=wd[0][23:16];
     if(mask[0][3]) d3[index]<=wd[0][31:24];
   end
   if(|status[31:30]) begin
     if(status!==32'h80000000 || result!==expected || detail!==0)
        $fatal(1,"status=%h cycles=%d detail=%h",status,result,detail);
     $display("PASS A B C D qcore cycles=%d observed clocks=%d",result,count);
     $finish;
   end
 end
// INSTANCES
endmodule


// Only the 32-bit, read-mode-0, zero-initialized register file used by qcore.
module INV(input I,output O); assign O=~I; endmodule
module SDPB #(parameter BIT_WIDTH_0=32,BIT_WIDTH_1=32,READ_MODE=0,RESET_MODE="SYNC",BLK_SEL_0=0,BLK_SEL_1=0)
 (output reg [31:0] DO,input [31:0] DI,input [2:0] BLKSELA,BLKSELB,input [13:0] ADA,ADB,
 input CLKA,CLKB,CEA,CEB,OCE,RESETA,RESETB);
 reg [31:0] rf[0:31];
 initial begin
   if(BIT_WIDTH_0!=32 || BIT_WIDTH_1!=32 || READ_MODE!=0) $fatal;
   for(integer j=0;j<32;j=j+1)rf[j]=0;
 end
 always @(posedge CLKA)if(CEA)rf[ADA[9:5]]<=DI;
 always @(posedge CLKB)if(CEB)DO<=rf[ADB[9:5]];
endmodule
