from qrun import *
def route(key='B'):
    out=BUILD/('adapter'+('' if key=='B' else key))
    out.mkdir(parents=True,exist_ok=True)
    for f in ['cpu.gprj','MuraxJtag.v','MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin']:
        shutil.copyfile(BUILD/key/f,out/f)
    v=(BASE/'top.v').read_text()
    (out/'top.v').write_text(v+'''
module shim(input clk,reset,din,output dout);
reg [65:0] x;
wire [102:0] y;
reg [102:0] z;
wire [102:0] cap;
genvar i;
generate for(i=0;i<103;i=i+1) begin: tap
LUT1 #(.INIT(2'h2)) observe(.I0(y[i]),.F(cap[i]));
end endgenerate
always @(posedge clk) begin
  x<={x[64:0],din};
  z<=cap;
end
assign dout=^z;
qcore u(clk,reset,y[31:0],y[63:32],y[95:64],y[99:96],y[100],y[101],y[102],x[31:0],x[63:32],x[64],x[65]);
endmodule
''')
    (out/'route.tcl').write_text('open_project cpu.gprj\nset_option -verilog_std sysv2017\nset_option -top_module shim\nset_option -gen_verilog_sim_netlist 1\nrun all\nexit\n')
    with (out/'route.log').open('wb') as log:
        subprocess.run([GOWIN,'route.tcl'],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
if __name__=='__main__':
    import sys
    for key in sys.argv[1:]:route(key)
