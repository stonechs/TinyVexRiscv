"""Build the AsicNano PC13 reuse profile, with a 27 MHz placement pass and 25 MHz STA.

The feedback exception applies ONLY to the audited mapped logic. Reject a changed
mapping rather than silently applying instance numbers from this release.
"""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PNR = Path("impl/pnr")
SDC = Path("rtl/murax_tangnano4k_jtag.sdc")
CST = SDC.with_suffix(".cst")
TCL = Path("build_gowin.tcl")
# MuraxV4.vo, normalized line endings, skipping the timestamp header.
MAPPING = "7910df347d6c11f5d5af911ef3a5fe9cfaffd7ea75d425763e214b3e150b789c"
# Running=0 during PC issue. Running=1 requires a serial instruction, so
# WB[8:12] passes the accumulator. Keep that FF path and all hold checks.
LOAD = ("murax/system_readPending_s0/Q murax/system_source_0_s0/Q "
        "murax/system_source_1_s0/Q murax/system_timer/counter_*_s0/Q "
        "murax/system_spRam/gowinSp16*/DO*")
PINS = " ".join(f"murax/system_cpu/wideMux_{i}/I1" for i in (48, 51, 54, 57, 60))
PC = "murax/system_instructionRam/ram_ram_*/AD* murax/system_cpu/FazyFetch_base*/D"
EXCEPTION = (f"set_false_path -setup -from [get_pins {{{LOAD}}}] "
             f"-through [get_pins {{{PINS}}}] -to [get_pins {{{PC}}}]")


def run(folder, gowin, mhz):
    with (folder / "gowin.log").open("w") as log:
        subprocess.run([gowin, str(TCL)], cwd=folder, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    pnr = folder / PNR
    if not (pnr / "MuraxV4.fs").is_file() or "Bitstream generation completed" not in (
            folder / "gowin.log").read_text(errors="replace"):
        raise RuntimeError(f"Incomplete build in {folder}")
    vo = (pnr / "MuraxV4.vo").read_text().split("module ", 1)[1]
    if hashlib.sha256(vo.encode()).hexdigest() != MAPPING:
        raise RuntimeError("Mapping changed. Recheck the SDC and feedback pins before use.")
    tr = (pnr / "MuraxV4.tr").read_text()
    if not re.search(rf"sys_clk\s+{mhz}\.000\(MHz\)", tr):
        raise RuntimeError(f"Missing {mhz} MHz clock")
    active = {s.strip() for s in re.findall(r"TC_\w+\s+Actived\s+(set_\w+ .*)", tr)}
    expected = {s for s in (folder / SDC).read_text().splitlines() if s.startswith("set_")}
    if expected - active:
        raise RuntimeError(f"Missing timing constraints: {expected - active}")
    counts = [int(re.search(rf"<Numbers of {kind} Violated Endpoints>:(\d+)", tr)[1])
              for kind in ("Setup", "Hold")]
    print(f"{mhz} MHz setup/hold violations {counts}, {pnr}", flush=True)
    if mhz == 25 and any(counts):
        raise RuntimeError("25 MHz validation failed")
    audit = folder / "cls.csv"
    subprocess.run([sys.executable, "-B", HERE / "cls_audit.py", pnr, audit], check=True)
    with audit.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))[1:]
    cpu = sum(bool(row[4]) for row in rows)
    total = int(re.search(r"CLS\s*\|\s*(\d+)", (pnr / "MuraxV4.rpt.txt").read_text())[1])
    print(f"CPU / board CLS {cpu} / {total}", flush=True)
    return rows, total


def locations(rows):
    # Keep the route free. Dedicated mux placement follows the paired LUTs.
    result = []
    for row in rows:
        for group in row[4:6]:
            for item in group.split(" | ") if group else []:
                pin, kind, name = item.split()
                if not kind.startswith("MUX"):
                    result.append(f'INS_LOC "{name}" {row[0]}[{pin}];')
    return sorted(result)


