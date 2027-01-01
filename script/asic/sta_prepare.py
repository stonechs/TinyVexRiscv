"""Prepare the local Debian OpenSTA runner without system installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from urllib.request import urlopen
from nangate45 import LIBRARIES, LOCAL

HOME = Path(__file__).resolve().parent
VM = Path('build/vm')


def prepare(fetch):
    VM.mkdir(exist_ok=True, parents=True)
    lock=json.loads((HOME/'sta_vm_lock.json').read_bytes())
    for name, spec in lock.items():
        dest=VM/name
        if not dest.is_file():
            if not fetch:
                raise FileNotFoundError(f'{dest} missing. Supply it locally or pass --fetch.')
            with urlopen(spec['url'],timeout=120) as req:
                blob=req.read()
            if hashlib.sha256(blob).hexdigest()!=spec['sha256']:
                raise ValueError('Download hash mismatch: '+name)
            dest.write_bytes(blob)
        if hashlib.sha256(dest.read_bytes()).hexdigest()!=spec['sha256']:
            raise ValueError('Unexpected input: '+name)
    deps={name[:-4]:dict(SHA256=spec['sha256']) for name,spec in lock.items() if name.endswith('.deb')}
    (VM/'dep.json').write_text(json.dumps(deps,indent=2))
    if not (VM/'qemu/qemu-system-x86_64.exe').is_file():
        seven=shutil.which('7z') or r'C:\Program Files\7-Zip\7z.exe'
        subprocess.run([seven,'x','-y','-oqemu','qemu.pkg','*.dll','qemu-system-x86_64.exe',
                        'share/*','*.bin','*.rom','*.efi','*.dtb','*.bmp','*.json'],cwd=VM,check=True)
    subprocess.run([VM/'qemu/qemu-system-x86_64.exe','--version'],check=True)
    lib=LIBRARIES['nangate45']
    src=Path(os.getenv('NANGATE45_LIB',LOCAL/'Vex/nangate45'/lib['file']))
    if hashlib.sha256(src.read_bytes()).hexdigest()!=lib['sha256']:
        raise ValueError('Unexpected Nangate45 Liberty')
    shutil.copyfile(src,VM/'cells.lib')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fetch',action='store_true',help='download missing locked Debian and QEMU packages')
    prepare(parser.parse_args().fetch)
