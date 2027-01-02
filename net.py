"""Fixed S36 experiment inputs. Refuse to transplant pins after any remapping."""
from pathlib import Path
import re, json, sys
from qrun import BUILD, ROOT, SOC, run
sys.path.insert(0,str(ROOT/'script/fpga'))
from state6_timing import Net,PNR,bits,CPU,BASE as PC
from phase617 import BANKS,E_PROFILE
from dc8_domain import REACH
from rtl_d_care import yosys
from rvc_s36 import digest
from collections import Counter
from functools import lru_cache

WORK=Path(str(SOC)+'_work')
REFERENCES={
    'd2':('d2','a8902008d908ad901b8dfcfd3204ad8d3dc7522f5e0408b50ed94b7e1342465b'),
    'E':('e_guide/audit','4fb1888f5a68dec3b455344445c508400ce1c83a6b119376b38566891c348a86'),
    'D':('f2_guide/audit','033520c8c4a2772ef208f4619cfa424ba737edaa7a292c68b4021892d98463ca'),
}
def ref(what):
    folder,target=REFERENCES[what]
    vo=(WORK/folder/PNR/'MuraxV4.vo').read_text()
    if digest(vo)!=target:raise ValueError(f'{what} changed, review pin mapping')
    return Net(vo)

def out(v):
    return [v.cells['z_%d_s0'%i][1]['D'] for i in range(103)]
def inp(v):
    return [v.cells['x_%d_s0'%i][1]['Q'] for i in range(65)]
