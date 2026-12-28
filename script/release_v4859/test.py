from pathlib import Path
import argparse
import sys
import subprocess
import re

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "script"))
from release_v4858.check_route import check
from release_v4858.test import record_benchmarks
from release_v4820.test import env, ide, suite, run

def edges(build):
    work = build / "sim/dual18_edges"
    work.mkdir(parents=True, exist_ok=True)
    run([suite / "bin/iverilog.exe", "-g2012", "-DSYNTHESIS", "-s", "dual18_edges_tb",
         "-o", "edges.vvp", build / "MuraxJtag.v", ide / "simlib/gw1n/prim_sim.v",
         ROOT / "tests/v4859/dual18_edges_tb.v"], work, "compile.log", env)
    run([suite / "bin/vvp.exe", "edges.vvp"], work, "run.log", env)
    if "PASS dual18 edge and stall checks=2048" not in (work / "run.log").read_text():
        raise RuntimeError("Dual DSP edge test failed")
    print("PASS 2048 dual DSP edge and stall checks")

def mapping(build):
    rtl = (build / "MuraxJtag.v").read_text()
    macros = re.findall(r"MULTALU36X18\s*#\((.*?)\)\s*(halfProduct|halfProduct_1)\s*\((.*?)\);",rtl,re.S)
    if len(macros) != 2 or {name for _,name,_ in macros} != {"halfProduct","halfProduct_1"}:
        raise ValueError("Expected exactly two DSPs")
    for params, name, ports in macros:
        for reg, flag in [("OUT_REG",name=="halfProduct"),("PIPE_REG",name=="halfProduct_1")]:
            if not re.search(rf"\.{reg}\s*\(\s*1'b{int(flag)}\s*\)",params):
                raise ValueError(f"{name} {reg}")
        if not re.search(r"\.CE\s*\(\s*advance\s*\)",ports):
            raise ValueError(f"{name} CE")
    vo = (build / "impl/pnr/MuraxV4.vo").read_text()
    if len(re.findall(r"^MULTALU36X18\s", vo, re.M)) != 2:
        raise ValueError("Post-route DSP count")
    enables = set()
    for _, name, _ in macros:
        instance = re.escape("\\murax/system_cpu/execute_AreaMul_unit/" + name)
        for reg, flag in [("OUT_REG",name=="halfProduct"),("PIPE_REG",name=="halfProduct_1"),
                          ("AREG",False),("BREG",False),("CREG",False)]:
            if not re.search(rf"defparam {instance}\s+\.{reg}=1'b{int(flag)};", vo):
                raise ValueError(f"Post-route {name} {reg}")
        ports = re.search(rf"MULTALU36X18 {instance}\s+\((.*?)\);", vo, re.S)[1]
        enables.add(re.search(r"\.CE\(([^)]+)\)", ports)[1].strip())
    if len(enables) != 1 or enables & {"VCC","GND"}:
        raise ValueError("DSPs must use one shared advance signal")
    check(build)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path, nargs="?", default=ROOT / "build/v4859_soc")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    build = args.build.resolve()
    edges(build)
    mapping(build)
    if not args.check_only:
        subprocess.run([sys.executable, "-B", str(ROOT / "tests/v4857/regression.py"), str(build)],
                       cwd=ROOT, check=True)
        record_benchmarks(build)
