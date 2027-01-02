"""Map a board build to Nangate45, SAED32 RVT SS or SKY130 HD, with and without RF."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import sys

LOCAL = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache"))
LIBRARIES = {
    "nangate45": {
        "file": "NangateOpenCellLibrary_typical.lib",
        "sha256": "8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1",
        "nand2": "NAND2_X1",
    },
    "saed32": {
        "file": "saed32rvt_ss0p75v125c.lib",
        "sha256": "a2f46b410985e5b9993c45723969cfc9cd171f429ae1156e74bff1c087fef1c1",
        "nand2": "NAND2X1_RVT",
        "min_nand2": "NAND2X0_RVT",
    },
    "sky130": {
        "file": "sky130_fd_sc_hd__tt_025C_1v80.lib",
        "sha256": "ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9",
        "nand2": "sky130_fd_sc_hd__nand2_1",
        # OpenROAD sky130hd excludes probe and multi-power-domain cells.
        "exclude_prefixes": ("sky130_fd_sc_hd__probe", "sky130_fd_sc_hd__lpflow_"),
    },
}
DC_SOURCES = ("c2-dc", "c2-bdd-sta")
GE_SOURCES = ("c2-ge", *DC_SOURCES)
CPU = "VexRiscv"
TOP = "murax_tangnano4k_jtag"
MACROS = {"SP": 6, "GW_JTAG": 1, "PLLVR": 1}
INPUTS = ["MuraxJtag.v", "MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin",
          "gw_jtag.v", "rtl/jtag_user1_word_loader_ram.v",
          "rtl/jtag_user1_word_loader_sync_ip.v", "rtl/top.v"]


TECH_ROOT = Path(__file__).resolve().parents[2] / "third_party" / "asic"


def library_path(tech, override=None):
    """Explicit option, environment, worktree then old machine-local cache."""
    name = LIBRARIES[tech]["file"]
    explicit = override or os.environ.get(tech.upper() + "_LIB")
    if explicit:
        return Path(explicit)
    local = TECH_ROOT / tech / name
    legacy = LOCAL / "Vex" / tech / name
    return local if local.is_file() or not legacy.is_file() else legacy


def saed_abc_view(data, work):
    # ABC cannot read this library's compact CCS timing tables. Strip timing
    # only for ABC. dfflibmap, stat and the independent audit use the original.
    skip = re.compile(rb"\s*(base_curves|timing)\s*\(")
    depth = 0
    with (work / "comb.lib").open("wb") as out:
        for line in data.splitlines(keepends=True):
            if not depth and not skip.match(line):
                out.write(line)
                continue
            depth += line.count(b"{") - line.count(b"}")
    digest = hashlib.sha256((work / "comb.lib").read_bytes()).hexdigest()
    if depth or digest != "88d82584d207e7d045090d7e3af28395ecd810fcada0c1d1b07bc394ea159421":
        raise ValueError("Unexpected SAED32 ABC view")
    script = work / "map.ys"
    text = script.read_text(encoding="utf-8")
    script.write_text(text.replace("abc -liberty cells.lib", "abc -liberty comb.lib"),
                      encoding="utf-8")


def stage(build, lib, work, tech, source="rtl"):
    sha256 = LIBRARIES[tech]["sha256"]
    data = lib.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError(f"Unexpected Liberty SHA-256 for {lib}, expected {sha256}")
    (work / "cells.lib").write_bytes(data)
    hashes = {}
    for name in (["D6.v", "gw_jtag.v"] if source == "d6" else INPUTS):
        src = (build / name).read_bytes()
        hashes[name] = hashlib.sha256(src).hexdigest()
        (work / Path(name).name).write_bytes(src)

    script = Path(__file__).with_suffix(".ys").read_text(encoding="utf-8")
    if tech == "nangate45" and source == "c2-bdd-sta":
        # Mapping B: keep opt -fast and opt_hier unchanged.
        script = re.sub(r"(?m)^opt$", "opt -full", script)
    if source == "d6":
        from d6_area import prepare
        script = prepare(work, script)
    else:
        # proc_dff needs the asynchronous reset separate from the clocked lock check.
        top = work / "top.v"
        text = top.read_text(encoding="utf-8")
        text = text.replace("if (!reset_n || !pll_lock) reset_sync <= 2'b00;",
                            "if (!reset_n) reset_sync <= 2'b00;\n"
                            "        else if (!pll_lock) reset_sync <= 2'b00;")
        top.write_text(text, encoding="utf-8")
    (work / "map.ys").write_text(script, encoding="utf-8")
    if tech == "saed32":
        saed_abc_view(data, work)
    if prefixes := LIBRARIES[tech].get("exclude_prefixes"):
        script = work / "map.ys"
        mapper = "abc -liberty cells.lib"
        flags = "".join(f" -dont_use {prefix}*" for prefix in prefixes)
        text = script.read_text(encoding="utf-8")
        script.write_text(text.replace(mapper, mapper + flags), encoding="utf-8")
    return hashes


def check_rf(work):
    modules = json.loads((work / "logic_netlist.json").read_bytes())["modules"]
    memories = [c for c in modules[CPU]["cells"].values() if c["type"] == "$mem_v2"]
    if len(memories) != 1:
        raise ValueError(f"Expected one CPU register file, found {len(memories)}")
    rf = memories[0]
    shape = [int(rf["parameters"][key], 2) for key in ("SIZE", "WIDTH", "RD_PORTS", "WR_PORTS")]
    if shape != [32, 32, 2, 1]:
        raise ValueError(f"Review the RF area boundary, found {rf['type']} {shape}")


def measure(stat, areas, flip_flops, expected, library):
    counts = stat["num_cells_by_type"]
    forbidden = [k for k in counts if k.startswith(library.get("exclude_prefixes", ()))]
    if forbidden:
        raise ValueError(f"Excluded library cells still in mapped netlist: {forbidden}")
    # stat includes hierarchy markers and black boxes as well as priced cells.
    extra = {k: n for k, n in counts.items() if k not in areas and k != "$scopeinfo"}
    if extra != expected:
        raise ValueError(f"Unexpected unpriced cells: {extra}, expected {expected}")
    cells = {k: n for k, n in counts.items() if k in areas}
    total = sum(areas[k] * n for k, n in cells.items())
    if abs(total - stat["area"]) > 1e-5 or total <= 0:
        raise ValueError(f"Liberty sum {total} disagrees with Yosys area {stat['area']}")
    seq = stat["sequential_area"]
    ff_area = sum(areas[k] * n for k, n in cells.items() if k in flip_flops)
    if abs(seq - ff_area) > 1e-5:
        raise ValueError(f"Review sequential cells: FF sum {ff_area}, Yosys area {seq}")
    # Use the smallest NAND2 in each library for all displayed GE values.
    unit = areas[library.get("min_nand2", library["nand2"])]
    row = {"cells": sum(cells.values()), "area_um2": round(total, 3),
           "combinational_ge": round((total - seq) / unit, 2),
           "sequential_ge": round(seq / unit, 2), "total_ge": round(total / unit, 2),
           "sequential_um2": round(seq, 3), "combinational_um2": round(total - seq, 3),
           "nand2_ge": round(total / areas[library["nand2"]], 2)}
    if "min_nand2" in library:
        row["min_nand2_ge"] = round(total / areas[library["min_nand2"]], 2)
    return row


def report(work, hashes, library):
    check_rf(work)
    # Independently verify stat -liberty using the pinned library's cell areas.
    areas = {}
    # SKY130 has library-prefixed cell names. Use Liberty's ff group for all libraries.
    flip_flops = set()
    ff_re = re.compile(r"\s*ff\s*\(")
    cell_re = re.compile(r'\s*cell\s*\(\s*"?(\w+)"?\s*\)')
    area_re = re.compile(r"\s*area\s*:\s*([\d.]+)\s*;")
    name = None
    with (work / "cells.lib").open(encoding="utf-8") as stream:
        for line in stream:
            if match := cell_re.match(line):
                name = match[1]
            elif name and ff_re.match(line):
                flip_flops.add(name)
            elif name and (match := area_re.match(line)):
                areas[name] = float(match[1])
    nand2 = library["nand2"]
    result = {"liberty_sha256": library["sha256"], "inputs_sha256": hashes,
              "excluded_board_macros": MACROS, "nand2_um2": areas[nand2]}
    if "exclude_prefixes" in library:
        result.update(liberty=library["file"], nand2=nand2,
                      excluded_cell_prefixes=library["exclude_prefixes"])
    if "min_nand2" in library:
        result.update(liberty=library["file"], nand2=nand2, min_nand2=library["min_nand2"],
                      min_nand2_um2=areas[library["min_nand2"]], abc_timing_tables=False)
    for mode in ("logic", "with_rf"):
        stat = json.loads((work / f"{mode}.json").read_bytes())
        result["yosys"] = stat["creator"]
        modules = stat["modules"]
        if set(modules) != {"\\" + CPU, "\\" + TOP}:
            raise ValueError(f"Unexpected hierarchy: {list(modules)}")
        rf = {"$mem_v2": 1} if mode == "logic" else {}
        result[mode] = {
            "cpu": measure(modules["\\" + CPU], areas, flip_flops, rf, library),
            "soc": measure(stat["design"], areas, flip_flops, {**rf, **MACROS, CPU: 1}, library),
        }
    return result


E_POST = "mfsmap -a -R 3 -S 4 -F 40 -e -z -v"


def profiles(also_epost=False, release=False):
    return ("default", "E_post") if also_epost or release else ("default",)


def recipe(tech, source, profile):
    from ge_map import DEFAULT
    from ge_sat import recipes
    if source in GE_SOURCES:
        name = "k4_depth_full" if tech == "nangate45" else "k5_area_full"
        script = dict(recipes())[name]
    else:
        name, script = "yosys_default", DEFAULT
    if profile == "E_post":
        return name + "_E_post", script + "; " + E_POST
    return name, script


def select_source(build, source):
    if source != "auto":
        return source
    manifest = build / "intermediate/manifest.json"
    info = json.loads(manifest.read_bytes()) if manifest.exists() else {}
    if info.get("f2", {}).get("variant") == "S36":
        return "c2-bdd-sta"
    if not manifest.exists() and not (build / "D6.v").exists():
        # A stand-alone Scala build has no FPGA manifest. Only auto-select
        # the known PC13, IRQ-off C2 input, never infer it from a path name.
        rtl = build / "MuraxJtag.v"
        if rtl.is_file():
            seed = Path(__file__).resolve().parents[1] / "fpga/rvc_d6_rtl.json"
            if seed.is_file() and hashlib.sha256(rtl.read_bytes()).hexdigest() == json.loads(seed.read_bytes())["sha256"]:
                return "c2-bdd-sta"
    if (build / "F2.v").exists() or "f2" in info:
        return "c2-ge"
    if (build / "D6.v").exists() or manifest.exists():
        return "d6"
    return "rtl"


def prepare_dc(work, env, source, report):
    tool = Path(__file__).with_name("c2_dc.py")
    cmd = [sys.executable, "-B", tool, work]
    if source == "c2-bdd-sta":
        cmd.append("--bdd-sta")
        if report:
            cmd.extend(["--bdd-sta-report", report])
    subprocess.run(cmd, env=env, check=True)
    dc = work / "rvc_dc"
    for src in work.glob("MuraxJtag.v*"):
        shutil.copy2(src, dc / src.name)
    return json.loads((dc / "care.json").read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--tech", choices=LIBRARIES, default="nangate45")
    parser.add_argument("--lib", type=Path)
    parser.add_argument("--skip-if-missing", action="store_true",
                        help="Allow a board build without the optional local SAED32 library")
    parser.add_argument("--source", choices=("auto", "rtl", "d6", *GE_SOURCES), default="auto",
                        help="S36 defaults to c2-bdd-sta. c2-dc keeps X masks, c2-ge bypasses masks, rtl uses plain RTL.")
    parser.add_argument("--bdd-sta-report", type=Path, help="Prior Nangate45 area.json for BDD input ordering")
    parser.add_argument("--out", type=Path, help="Output root instead of the build folder")
    parser.add_argument("--also-epost", action="store_true", help="Also run SAED32 post-map optimization")
    parser.add_argument("--release", action="store_true", help="Require both SAED32 profiles for release")
    parser.add_argument("--no-repair", action="store_true", help="Nangate45: retain the raw Yosys mapping")
    sta = parser.add_mutually_exclusive_group()
    sta.add_argument("--no-sta", action="store_true", help="Skip Nangate45 OpenSTA, keep area repair")
    sta.add_argument("--require-sta", action="store_true", help="Fail if no OpenSTA runner is configured")
    sta.add_argument("--sram-sweep", action="store_true", help="Require OpenSTA and compare five RAM delay models")
    args = parser.parse_args()
    if args.tech != "nangate45" and (args.no_repair or args.no_sta or args.require_sta or args.sram_sweep):
        parser.error("Drive repair and OpenSTA options apply to Nangate45 only.")
    if args.tech == "nangate45" and not __debug__:
        parser.error("Nangate45 repair requires Python assertions.")
    if args.also_epost or args.release:
        if args.tech != "saed32":
            parser.error("Select --tech saed32 for the E_post comparison.")
        if not __debug__:
            parser.error("E_post requires Python assertions for equivalence checks.")
    source = select_source(args.build, args.source)
    if args.bdd_sta_report and source != "c2-bdd-sta":
        parser.error("--bdd-sta-report requires c2-bdd-sta")
    if source in GE_SOURCES and not __debug__:
        parser.error("C2 GE mapping requires Python assertions for the SAT and CEC checks.")
    if source == "d6" and (args.release or args.also_epost):
        parser.error("E_post supports only RTL and C2 GE builds.")
    if source == "d6" and not (args.build / "D6.v").is_file():
        parser.error("Missing D6.v in D6 build. Use --source rtl only for an explicit RTL comparison.")
    if source == "d6" and (args.require_sta or args.sram_sweep):
        parser.error("Legacy D6 has no hierarchical CPU timing interface. Use --source rtl.")
    print("ASIC source:", source, args.build, flush=True)
    library = LIBRARIES[args.tech]
    lib = library_path(args.tech, args.lib)
    if args.skip_if_missing and (args.tech != "saed32" or args.also_epost or args.release):
        parser.error("--skip-if-missing only applies to optional default SAED32 evaluation.")
    if not lib.is_file() and args.skip_if_missing and not args.lib and not os.getenv("SAED32_LIB"):
        print(f"Optional SAED32 library missing at {lib}. Skipping SAED32. See docs/environment.md.")
        return
    if not lib.is_file():
        parser.error(f"Missing {lib}. See docs/environment.md for {args.tech} setup.")
    out = (args.out or args.build).resolve() / args.tech
    baseline = None
    for profile in profiles(args.also_epost, args.release):
        target = out if profile == "default" else out / profile
        current = evaluate(args, source, library, lib, target, profile)
        if baseline is not None and current["inputs_sha256"] != baseline["inputs_sha256"]:
            raise ValueError("Input files changed during the profile comparison")
        baseline = current


def nangate_drive(args, lib, work, result, env):
    """Preserve Yosys results and publish the post-repair area in the usual fields."""
    tool = Path(__file__).resolve().parent
    vm = Path(env.get("STA_VM_DIR", tool.parents[1]/"build/vm")).resolve()
    env.update(STA_VM_DIR=str(vm), NANGATE45_LIB=str(lib.resolve()))
    if env.get("STA_NATIVE"):
        env["STA_NATIVE"] = shutil.which(env["STA_NATIVE"],path=env["PATH"]) or env["STA_NATIVE"]
    elif not (vm/"qemu/qemu-system-x86_64.exe").is_file():
        sta = shutil.which("sta",path=env["PATH"])
        if sta:
            env["STA_NATIVE"] = sta
    available = bool(env.get("STA_NATIVE")) or (vm/"qemu/qemu-system-x86_64.exe").is_file()
    if (args.require_sta or args.sram_sweep) and not available:
        raise RuntimeError("OpenSTA unavailable. See docs/environment.md for STA_NATIVE or sta_prepare.py.")
    run_sta = available and not args.no_sta
    if not run_sta and not args.no_sta:
        print("OpenSTA unavailable. Area repair still enabled unless --no-repair. See docs/environment.md.")
    command = [sys.executable, "-B", tool/"drive45.py", work]
    if run_sta:
        command.append("--sta")
    if args.sram_sweep:
        command.append("--sweep")
    if args.no_repair:
        command.append("--no-repair")
    (work/"raw_area.json").write_text(json.dumps(result, indent=2)+"\n")
    subprocess.run(command, check=True, env=env)
    report = json.loads((work/"drive/summary.json").read_bytes())
    result["drive"] = dict(repair=not args.no_repair, sta=run_sta, sweep=args.sram_sweep,
                           netlists="drive", default_model="default" if run_sta else None,
                           driver_sha256=hashlib.sha256((tool/"sram45_dout.lib").read_bytes()).hexdigest(),
                           views=report)
    for mode, views in report.items():
        for scope, view in views.items():
            row = result[mode][scope]
            # Clones, stronger gates and buffers are all combinational.
            total = view["area_um2"]
            comb = total-row["sequential_um2"]
            row.update(area_um2=total, cells=view["cells"], combinational_um2=round(comb,3),
                       combinational_ge=round(comb/result["nand2_um2"],2),
                       total_ge=view["total_ge"], nand2_ge=view["total_ge"])
            if run_sta:
                timing = view["timing"]
                print(f"{mode} {scope} Nangate45 {timing['models']['default']['mhz']:.3f} MHz, "
                      f"removal violations {timing['removal']}, unconstrained {timing['unconstrained']}, "
                      f"slew violations {timing['slew_pins']}. Pre-layout, not signoff.")


def evaluate(args, source, library, lib, out, profile):
    print("Profile:", profile, flush=True)
    out.mkdir(exist_ok=True, parents=True)
    env = os.environ.copy()
    suite = Path(env.get("OSS_CAD_SUITE", LOCAL / "oss-cad-suite"))
    if suite.is_dir():
        env["PATH"] = os.pathsep.join([str(suite / "bin"), str(suite / "lib"), env["PATH"]])
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        hashes = stage(args.build, lib, work, args.tech, source)
        if source in DC_SOURCES:
            care = prepare_dc(work, env, source, args.bdd_sta_report)
        if source in GE_SOURCES or profile == "E_post":
            from ge_map import configure, cec
            choice, script = recipe(args.tech, source, profile)
            configure(work, args.tech, script, fa=source in GE_SOURCES)
        log = out / "yosys.log"
        with log.open("wb") as stream:
            yosys = shutil.which("yosys", path=env["PATH"]) or "yosys"
            run = subprocess.run([yosys, "-Q", "-s", "map.ys"], cwd=work, env=env,
                                 stdout=stream, stderr=subprocess.STDOUT)
        if run.returncode:
            raise SystemExit(f"Yosys failed ({run.returncode}), see {log}")
        result = report(work, hashes, library)
        result["source"] = source
        result["profile"] = profile
        if source in DC_SOURCES:
            result["rvc_dc"] = care
            dc = work / "rvc_dc"
            for f in [*dc.glob("MuraxJtag.v*"), dc/"care.json", dc/"proof/compare.log", dc/"proof/progress.log"]:
                dest = out / f.relative_to(work)
                dest.parent.mkdir(parents=True, exist_ok=True)
                f.replace(dest)
            print("RVC consumer SAT passed. Free bit/encoding pairs:",
                  sum(row["consumer_dc"] for row in care["fields"]))
        if source not in GE_SOURCES and profile == "E_post":
            cec(work, set())
            result.update(script=script, recipe=choice, full_adders=False, cec=True)
            for name in ("cec.log", "area.abc"):
                (work/name).replace(out/name)
        if source in GE_SOURCES:
            cec(work, set())
            result.update(script=script, recipe=choice, full_adders=True, cec=True,
                          adapted_sha256=hashlib.sha256((work/"MuraxJtag.v").read_bytes()).hexdigest())
            for name in ("fa_proof.log", "cec.log", "area.abc", "fa.v", "MuraxJtag.v"):
                (work/name).replace(out/name)
        if source == "d6":
            adapted = work / "d6_asic.v"
            result["adapted_sha256"] = hashlib.sha256(adapted.read_bytes()).hexdigest()
            adapted.replace(out / adapted.name)
        if args.tech == "saed32" and source != "d6":
            from saed_timing import timing
            data = timing(work/"logic_netlist.json", lib)
            data.update(profile=profile, inputs_sha256=hashes, liberty_sha256=library["sha256"])
            (work/"timing.json").write_text(json.dumps(data, indent=2)+"\n")
            for name in ("timing.json", "logic_netlist.json"):
                (work/name).replace(out/name)
            result["timing"] = {scope: {k:data[scope][k] for k in
                ("setup_mhz","critical","min_hold_ns","extrapolated")} for scope in ("cpu","soc")}
        if args.tech == "nangate45":
            if source == "d6":
                print("Legacy D6 flat netlist: raw area only, drive repair unavailable.")
                result["drive"] = {"repair": False, "sta": False, "reason": "legacy D6"}
            else:
                nangate_drive(args, lib, work, result, env)
                for name in ("raw_area.json", "logic_netlist.json", "with_rf_netlist.json"):
                    (work/name).replace(out/name)
                for f in (work/"drive").rglob("*"):
                    if f.is_file() and f.name not in ("cells.lib","drive.cpio","mapped.json","area.json"):
                        dest = out/f.relative_to(work)
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        f.replace(dest)
        (work / "area.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        for name in ("logic.json", "with_rf.json", "area.json"):
            (work / name).replace(out / name)
    print(result["yosys"], library["file"], "GE reference", library.get("min_nand2", library["nand2"]))
    if result.get("abc_timing_tables") is False:
        print("ABC area mapping used a view without CCS timing tables.")
    for scope, t in result.get("timing", {}).items():
        print(f"{scope} SAED32 estimate (RF macro): {t['setup_mhz']:.2f} MHz "
              f"{t['critical']}, 25 MHz hold {t['min_hold_ns']:+.3f} ns, "
              f"{t['extrapolated']} loads outside tables. Not signoff.")
    for mode in ("logic", "with_rf"):
        for scope, row in result[mode].items():
            print(f"{mode:8} {scope:3} {row['total_ge']:10.0f} GE "
                  f"({row['combinational_ge']:.0f} comb, {row['sequential_ge']:.0f} seq)")
    print("Excluded: 6 SP, GW_JTAG, PLLVR. Logic also excludes the 32x32 RF.")
    print(out / "area.json")
    return result


if __name__ == "__main__":
    main()
