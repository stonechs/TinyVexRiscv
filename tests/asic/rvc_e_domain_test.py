"""Check the F2-E compressed predicate against the pinned Atto delta."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'script/asic'))
from rvc_f2 import E_PROFILE
from rvc_care import env


def check():
    source = """
module scope;
    reg [15:0] h;
    wire half = 0;
    wire [31:0] banks = {16'b0,h};
    integer i;
""" + E_PROFILE + """
    initial for (i=0;i<65536;i=i+1) begin
        h=i; #1; $display("%b%b%b%b",compressed_ok,atto_normal,native_ok,supported);
    end
endmodule
"""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/'scope.v').write_text(source)
        subprocess.run(['iverilog','-g2012','-o','scope.vvp','scope.v'],cwd=tmp,env=env(),check=True)
        rows = subprocess.check_output(['vvp','scope.vvp'],cwd=tmp,env=env(),text=True).splitlines()
    assert len(rows) == 65536
    assert set(rows) == {'0000','0011','1000','1101'}
    assert rows.count('1101') == 28460 and rows.count('1000') == 364
    assert rows[1] == '1101' and rows[0] == rows[0x9002] == '1000'
    # Normalized build/atto/removed.hex from the F2-E experiment (1071cd49).
    delta = ''.join(f'{i:04x}\n' for i,row in enumerate(rows) if row=='1000')
    assert hashlib.sha256(delta.encode()).hexdigest() == (
        '9c8c36ac2bacba9d510e716622515b205ec15c2509faf0b39778bf413ee36ba0')
    print('PASS F2-E compressed predicate: 65536 halfwords, 28460 normal, 364 excluded')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Python assertions required')
    check()
