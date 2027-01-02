from qrun import *
import sys
sys.path.insert(0,str(ROOT/'script'))
os.environ.setdefault('OSS_CAD_SUITE',str(Path.home()/'AppData/Local/oss-cad-suite'))
os.environ.setdefault('GOWIN_IDE',str(Path(GOWIN).parents[1]))
from release_v4820.test import env,ide,suite
env['PATH']='C:/Program Files/Git/usr/bin;'+env['PATH']
dest=BUILD/'bench'
dest.mkdir(exist_ok=True)
def execute(cmd,log,cwd=dest):
    with (dest/log).open('w') as stream:
        subprocess.run(cmd,stdout=stream,stderr=subprocess.STDOUT,env=env,cwd=cwd,check=True)
def compile_tb():
    blocks=[]
    inst=[]
    for i,key in enumerate('ABCD'):
        p=BUILD/key
        raw=(p/'MuraxJtag.v').read_text().split('module VexRiscv (')[1].split('endmodule')[0]
        blocks.append('module cpu'+key+' ('+raw+'endmodule\n')
        blocks.append((p/'top.v').read_text().replace('qcore','qcore'+key).replace('VexRiscv cpu','cpu'+key+' cpu'))
        inst.append(f'qcore{key} u{key}(clk,reset,ia[{i}],da[{i}],wd[{i}],mask[{i}],iv[{i}],dv[{i}],we[{i}],ins,rd,ir,dr);')
    blocks.append((HERE/'qbench.v').read_text().replace('// INSTANCES','\n'.join(inst)))
    (dest/'test.v').write_text('\n'.join(blocks))
    execute([suite/'bin/verilator_bin.exe','-DSYNTHESIS','--cc','--timing','--main','--exe','--Mdir','obj','--top-module','qbench','-Wno-fatal','test.v',(suite/'share/yosys/gowin/cells_sim.v').as_posix()],'verilate.log')
    execute([shutil.which('make'),'-C','obj','-f','Vqbench.mk','-j4','SHELL=sh.exe','USER_CPPFLAGS=-std=gnu++17'],'compile.log')
if __name__=='__main__':
    if '--run-only' not in sys.argv:compile_tb()
    for key,cycles in [('dhrystone_100',73826),('coremark',700598)]:
        p=dest/key
        p.mkdir(exist_ok=True)
        execute([sys.executable,'-B',ROOT/'script/harvard/prepare_split4k.py',SOC/'firmware_o3'/(key+'.bin'),p],key+'_prep.log')
        for f in (BUILD/'A').glob('*.bin'):shutil.copy2(f,p)
        execute([dest/'obj/Vqbench.exe',f'+EXPECT={cycles}'],key+'.log',p)
        txt=(dest/(key+'.log')).read_text()
        assert 'PASS A B C D' in txt
        print(key,txt.splitlines()[0])
