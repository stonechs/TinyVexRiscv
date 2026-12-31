"""RF25 PC13, IRQ off. Consumer masks for compressed instruction expansion."""
from pathlib import Path
import csv, collections, os, re, shutil, subprocess, sys

def env():
    e = os.environ.copy()
    tool = Path(shutil.which('yosys')).resolve().parent
    e['PATH'] = os.pathsep.join([str(tool),str(tool.parent/'lib'),e['PATH']])
    return e

# Only internal expansion fields can be relaxed. Native instructions, illegal
# zero expansions and debug opcodes remain exact. All control fields stay live.
def care(word):
    op = word & 127
    f3 = (word >> 12) & 7
    if op == 0x6f:  # PC13 JAL uses bit 12. No RS1 read or funct3 operation.
        return 0xfff01fff
    if op == 0x33:  # register ops: keep sub selection bit 30 and bit 25
        return 0x43ffffff
    if op == 0x13 and f3 in (1,5):  # use shift amount, 25 and 30
        return 0x43ffffff
    return 0xffffffff

def table(base, dst):
    dst.mkdir(parents=True, exist_ok=False)
    text = (base/'MuraxJtag.v').read_text().split('module VexRiscv (',1)[1].split('endmodule',1)[0]
    marker = '  assign FazyFetch_iBusRsp_output_payload_rsp_inst = '
    assert text.count(marker)==1
    # Isolate the original decoder with Yosys. Never force architectural state.
    text = text.replace('FazyFetch_base[1]', 'half')
    top = 'module gold(input half, output [31:0] result, '+text+'\nassign result=execute_INSTRUCTION;\nendmodule\n'
    (dst/'gold.v').write_text(top)
    for image in base.glob("MuraxJtag.v*.bin"):
        shutil.copy2(image,dst/image.name)
    lib=Path(shutil.which('yosys')).parents[1]/'share/yosys/gowin/cells_sim.v'
    cmd=f'read_verilog -defer "{lib.as_posix()}"; read_verilog gold.v; hierarchy -top gold; proc; flatten; delete -output gold/o:* gold/o:result %d; opt; clean; write_verilog -noattr reference.v'
    with (dst/'extract.log').open('w') as f:
        subprocess.run(['yosys','-p',cmd],cwd=dst,env=env(),stdout=f,stderr=subprocess.STDOUT,check=True)
    (dst/'truth.v').write_text("""module truth;
    reg [31:0] word; wire [31:0] result;
    gold ref0(.half(1'b0),.iBus_rsp_payload_inst(word),.result(result));
    initial begin
        for(word=0;word<65536;word=word+1) begin #1; $display("%08h",result); end
        $finish;
    end
    endmodule
    """)
    subprocess.run(['iverilog','-g2012','-s','truth','-o','truth.vvp','truth.v','reference.v'],cwd=dst,env=env(),check=True)
    log=subprocess.check_output(['vvp','truth.vvp'],cwd=dst,env=env(),text=True)
    words=[int(l,16) for l in log.splitlines() if re.fullmatch('[0-9a-fA-F]{8}',l)]
    if len(words) != 65536:
        raise ValueError("Incomplete decoder truth table")
    counts=collections.Counter()
    with (dst/'care.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(['first16','gold32 (upper input zero)','required bits','free bits'])
        for i,x in enumerate(words):
            mask=care(x) if i%4!=3 else 0xffffffff
            w.writerow([f'{i:04x}',f'{x:08x}',f'{mask:08x}',f'{~mask&0xffffffff:08x}'])
            if i%4!=3:counts[mask]+=1
    if counts != {0xffffffff:39488, 0x43ffffff:5568, 0xfff01fff:4096}:
        raise ValueError("RF25 decode profile changed")
    print('RVC patterns by care mask',[(hex(k),n) for k,n in counts.items()])
    return words
if __name__=='__main__':table(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
