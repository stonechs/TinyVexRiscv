package vexriscv.demo

import java.nio.file.{Files, Path}

// Atto PC13, IRQ off. Fixed b300 Boolean cover from exp/atto7117-bdd2
// (02c4889e), see docs/atto_rvc_dc/bdd3.md and sweep.csv.
// These are internal control words. SHORT_INST must come from w[1:0].
// C.LWSP may select size 11, equivalent to 10 on the integrated word bus.
// Unsupported compressed encodings (including C.EBREAK) are unconstrained.
private object FazyRvcB300 {
  // Keep the reference expansion in Spinal for elaboration. Replace its single
  // output driver at the same boundary as the measured b300 implementation.
  // The unused reference cone is discarded by synthesis. Fail on interface drift.
  def install(path: Path): Unit = {
    val rtl = Files.readString(path).replace("\r\n", "\n")
    val output = "FazyFetch_iBusRsp_output_payload_rsp_inst"
    val driver = ("(?m)^  assign " + output + " = [^;\n]+;$").r
    val matches = driver.findAllMatchIn(rtl).toList
    require(matches.size == 1 && !rtl.contains("module RvcCut") &&
      rtl.contains("iBus_rsp_payload_inst[1 : 0]"), "Unexpected Atto RVC interface")
    val m = matches.head
    val connection = "  wire [31:0] rvcMapped;\n" +
      "  RvcCut rvcCut(iBus_rsp_payload_inst,rvcMapped);\n" +
      "  assign " + output + " = rvcMapped;"
    Files.writeString(path, rtl.substring(0, m.start) + connection + rtl.substring(m.end) + cover)
  }