# These moves depend on the PC13 reference placement, including nearby
# peripheral logic. Apply only after the mapping check in run(). Keep mux
# pairs, ALU carry chains, the clock model and all exceptions unchanged.
GUIDE_SHA256 = "ce89e21e52615cac637ab42df6ffb2f8a68be248dc929e604aa9862787a665c8"
COMPACT = {
    # Keep PC[5] beside bit zero and bring offsetFill closer to its inputs.
    "murax/system_cpu/FazyFetch_base_5_s0": "R13C15[0][B]",
    "murax/system_cpu/gowinLut_67": "R8C13[0][B]",
    "murax/system_cpu/lastStageRegFileWrite_valid_s2": "R9C10[0][B]",
    # Combine the immediate and useA selects with existing CPU LUTs.
    "murax/system_ramBus_cmd_valid_s1": "R8C21[0][B]",
    "murax/system_cpu/execute_FazySrc_im_s3": "R8C17[3][A]",
    "murax/system_ramBus_cmd_valid_s3": "R8C22[1][B]",
    "murax/system_cpu/execute_FazySrc_useA_s1": "R8C17[2][B]",
    "murax/gowinLut_9": "R8C23[2][A]",
    # Co-locate write enable and feedback selection with other CPU logic.
    "murax/system_takeByte_s4": "R12C22[3][B]",
    "murax/system_cpu/lastStageRegFileWrite_valid_s6": "R12C19[0][A]",
    "murax/system_ramBus_cmd_payload_address_8_s0": "R11C25[2][B]",
    "murax/system_cpu/wideMux_35_S0_s1": "R13C12[2][B]",
    "murax/system_ramBus_cmd_payload_mask_1_s1": "R8C23[3][B]",
    # Swap the counter logic and peripheral data LUT in R9C20.
    "murax/system_cpu/n7415_s1": "R9C20[2][B]",
    "murax/gowinLut_13": "R9C20[0][A]",
    # Pair the left select with writeback and relocate the fetch response FF.
    "murax/system_cpu/execute_FazySrc_left_s0": "R9C14[0][A]",
    "murax/system_ramBus_cmd_payload_mask_0_s1": "R13C23[3][B]",
    "murax/system_instructionRspValid_s0": "R7C12[0][B]",
    # Pack two PC pairs alongside existing LUT pairs.
    "murax/system_cpu/FazyFetch_base_9_s0": "R13C16[1][A]",
    "murax/system_cpu/FazyFetch_base_10_s0": "R13C16[1][B]",
    "murax/system_cpu/FazyFetch_base_3_s0": "R12C14[0][A]",
    "murax/system_cpu/FazyFetch_base_2_s0": "R12C14[0][B]",
    # Combine single LUT and FF sites without changing clock enables.
    "murax/system_cpu/execute_FazySrc_rs_s3": "R8C15[2][A]",
    "murax/system_cpu/FazyFetch_base_4_s0": "R8C15[2][B]",
    "murax/system_cpu/gowinLut_69": "R8C15[1][A]",
    "murax/system_cpu/FazyFetch_base_12_s0": "R8C14[2][B]",
    "murax/system_cpu/execute_FazyAlu_hi_s1": "R13C15[0][B]",
    "murax/system_cpu/FazyFetch_base_6_s0": "R13C15[0][A]",
    "murax/system_cpu/n7414_s9": "R13C15[1][B]",
    "murax/system_cpu/FazyFetch_base_7_s0": "R13C15[1][A]",
    # Use the freed slot beside left selection for the shift count input.
    "murax/system_cpu/execute_FazyShift_running_s1": "R8C17[2][A]",
    "murax/system_cpu/execute_FazyShift_firstAmount_1_s0": "R8C17[1][B]",
    # Exchange the two complete byte mux groups. Bit 7 drives sign extension.
    "murax/system_cpu/memory_FazyDBus_second_7_s2": "R8C18[2][A]",
    "murax/system_cpu/memory_FazyDBus_second_5_s1": "R9C24[2][A]",
    "murax/gowinLut_30": "R8C18[2][B]",
    "murax/gowinLut_28": "R9C24[2][B]",
    "murax/gowinLut_6": "R8C18[3][A]",
    "murax/gowinLut_4": "R9C24[3][A]",
    "murax/gowinLut_22": "R8C18[3][B]",
    "murax/gowinLut_20": "R9C24[3][B]",
}


def compact_locations(guide):
    digest = hashlib.sha256("\n".join(guide).encode()).hexdigest()
    if digest != GUIDE_SHA256:
        raise RuntimeError("Guide placement changed. Recheck compact locations.")
    result = []
    moved = set()
    for line in guide:
        name = line.split('"')[1]
        if name in COMPACT:
            line = f'INS_LOC "{name}" {COMPACT[name]};'
            moved.add(name)
        result.append(line)
    if moved != COMPACT.keys():
        raise RuntimeError("Missing compact placement instances")
    return sorted(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guide", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("gowin", type=Path)
    parser.add_argument("--compact", action="store_true", help="Pack the audited PC13 placement")
    args = parser.parse_args()
    guide, out, gowin = args.guide.resolve(), args.output.resolve(), args.gowin.resolve()
    if out.exists() or (guide / "impl").exists() or out.is_relative_to(guide):
        raise FileExistsError("Use separate fresh build directories")
    sdc = (HERE / "iram_yrx_25.sdc").read_text().replace("40.000", "37.037")
    sdc = sdc.replace("25 MHz", "27 MHz").replace("place 0", "place 2").rstrip() + "\n" + EXCEPTION + "\n"
    (guide / SDC).write_text(sdc)
    tcl = (guide / TCL).read_text().replace(
        "run all", "set_option -gen_text_timing_rpt 1\nset_option -gen_sdf 1\nset_option -gen_posp 1\nrun all")
    (guide / TCL).write_text(tcl)
    print("27 MHz placement guide only. Do not use the guide bitstream.", flush=True)
    guide_rows, _ = run(guide, gowin, 27)
    loc = locations(guide_rows)
    if args.compact:
        loc = compact_locations(loc)
    out.mkdir()
    for folder in ("rtl", "firmware"):
        shutil.copytree(guide / folder, out / folder)
    for file in ("MuraxV4.8.44.gprj", "gw_jtag.v", "MuraxJtag.v"):
        shutil.copy2(guide / file, out / file)
    for image in guide.glob("MuraxJtag.v*.bin"):
        shutil.copy2(image, out / image.name)
    shutil.copy2(guide / PNR / "MuraxV4.posp", out / "ref.posp")
    (out / TCL).write_text(tcl.replace("run all", "set_option -inc ref.posp\nrun all"))
    (out / CST).write_text((guide / CST).read_text().rstrip() + "\n" + "\n".join(loc) + "\n")
    # Model only the system clock at 25 MHz. The board PLL is unchanged.
    (out / SDC).write_text(sdc.replace("sys_clk -period 37.037", "sys_clk -period 40.000")
                          .replace("models 27 MHz", "models 25 MHz"))
    rows, total = run(out, gowin, 25)
    if locations(rows) != loc:
        raise RuntimeError("The 25 MHz run did not preserve the requested logic placement")
    if args.compact and (sum(bool(row[4]) for row in rows) > 181 or total > 331):
        raise RuntimeError("Compact placement missed the 181 CPU / 331 board CLS targets")
    print("PASS 25 MHz phased STA. The board PLL still outputs 27 MHz.")


if __name__ == "__main__":
    main()
