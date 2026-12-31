"""Run from the AsicNano worktree. Verify existing files, never overwrite them."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import zipfile

cache = Path('build/isa')
cache.mkdir(parents=True, exist_ok=True)
for entry in json.loads(Path(__file__).with_name('upstream.json').read_text()):
    repo, commit = entry['repo'], entry['commit']
    name = repo.split('/')[-1]
    dest = Path('third_party') / ('riscv-tests/env' if name == 'riscv-test-env' else name)
    archive = cache / (name + '.zip')
    if not archive.exists():
        subprocess.run(['curl.exe', '-fsSL', '--retry', '2', '-o', archive,
                        f'https://codeload.github.com/{repo}/zip/{commit}'], check=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != entry['sha256']:
        raise ValueError(f'Archive hash mismatch: {archive}')
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            path = Path(item.filename)
            if not path.parts or path.parts[0] != name + '-' + commit or '..' in path.parts:
                raise ValueError(item.filename)
            target = dest.joinpath(*path.parts[1:])
            if not target.resolve().is_relative_to(dest.resolve()):
                raise ValueError(target)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            elif target.exists():
                if target.read_bytes() != z.read(item):
                    raise ValueError(f'Local changes: {target}')
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as src, target.open('xb') as out:
                    shutil.copyfileobj(src, out)
    print(dest, commit, flush=True)
