"""Run the repository's riscv-formal suite with distinct ID, EX and MEM samples."""
from pathlib import Path
import subprocess
import sys

def run(out,design,spec):
    script=Path(__file__).resolve().parents[2]/'tests/asic/isa/formal.py'
    text=script.read_text()
    # Keep the reference, opcode list, result/rd checks and reachability queries.
    # Compare RF addresses at their actual capture, not after lane reuse.
    def edit(old,new):
        nonlocal text
        assert text.count(old)==1,old
        text=text.replace(old,new)
    edit("spec = Path('third_party/riscv-formal/insns').resolve()",
         "spec = Path("+repr(str(spec.resolve()))+")")
    edit('output start_ex, held','output start_id, start_ex, held')
    edit('reg rs_ok;',"""reg rs_id,rs_ok;
  assign start_id = execute_FazyShift_state==6'd2 && iBus_rsp_valid && decode_arbitration_isFiring;""")
    edit('rs_ok <= !dBus_cmd_valid && (SKIP_RS1',"""rs_ok <= rs_id && !dBus_cmd_valid;
    rs_id <= (SKIP_RS1""")
    edit("sat -seq 2","sat -seq 3")
    edit("-set-at 1 start_ex 1 -set-at 2 held 1",
         "-set-at 1 start_id 1 -set-at 2 start_ex 1 -set-at 2 held 1 -set-at 3 held 1 "
         "-set-at 2 iBus_rsp_valid 0 -set-at 3 iBus_rsp_valid 0")
    text=text.replace('-prove-skip 1','-prove-skip 2').replace('-set-at 2 write_en','-set-at 3 write_en')
    text=text.replace("'ex_to_mem'","'id_ex_mem'")
    out.mkdir(parents=True,exist_ok=False)
    (out/'formal3.py').write_text(text)
    with (out/'run.log').open('w') as log:
        subprocess.run([sys.executable,'-B','formal3.py',design.resolve()],cwd=out,
                       stdout=log,stderr=subprocess.STDOUT,check=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
