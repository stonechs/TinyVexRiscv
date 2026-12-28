`timescale 1ns/1ps
module rf_address_tb;
 GSR GSR(1'b1);
 reg clk=0, stalled=0;
 reg [31:0] dec=0, ex=0, selected;
 reg [5:0] want1,want2;
 integer op,rs1,rs2,stall,count=0;
 VexRiscv dut(.io_mainClk(clk),.resetCtrl_systemReset(1'b0),.resetCtrl_mainClkReset(1'b0),.debug_bus_cmd_valid(1'b0));
 function [4:0] first_address(input [31:0] i);
  begin
   case(i[6:0])
    7'h03,7'h13,7'h23,7'h33,7'h63: first_address=i[19:15];
    default: first_address=0;
   endcase
  end
 endfunction
 initial begin
  force dut.decode_INSTRUCTION=dec;
  force dut.execute_INSTRUCTION=ex;
  force dut.execute_arbitration_isStuck=stalled;
  for(op=0;op<10;op=op+1)
   for(rs1=0;rs1<32;rs1=rs1+1)
    for(rs2=0;rs2<32;rs2=rs2+1)
     for(stall=0;stall<2;stall=stall+1) begin
      case(op)
       0: dec=7'h03; 1: dec=7'h13; 2: dec=7'h23; 3: dec=7'h33;
       4: dec=7'h63; 5: dec=7'h67; 6: dec=7'h37; 7: dec=7'h17;
       8: dec=7'h6f; 9: dec=7'h73;
      endcase
      dec=dec|(rs1<<15)|(rs2<<20);
      ex=((op==5)?7'h33:7'h67)|((31-rs1)<<15)|((31-rs2)<<20);
      stalled=stall;
`ifdef FAZY_MEM_ALU
      // Decode drives both addresses even when the read enables are held.
      selected=dec;
      want1={op>=5,dec[19:15]};
`else
      selected=stalled?ex:dec;
      want1=first_address(selected);
`endif
`ifdef FAZY_ZERO_PORT
      case(selected[6:0])
        7'h67: want2=selected[19:15];
        7'h23,7'h33,7'h63: want2=selected[24:20];
        default: want2=0;
      endcase
`else
      want2=selected[2]?selected[19:15]:selected[24:20];
`endif
      #1;
      if(dut.FazyRegFile_first !== want1 || dut.FazyRegFile_second !== want2)
       $fatal(1,"dec=%h ex=%h stalled=%b first=%h/%h second=%h/%h",dec,ex,stalled,dut.FazyRegFile_first,want1,dut.FazyRegFile_second,want2);
      count=count+1;
     end
  $display("PASS RF address selection cases=%0d",count); $finish;
 end
endmodule
