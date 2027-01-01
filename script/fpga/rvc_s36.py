"""Reapply the S36 LUT edits only to the verified V6.1.7 E design."""
import hashlib
import json
from pathlib import Path
import re
import shutil

from phase617_cross import write_candidate
from phase617_sinks import prove
from state6_timing import Net, PNR


def digest(text):
    stable = re.sub(r'^//Created Time:.*', '', text, flags=re.M)
    return hashlib.sha256(stable.encode()).hexdigest()


def apply_s36(base, output, proof):
    seed = json.loads(Path(__file__).with_name('rvc_s36_seed.json').read_text())
    source = (base/PNR/'MuraxV4.vo').read_text()
    if digest(source) != seed['base']:
        raise ValueError('E reference changed. Regenerate the S36 LUT edits.')
    original = Net(source)
    candidate = write_candidate(source, original, seed['edits'])
    if digest(candidate) != seed['target']:
        raise ValueError('Unexpected S36 reconstruction')
    prove(original, Net(candidate), proof)
    output.write_text(candidate)


def verify_s36(base, view):
    def net(folder):
        return Net((folder/PNR/'MuraxV4.vo').read_text())
    prove(net(base), net(view), view)
    # Existing report and package checks use these two standard log names.
    for name in ('sat.log', 'phase.log'):
        shutil.copy2(view/'sinks.log', view/name)
