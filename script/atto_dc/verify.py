"""Read back the CSVs. Exhaust compressed rows and prove native rows symbolically."""
from cut import *
import csv,re
def rows(name):
    with (doc/('window_'+name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
inp=rows('inputs')
pins=rows('pins')
ctrl=rows('controls')
isa=rows('outputs')
names='ABCDEFGHIJKLMNOPQRSTuvwxy'
def verilog(s):
    expr={'Dnz':'(|w[11:7])','Uu':'(!w[14] && w[12])','Uj':'(w[13] || (!w[14] && w[12]))','notR':'(!w[14])'}
    if s in expr:return expr[s]
    return '{'+','.join("1'b"+x if x in '01' else f'w[{31-names.index(x)}]' for x in s)+'}'
native=[r for r in pins if r['组'].startswith('R')]
assert len(native)==41
case=[]
for row in native:
    v='{' + ','.join(verilog(row[k]) for k in fields)+'}'
    case.append("32'b"+re.sub('[^01]','?',row['Y'])+': tab='+v+';')
for j,r in enumerate(native):
    for q in native[:j]:
        assert any(a+b in ('01','10') for a,b in zip(r['Y'],q['Y']))
for a,b in zip(inp[::2],inp[1::2]):
    assert a['组']==b['组'] and a['输入33位']=='0'+b['L15至0']+b['H15至0']
    assert b['输入33位']=='1'+a['L15至0']+a['H15至0']
    if a['组'].startswith('C'):assert a['H15至0']=='X'*16
assert sum(int(r['物理输入数']) for r in inp)==2**33
src="""module check(input [31:0] banks,input s,output bad);
wire [31:0] w=s ? {banks[15:0],banks[31:16]} : banks;
wire [85:0] refpins,actual,model,shortonly;
refcut a(w,refpins);
b300 b(w,actual);
b300 c({16'b0,w[15:0]},shortonly);
native_pins d(w,model);
reg [85:0] tab;
always @* begin
casez(w)
"""+'\n'.join(case)+"""
default:tab=model;
endcase
end
assign bad=w[1:0]==3 ? (model!=actual || tab!=actual || refpins!=actual) :
                       (actual!=shortonly || !actual[53] || !refpins[53]);
endmodule
"""
(work/'compare.v').write_text(src)
(work/'verify.ys').write_text(f'''read_verilog ref.v b300.v "{Path(__file__).resolve().with_name('native.v').as_posix()}" compare.v
prep -top check -flatten
sat -verify -prove bad 0 -show-inputs -show-outputs
''')
run(['yosys','-s','verify.ys'],work,'sat.log')
print('PASS SAT, both orientations, native exact and compressed unused halfword')
# Compressed rows are independently read back from disk and checked against RTL.
values=[s.split() for s in (work/'values.txt').read_text().splitlines()]
def plug(template,w):
    return ''.join(c if c in '01X' else str((w>>(109-ord(c.lower()))&1)^int(c.isupper())) for c in template)
from tables import normal,ctrl as original,certified
assert [list(row.values()) for row in ctrl]==certified(original)
for tag,ws in normal.items():
    logical=next(r for r in isa if r['组']==tag)
    choices=[r for r in pins if r['组']==tag]
    control=[r for r in ctrl if r['组']==tag]
    for w in ws:
        match=[r for r in choices if all(w>>int(i)&1==int(b) for i,b in re.findall(r'W(\d+)=(\d)',r['追加条件']))]
        assert len(match)==1
        r=match[0]
        assert plug(''.join(r[k] for k in fields),w)==values[w][1],(tag,w)
        assert plug(logical['标准Y'],w)==values[w][0][:32]
        m=next(item for item in control if item['追加条件']==r['追加条件'])
        masked=plug(''.join(m['BR_F3' if k=='F3' else k] for k in list(fields)[1:]),w)
        assert all(a=='X' or a==b for a,b in zip(masked,values[w][1][32:],strict=True))
print('PASS 28460 compressed pin templates and masks')