  private val cover = """
module RvcCut(input wire [31:0] w, output wire [31:0] y);
wire [4:0] key={w[1:0],w[15:13]};
wire nz=|w[6:2];
wire k0=key==5'd0;
wire k1=key==5'd1;
wire k2=key==5'd2;
wire k3=key==5'd3;
wire k4=key==5'd4;
wire k5=key==5'd5;
wire k6=key==5'd6;
wire k7=key==5'd7;
wire k8=key==5'd8;
wire k9=key==5'd9;
wire k10=key==5'd10;
wire k11=key==5'd11;
wire k12=key==5'd12;
wire k13=key==5'd13;
wire k14=key==5'd14;
wire k15=key==5'd15;
wire k16=key==5'd16;
wire k17=key==5'd17;
wire k18=key==5'd18;
wire k19=key==5'd19;
wire k20=key==5'd20;
wire k21=key==5'd21;
wire k22=key==5'd22;
wire k23=key==5'd23;
wire spn=k0 && |w[12:2];
wire zero=k0 && !(|w[12:2]);
wire sp=(w[0] && w[15:13]==3) && w[11:7]==2;
wire lui=(w[0] && w[15:13]==3) && w[11:7]!=2;
wire alu0=(w[0] && w[15:13]==4) && w[11:10]==0;
wire alu1=(w[0] && w[15:13]==4) && w[11:10]==1;
wire alu2=(w[0] && w[15:13]==4) && w[11:10]==2;
wire rr0=(w[0] && w[15:13]==4) && &w[11:10] && w[6:5]==0;
wire rr1=(w[0] && w[15:13]==4) && &w[11:10] && w[6:5]==1;
wire rr2=(w[0] && w[15:13]==4) && &w[11:10] && w[6:5]==2;
wire rr3=(w[0] && w[15:13]==4) && &w[11:10] && w[6:5]==3;
wire jr=(w[1] && w[15:14]==2) && !w[12] && !nz;
wire jalr=k20 && w[12] && !nz;
wire brk=(w[1] && w[15:14]==2) && w[12] && !nz && !(|w[11:7]);
wire mv=(w[1] && w[15:14]==2) && !w[12] && nz;
wire add=(w[1] && w[15:14]==2) && w[12] && nz;
wire [31:0] native_word = (&w[1:0]) ? w : 32'b0;
assign y[0] = 1'b1;
assign y[1] = 1'b1;
wire sel0=((key & 5'd3) == 5'd1) | (k20 && !nz) | lui;
assign y[2] = (&w[1:0]) ? w[2] : (sel0);
wire sel1=((key & 5'd12) == 5'd8) | ((key & 5'd18) == 5'd0);
assign y[3] = (&w[1:0]) ? w[3] : (sel1);
wire sel2=((key & 5'd11) == 5'd8) | ((key & 5'd14) == 5'd0) | ((key & 5'd14) == 5'd10) | (k20 && nz);
assign y[4] = (&w[1:0]) ? w[4] : (sel2);
wire sel3=(&w[11:10] && k12) | ((key & 5'd12) == 5'd4) | ((key & 5'd6) == 5'd6) | lui;
assign y[5] = (&w[1:0]) ? w[5] : (sel3);
wire sel4=((key & 5'd14) == 5'd14) | ((key & 5'd3) == 5'd1) | (k20 && !nz);
assign y[6] = (&w[1:0]) ? w[6] : (sel4);
wire sel5=((key & 5'd11) == 5'd8) | ((key & 5'd12) == 5'd8) | ((key & 5'd20) == 5'd16) | (k20 && nz);
wire sel6=((key & 5'd7) == 5'd1) | jalr;
assign y[7] = (&w[1:0]) ? w[7] : ((w[2] & ((key & 5'd28) == 5'd0)) | (w[7] & sel5) | sel6 | (w[12] & ((key & 5'd14) == 5'd14)));
wire sel7=((key & 5'd14) == 5'd14) | ((key & 5'd28) == 5'd0);
wire sel8=((key & 5'd11) == 5'd8) | ((key & 5'd14) == 5'd10) | ((key & 5'd20) == 5'd16) | (k20 && nz);
assign y[8] = (&w[1:0]) ? w[8] : ((w[3] & sel7) | (w[8] & sel8));
wire sel9=((key & 5'd11) == 5'd8) | ((key & 5'd14) == 5'd10) | ((key & 5'd18) == 5'd18) | ((key & 5'd20) == 5'd16) | (k20 && nz);
assign y[9] = (&w[1:0]) ? w[9] : ((w[4] & sel7) | (w[6] & ((key & 5'd28) == 5'd4)) | (w[9] & sel9));
wire sel10=((key & 5'd15) == 5'd12) | ((key & 5'd28) == 5'd0);
wire sel11=((key & 5'd2) == 5'd2) | ((key & 5'd5) == 5'd0) | (k20 && nz);
assign y[10] = (&w[1:0]) ? w[10] : (sel10 | (w[10] & sel11));
wire sel12=((key & 5'd10) == 5'd10) | ((key & 5'd13) == 5'd8) | ((key & 5'd20) == 5'd16) | ((key & 5'd6) == 5'd6) | (k20 && nz);
assign y[11] = (&w[1:0]) ? w[11] : ((w[11] & sel12));
wire sel13=(!w[11] && k12) | ((key & 5'd20) == 5'd16) | ((key & 5'd7) == 5'd7) | alu2 | rr3;
assign y[12] = (&w[1:0]) ? w[12] : ((w[12] & ((key & 5'd3) == 5'd1)) | (w[2] & lui) | sel13);
wire sel14=((key & 5'd10) == 5'd2) | alu2 | rr2 | rr3;
assign y[13] = (&w[1:0]) ? w[13] : (sel14 | (w[3] & lui));
wire sel15=(!w[11] && k12) | alu2 | rr1 | rr2 | rr3;
assign y[14] = (&w[1:0]) ? w[14] : ((w[4] & lui) | sel15);
wire sel16=((key & 5'd10) == 5'd8) | ((key & 5'd12) == 5'd12) | ((key & 5'd22) == 5'd16) | ((key & 5'd26) == 5'd2) | (w[1] && w[15:14]==2 && (!nz || w[12]));
assign y[15] = (&w[1:0]) ? w[15] : ((w[7] & sel16) | (w[5] & lui));
wire sel17=((key & 5'd18) == 5'd18) | ((key & 5'd26) == 5'd0);
wire sel18=((key & 5'd10) == 5'd2) | ((key & 5'd12) == 5'd12) | ((key & 5'd6) == 5'd0) | (w[1] && w[15:14]==2 && (!nz || w[12])) | sp;
assign y[16] = (&w[1:0]) ? w[16] : (sel17 | (w[8] & sel18) | (w[6] & ((key & 5'd5) == 5'd1)));
assign y[17] = (&w[1:0]) ? w[17] : ((w[9] & sel16) | (w[12] & lui));
wire sel19=((key & 5'd12) == 5'd12) | ((key & 5'd26) == 5'd2);
wire sel20=((key & 5'd10) == 5'd8) | ((key & 5'd22) == 5'd16) | (w[1] && w[15:14]==2 && (!nz || w[12]));
assign y[18] = (&w[1:0]) ? w[18] : (sel19 | (w[10] & sel20) | (w[12] & lui));
wire sel21=((key & 5'd14) == 5'd8) | ((key & 5'd22) == 5'd16) | (w[1] && w[15:14]==2 && (!nz || w[12]));
assign y[19] = (&w[1:0]) ? w[19] : ((w[11] & sel21) | (w[12] & lui));
wire sel22=((key & 5'd11) == 5'd8) | ((key & 5'd12) == 5'd4) | ((key & 5'd13) == 5'd8) | ((key & 5'd18) == 5'd16);
wire sel23=((key & 5'd3) == 5'd1) | lui;
assign y[20] = (&w[1:0]) ? w[20] : ((w[2] & sel22) | (w[12] & sel23));
wire sel24=((key & 5'd10) == 5'd8) | ((key & 5'd12) == 5'd4) | ((key & 5'd13) == 5'd8) | ((key & 5'd18) == 5'd16);
assign y[21] = (&w[1:0]) ? w[21] : ((w[3] & sel24) | (w[12] & lui));
wire sel25=((key & 5'd10) == 5'd8) | ((key & 5'd12) == 5'd4) | ((key & 5'd13) == 5'd8) | ((key & 5'd16) == 5'd16);
assign y[22] = (&w[1:0]) ? w[22] : ((w[6] & ((key & 5'd28) == 5'd0)) | (w[4] & sel25) | (w[12] & lui));
wire sel26=((key & 5'd13) == 5'd8) | ((key & 5'd16) == 5'd16) | ((key & 5'd2) == 5'd0);
wire sel27=(&w[11:10] && k12) | ((key & 5'd28) == 5'd4);
assign y[23] = (&w[1:0]) ? w[23] : ((w[5] & sel26) | (w[10] & ((key & 5'd26) == 5'd2)) | sel27 | (w[12] & lui));
wire sel28=((key & 5'd28) == 5'd0) | ((key & 5'd3) == 5'd1);
wire sel29=(!w[11] && k12) | ((key & 5'd13) == 5'd8) | ((key & 5'd16) == 5'd16) | alu2 | sp;
assign y[24] = (&w[1:0]) ? w[24] : ((w[11] & sel28) | (w[6] & sel29) | (w[12] & lui));
wire sel30=((key & 5'd10) == 5'd2) | ((key & 5'd19) == 5'd0) | ((key & 5'd5) == 5'd0) | lui;
wire sel31=((key & 5'd14) == 5'd14) | ((key & 5'd3) == 5'd1) | sp;
assign y[25] = (&w[1:0]) ? w[25] : ((w[12] & sel30) | (w[2] & sel31));
wire sel32=((key & 5'd14) == 5'd0) | ((key & 5'd22) == 5'd22) | ((key & 5'd3) == 5'd1);
wire sel33=((key & 5'd14) == 5'd14) | ((key & 5'd26) == 5'd2) | sp;
wire sel34=((key & 5'd11) == 5'd8) | ((key & 5'd13) == 5'd8) | lui;
assign y[26] = (&w[1:0]) ? w[26] : ((w[7] & sel32) | (w[5] & sel33) | (w[12] & sel34) | (w[2] & ((key & 5'd20) == 5'd16)));
wire sel35=((key & 5'd14) == 5'd0) | ((key & 5'd22) == 5'd22);
wire sel36=((key & 5'd14) == 5'd14) | ((key & 5'd3) == 5'd1);
wire sel37=((key & 5'd20) == 5'd16) | sp;
assign y[27] = (&w[1:0]) ? w[27] : ((w[8] & sel35) | (w[12] & sel34) | (w[6] & sel36) | (w[3] & sel37));
wire sel38=((key & 5'd14) == 5'd0) | ((key & 5'd3) == 5'd1);
wire sel39=((key & 5'd14) == 5'd14) | ((key & 5'd9) == 5'd8) | lui;
assign y[28] = (&w[1:0]) ? w[28] : ((w[9] & sel38) | (w[12] & sel39) | (w[4] & sp));
wire sel40=((key & 5'd10) == 5'd10) | ((key & 5'd9) == 5'd8);
assign y[29] = (&w[1:0]) ? w[29] : ((w[10] & sel38) | (w[12] & sel40));
wire sel41=alu1 | rr0;
assign y[30] = (&w[1:0]) ? w[30] : ((w[12] & sel40) | (w[8] & ((key & 5'd3) == 5'd1)) | sel41);
assign y[31] = (&w[1:0]) ? w[31] : ((w[12] & ((key & 5'd8) == 5'd8)));
endmodule
"""
}
