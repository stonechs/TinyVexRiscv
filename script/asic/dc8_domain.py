"""Instruction contract and executable induction check for iteration bounds."""
from rtl_d_care import yosys

PROFILE = """
    wire [31:0] word = half ? {banks[15:0],banks[31:16]} : banks;
    wire [6:0] op = word[6:0];
    wire [2:0] f3 = word[14:12];
    wire [6:0] f7 = word[31:25];
    wire [4:0] k = {h[1:0],h[15:13]};
    wire regshift = op==7'h33 && f7!=1 && (f3==1 || f3==5);
    wire mul = op==7'h33 && f7==1 && f3<4;
    wire immshift = (op==7'h13 && (f3==1 || f3==5)) ||
                    (k==12 && !h[11]) || k==16;
    wire [4:0] amount = op==7'h13 ? word[24:20] : h[6:2];
    wire branch = op==7'h63 || op==7'h6f || op==7'h67 || k==9 || k==13 ||
                  k==14 || k==15 || (k==20 && !h[6:2]);
    // Keep HINTs, FENCE, startup padding and both break encodings conservative.
    wire native_ok = op==7'h37 || op==7'h17 || op==7'h6f || (op==7'h67 && f3==0) ||
      (op==7'h63 && (f3<2 || f3>=4)) || (op==7'h03 && (f3<3 || f3==4 || f3==5)) ||
      (op==7'h23 && f3<3) || op==7'h0f ||
      (op==7'h13 && ((f3!=1 && f3!=5) || !f7 || (f3==5 && f7==32))) ||
      (op==7'h33 && (!f7 || (f7==32 && (f3==0 || f3==5)) || mul)) ||
      word==32'h00100073 || word==32'h00000073;
    wire compressed_ok = (k==0 && |h[12:5]) || k==2 || k==6 || k==8 || k==9 ||
      k==10 || (k==11 && |{h[12],h[6:2]}) ||
      (k==12 && (!h[12] || h[11:10]==2)) || k==13 || k==14 || k==15 ||
      (k==16 && !h[12]) || (k==18 && |h[11:7]) ||
      (k==20 && |h[12:2]) || k==22 || h==0;
    wire supported = native_ok || compressed_ok;
"""

REACH = """
    function live;
        input [5:0] s;
        input ms,lo,rs,im,jump;
        input [4:0] amt;
        begin
            live = s==0 || s==2 || s==4 || (s==3 && jump) ||
              (s[5] && ((ms && (!lo || s[4:0]<=30)) ||
                (rs && s[4:0]!=0 && s[4:0]<=30) ||
                (im && (amt[4] ? (s[4:0]>=amt-1 && s[4:0]<=30) :
                                 (s[4:0]!=0 && s[4:0]<=amt)))));
        end
    endfunction
    wire reachable = live(phase,mul,f3==0,regshift,immshift,branch,amount);
    wire next_ok = live(phase_next,mul,f3==0,regshift,immshift,branch,amount);
"""


def domain(src, key, out, *, profile=PROFILE):
    # A newly issued instruction may arrive from either MEM state, including
    # an old redirect. The new word only constrains iterations and old MEM.
    guard = 'supported'
    if key == 'C':
        guard += ' && (id || reachable)'
        inv = src.split('    assign bad=')[0] + profile + REACH + """
    assign bad = supported && ((ex && reachable && !next_ok) ||
                      (id && phase_next!=4 && phase_next!=0));
endmodule
"""
        (out/'induct.v').write_text(inv)
        yosys(out,'read_verilog induct.v; hierarchy -top check; proc; flatten; opt; '
              'sat -verify -prove bad 0 -show phase,phase_next,word,rsp','induct.log')
    return src.replace('    assign bad=', profile + (REACH if key == 'C' else '') +
                       '    assign bad=').replace('((id && (read_diff',
                       '((phase==0 && !rsp && pc_diff) || (('+guard+') && ((id && (read_diff').replace(
                       '(fetch && pc_diff));','(fetch && pc_diff))));')
