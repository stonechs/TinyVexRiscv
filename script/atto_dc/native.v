// Atto 7.1.18 native combinational pins, including the R00 fallback.
// Order matches cut.py. This is a verification model, not synthesis input.
module native_pins(input [31:0] i,output [85:0] z);
 wire [4:0] p1=(!i[2] && !(i[6] && i[4])) ? i[19:15] : 5'd0;
 wire [4:0] p2=i[2] ? i[19:15] : i[24:20];
 wire [4:0] wa=i[11:7];
 wire [1:0] s1={!i[4] && i[2],!i[6] && i[2]};
 wire [1:0] s2={i[2] || i[6:4]==2,i[2] || !i[5]};
 wire zero=i[2] && i[5] && !i[6];
 wire uns=(i & 'h2010)=='h2000 || (i & 'h5000)=='h1000;
 wire sub=(i & 'h44)=='h40 || (i & 'h2014)=='h2010 || (i & 'h40004034)=='h40000030;
 wire [1:0] br={(i[6] && i[3]) || (i & 'h1c)==4,(i & 'h58)=='h40};
 wire [1:0] sh={(i & 'h7054)=='h5010,(i & 'h40003054)=='h40001010 || (i & 'h02007054)=='h1010};
 wire mul=(i & 'h02000074)=='h02000030;
 wire dsp=mul || |sh;
 wire alu=!dsp && i[4] && !i[2];
 wire slt=alu && i[14:13]==1;
 wire bitop=alu && i[14] && (i[13] || !i[12]);
 wire hi=(bitop && i[13]) || dsp;
 wire lo=(br==1 && !i[14]) || (bitop && (!i[13] || i[12])) ||
         (mul && i[13:12]==0) || (|sh && !i[14]);
 wire mem=(i & 'h58)==0;
 wire load=mem && !i[5];
 wire we=|wa && (i[6] ? i[2] || i[3] : i[4] || load);
 wire regsrc=i[5] && !i[2] && !mem;
 wire [4:0] low=i[5] && !i[2] ? wa : i[24:20];
 assign z={i,1'b0,p1,p2,wa,we,we,s1,s2,zero,uns,sub,br,i[14:12],sh,mul,slt,hi,lo,dsp,
           mem,i[5],i[13:12],load,low,regsrc && !dsp,i[2] && !zero,
           !i[2] && !regsrc && !dsp,i[13:12],!i[14],i[30]};
endmodule
