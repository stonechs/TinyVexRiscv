module qcore(input clk,reset,output [31:0] ia,da,wd,output [3:0] mask,output iv,dv,we,input [31:0] ins,rd,input ir,dr);
wire [31:0] b;
LUT1 #(.INIT(2'h2)) pass0(.I0(rd[0]),.F(b[0]));
LUT1 #(.INIT(2'h2)) pass1(.I0(rd[1]),.F(b[1]));
LUT1 #(.INIT(2'h2)) pass2(.I0(rd[2]),.F(b[2]));
LUT1 #(.INIT(2'h2)) pass3(.I0(rd[3]),.F(b[3]));
LUT1 #(.INIT(2'h2)) pass4(.I0(rd[4]),.F(b[4]));
LUT1 #(.INIT(2'h2)) pass5(.I0(rd[5]),.F(b[5]));
LUT1 #(.INIT(2'h2)) pass6(.I0(rd[6]),.F(b[6]));
LUT1 #(.INIT(2'h2)) pass7(.I0(rd[7]),.F(b[7]));
LUT1 #(.INIT(2'h2)) pass8(.I0(rd[8]),.F(b[8]));
LUT1 #(.INIT(2'h2)) pass9(.I0(rd[9]),.F(b[9]));
LUT1 #(.INIT(2'h2)) pass10(.I0(rd[10]),.F(b[10]));
LUT1 #(.INIT(2'h2)) pass11(.I0(rd[11]),.F(b[11]));
LUT1 #(.INIT(2'h2)) pass12(.I0(rd[12]),.F(b[12]));
LUT1 #(.INIT(2'h2)) pass13(.I0(rd[13]),.F(b[13]));
LUT1 #(.INIT(2'h2)) pass14(.I0(rd[14]),.F(b[14]));
LUT1 #(.INIT(2'h2)) pass15(.I0(rd[15]),.F(b[15]));
LUT1 #(.INIT(2'h2)) pass16(.I0(rd[16]),.F(b[16]));
LUT1 #(.INIT(2'h2)) pass17(.I0(rd[17]),.F(b[17]));
LUT1 #(.INIT(2'h2)) pass18(.I0(rd[18]),.F(b[18]));
LUT1 #(.INIT(2'h2)) pass19(.I0(rd[19]),.F(b[19]));
LUT1 #(.INIT(2'h2)) pass20(.I0(rd[20]),.F(b[20]));
LUT1 #(.INIT(2'h2)) pass21(.I0(rd[21]),.F(b[21]));
LUT1 #(.INIT(2'h2)) pass22(.I0(rd[22]),.F(b[22]));
LUT1 #(.INIT(2'h2)) pass23(.I0(rd[23]),.F(b[23]));
LUT1 #(.INIT(2'h2)) pass24(.I0(rd[24]),.F(b[24]));
LUT1 #(.INIT(2'h2)) pass25(.I0(rd[25]),.F(b[25]));
LUT1 #(.INIT(2'h2)) pass26(.I0(rd[26]),.F(b[26]));
LUT1 #(.INIT(2'h2)) pass27(.I0(rd[27]),.F(b[27]));
LUT1 #(.INIT(2'h2)) pass28(.I0(rd[28]),.F(b[28]));
LUT1 #(.INIT(2'h2)) pass29(.I0(rd[29]),.F(b[29]));
LUT1 #(.INIT(2'h2)) pass30(.I0(rd[30]),.F(b[30]));
LUT1 #(.INIT(2'h2)) pass31(.I0(rd[31]),.F(b[31]));

VexRiscv cpu(.debug_bus_cmd_valid(1'b0),.debug_bus_cmd_payload_wr(1'b0),.debug_bus_cmd_payload_address(8'd0),.debug_bus_cmd_payload_data(32'd0),
.resetCtrl_systemReset(reset),.resetCtrl_mainClkReset(reset),.io_mainClk(clk),
.iBus_cmd_valid(iv),.iBus_cmd_ready(1'b1),.iBus_cmd_payload_pc(ia),.iBus_rsp_valid(ir),.iBus_rsp_payload_error(1'b0),.iBus_rsp_payload_inst(ins),
.dBus_cmd_valid(dv),.dBus_cmd_ready(1'b1),.dBus_cmd_payload_wr(we),.dBus_cmd_payload_mask(mask),.dBus_cmd_payload_address(da),.dBus_cmd_payload_data(wd),.dBus_cmd_payload_size(),.dBus_rsp_ready(dr),.dBus_rsp_error(1'b0),.dBus_rsp_data(b));
endmodule
