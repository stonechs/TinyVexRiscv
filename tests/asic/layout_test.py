"""Check the FPGA/ASIC entry points and the checked-in Liberty files."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
FPGA = ROOT/'script/fpga'
ASIC = ROOT/'script/asic'
sys.path.insert(0, str(ASIC))
import nangate45 as ng


class Layout(unittest.TestCase):
    def test_libraries(self):
        self.assertEqual(ng.TECH_ROOT, ROOT/'third_party/asic')
        with patch.dict(os.environ, {}, clear=True):
            for tech in ('nangate45','sky130'):
                lib = ng.library_path(tech)
                self.assertEqual(lib.parent, ng.TECH_ROOT/tech)
                self.assertEqual(hashlib.sha256(lib.read_bytes()).hexdigest(), ng.LIBRARIES[tech]['sha256'])
                self.assertIn('Apache License', (lib.parent/'LICENSE').read_text())
        for tech in ng.LIBRARIES:
            with patch.dict(os.environ, {tech.upper()+'_LIB':'override.lib'}):
                self.assertEqual(ng.library_path(tech), Path('override.lib'))
                self.assertEqual(ng.library_path(tech, 'explicit.lib'), Path('explicit.lib'))

    def test_optional_saed(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            folder = Path(tmp)
            with patch.object(ng,'TECH_ROOT',folder/'vendor'), patch.object(ng,'LOCAL',folder/'local'):
                path = ng.library_path('saed32')
                self.assertEqual(path.parent,folder/'vendor/saed32')
                legacy = folder/'local/Vex/saed32'/path.name
                legacy.parent.mkdir(parents=True)
                legacy.touch()
                self.assertEqual(ng.library_path('saed32'),legacy)
                path.parent.mkdir(parents=True)
                path.touch()
                self.assertEqual(ng.library_path('saed32'),path)

    def test_imports(self):
        for src, modules in [(ASIC,'ge_fa, ge_map, ge_decode, ge_cost, ge_run, sta_prepare'),
                             (FPGA,'rvc_f2, oss_board, package_rvc, unified_measure, unified_report')]:
            subprocess.run([sys.executable,'-B','-c','import '+modules],cwd=src,check=True,
                           env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'})

    @unittest.skipUnless(shutil.which('pwsh'), 'PowerShell 7 required')
    def test_legacy_entry(self):
        # This invalid option pair must stop before creating any output.
        for entry in [ASIC/'build.ps1',FPGA/'build.ps1']:
            proc = subprocess.run(['pwsh','-NoProfile','-File',str(entry),
                                   '-OssRoute','-PcWidth','12','-Java','unused'],
                                  capture_output=True,cwd=ROOT)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn(b'PC=12',proc.stdout)
            self.assertIn(b'OssRoute requires',proc.stderr)


if __name__=='__main__':
    unittest.main()
