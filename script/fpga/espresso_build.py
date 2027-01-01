"""Build the pinned Berkeley Espresso port from a verified archive under build/."""
from pathlib import Path
import hashlib, subprocess, sys, tarfile

REV = '85265139e9598852f9388d293658a1977a829a01'
SHA = '67bf8bcda36558dda4ca7c0c9f5c3a6fd140e425b1da83bbc7a2557063b9083d'
SHIM = """#include <time.h>
#include <sys/time.h>
struct rusage {struct timeval ru_utime;};
#define RUSAGE_SELF 0
static int getrusage(int who, struct rusage *p) {
    clock_t c=clock();
    p->ru_utime.tv_sec=c/CLOCKS_PER_SEC;
    p->ru_utime.tv_usec=(c%CLOCKS_PER_SEC)*1000000LL/CLOCKS_PER_SEC;
    return 0;
}
struct rlimit {int rlim_cur;};
#define RLIMIT_CPU 0
static int setrlimit(int kind,struct rlimit *v) {return -1;}
"""
RAND = """#include <stdlib.h>
long random(void) {return rand();}
void srandom(unsigned int seed) {srand(seed);}
"""

def build(archive,out):
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==SHA
    out.mkdir(parents=True,exist_ok=False)
    with tarfile.open(archive) as f:
        prefix=f'espresso-logic-{REV}/espresso-src/'
        for entry in f:
            if entry.isfile() and entry.name.startswith(prefix) and entry.name.endswith(('.c','.h')):
                (out/Path(entry.name).name).write_bytes(f.extractfile(entry).read())
    (out/'sys').mkdir()
    (out/'sys/resource.h').write_text(SHIM)
    (out/'win_rand.c').write_text(RAND)
    sources=sorted(p.name for p in out.glob('*.c') if p.name!='strdup.c')
    with (out/'compile.log').open('w') as log:
        subprocess.run(['gcc','-std=gnu89','-O2','-fcommon','-I.',*sources,'-o','espresso.exe'],
                       cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)

if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
