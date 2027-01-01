"""Area-oriented ABC trials. Preserve the board, CPU hierarchy and RF audit."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from nangate45 import stage,report,LOCAL,LIBRARIES,library_path
import hashlib


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


ROOT=Path('build')
SUITE=Path(os.environ.get('OSS_CAD_SUITE',LOCAL/'oss-cad-suite'))
ENV=dict(os.environ, PATH=os.pathsep.join([str(SUITE/'bin'),str(SUITE/'lib'),os.environ['PATH']]))
ABC=shutil.which('yosys-abc',path=ENV['PATH'])
YOSYS=shutil.which('yosys',path=ENV['PATH'])
DEFAULT='strash; &get -n; &fraig -x; &put; scorr; dc2; dretime; strash; &get -n; &dch -f; &nf; &put'


def library(tech):
    return library_path(tech)


def run(work,cmd,log):
    with (work/log).open('w') as f:
        subprocess.run(cmd,cwd=work,env=ENV,stdout=f,stderr=subprocess.STDOUT,check=True)


def prepare(key,tech,dest=None):
    build=ROOT/key
    work=(ROOT/(dest or key)/tech).resolve()
    work.mkdir(parents=True,exist_ok=True)
    hashes=stage(build,library(tech),work,tech,'rtl' if key=='A' else 'd6')
    return work,hashes


def cec(work,previous):
    folders=sorted(set(work.glob('_tmp_yosys-abc-*/abc.script'))-previous)
    assert len(folders)==4
    lines=[]
    for i,f in enumerate(folders):
        if not i:
            lines.append(next(s for s in f.read_text().splitlines() if s.startswith('read_lib ')))
        lines.append(f'cec {f.parent.name}/input.blif {f.parent.name}/output.blif')
    (work/'cec.abc').write_text('\n'.join(lines)+'\n')
    run(work,[ABC,'-s','-f','cec.abc'],'cec.log')
    assert (work/'cec.log').read_text().count('Networks are equivalent')==4,work


def configure(work, tech, script, fa=True, verify=True):
    if fa:
        from ge_fa import bind
        bind(work,tech)
    ys=(work/'map.ys').read_text()
    (work/'area.abc').write_text(script.replace('; ','\n').replace(';','\n')+'\n')
    (work/'map.ys').write_text(ys.replace('abc -liberty','abc -script area.abc -liberty'))
    if verify:
        path=work/'map.ys'
        path.write_text(path.read_text().replace('abc -script','abc -nocleanup -showtmp -script'))


def mapped(key,tech,script,dest,fa=False,verify=False):
    work,hashes=prepare(key,tech,dest)
    configure(work, tech, script, fa, verify)
    previous=set(work.glob('_tmp_yosys-abc-*/abc.script'))
    run(work,[YOSYS,'-Q','-s','map.ys'],'yosys.log')
    if verify:
        cec(work,previous)
    result=report(work,hashes,LIBRARIES[tech])
    result.update(source=key,script=script,full_adders=fa,cec=verify)
    result['adapted_sha256']=digest(work/('MuraxJtag.v' if key=='A' else 'd6_asic.v'))
    (work/'area.json').write_text(json.dumps(result,indent=2))
    print(key,tech,*(round(result[mode][k]['total_ge']) for mode in ('logic','with_rf')
                     for k in ('cpu','soc')),flush=True)


def extract(key,tech,fa=False):
    work,_=prepare(key,tech,'cuts/'+key)
    if fa:
        from ge_fa import bind
        bind(work,tech)
    ys=(work/'map.ys').read_text()
    head,tail=ys.split('\nabc -liberty',1)
    first='abc -liberty'+tail.splitlines()[0]
    script=head+'\n'+first+' -nocleanup -showtmp VexRiscv\n'
    (work/'extract.ys').write_text(script)
    run(work,[YOSYS,'-Q','-s','extract.ys'],'extract.log')
    files=list(work.glob('_tmp_yosys-abc-*/input.blif'))
    if not files:
        files=list(work.glob('*/input.blif'))
    assert files
    newest=max(files,key=lambda p:p.stat().st_mtime_ns)
    shutil.copy2(newest,work/'cpu.blif')
    return work
