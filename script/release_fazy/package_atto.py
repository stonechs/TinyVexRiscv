"""Package Atto builds, including the two Gowin projects for V7.1.18."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
RF = "MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin"
PROJECT = "MuraxV4.8.44.gprj"
HOST = Path("tools/jtag_port/host")


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(folder):
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    (folder / "SHA256SUMS.txt").write_bytes("".join(
        f"{checksum(p)}  {p.relative_to(folder).as_posix()}\n" for p in files
    ).encode())


def project(out, irq, version, *, compressed=False):
    name = f"AttoV{version}" + ("_RVC" if compressed else "_IRQ" if irq else "")
    prefix = "v" + version.replace(".", "") + "_socdsp0"
    src = ROOT / "build" / (prefix + ("_rv32c" if compressed else "_irq" if irq else "") + "_soc")
    pnr = src / "impl/pnr"
    timing = (pnr / "MuraxV4_tr_content.html").read_text(encoding="utf-8", errors="replace")
    lines = " ".join(re.sub(r"<[^>]+>", " ", timing).split())
    freq = re.search(r"sys_clk 27\.000\(MHz\) ([\d.]+)\(MHz\)", lines)
    if not freq or float(freq[1]) < 27 or any(
        f"Numbers of {kind} Violated Endpoints 0" not in lines for kind in ("Setup", "Hold")
    ):
        raise ValueError(f"{name}: check timing report")
    out.mkdir()
    shutil.copyfile(src / PROJECT, out / f"{name}.gprj")
    for node in ET.parse(src / PROJECT).findall("./FileList/File"):
        path = Path(node.attrib["path"])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(path)
        (out / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src / path, out / path)
    for path in (src / "rtl").glob("*-LICENSE.txt"):
        shutil.copyfile(path, out / "rtl" / path.name)
    for path in ("rtl/top.v", "rtl/murax_tangnano4k_jtag.cst"):
        if ("irq_pin" in (out / path).read_text()) != irq:
            raise ValueError(f"{name}: wrong IRQ configuration in {path}")
    if version == "7.1.18":
        rtl = (out / "MuraxJtag.v").read_text()
        if ("module RvcCut(" in rtl) != compressed:
            raise ValueError(f"{name}: unexpected RVC configuration")
        if compressed:
            original = ROOT / "build" / f"{prefix}_rv32c_readable_soc" / "MuraxJtag.v"
            # Check that the reference actually produced the shipped synthesis input.
            cover = (ROOT / "src/fazy/scala/FazyRvcB300.scala").read_text().split('"""')[1]
            signal = "FazyFetch_iBusRsp_output_payload_rsp_inst"
            expected, count = re.subn(
                rf"^  assign {signal} = [^;\n]+;$",
                "  wire [31:0] rvcMapped;\n"
                "  RvcCut rvcCut(iBus_rsp_payload_inst,rvcMapped);\n"
                f"  assign {signal} = rvcMapped;",
                original.read_text(), flags=re.M)
            if count != 1 or expected + cover != rtl:
                raise ValueError("Readable RTL does not match the b300 synthesis input")
            shutil.copyfile(original, out / "MuraxJtag_original.v")
    shutil.copyfile(src / RF, out / RF)
    shutil.copy2(pnr / "MuraxV4.fs", out / f"{name}.fs")
    tcl = (src / "build_gowin.tcl").read_text()
    if f"open_project {PROJECT}" not in tcl or "set_option -route_option 2" not in tcl:
        raise ValueError(f"{name}: check Gowin project and route option")
    (out / "build_gowin.tcl").write_text(tcl.replace(PROJECT, name + ".gprj"), encoding="ascii")
    (out / "firmware").mkdir()
    for test in ("coremark", "dhrystone_100"):
        image = Path("firmware") / (test + ".bin")
        if checksum(src / image) != checksum(ROOT / "src/firmware/fazy" / image.name):
            raise ValueError(f"Stale firmware: {image}")
        shutil.copyfile(src / image, out / image)
    (out / HOST).mkdir(parents=True)
    for file in ("ftdi_transport.py", "tangnano4k_d2xx_user1_scan.py",
                 "murax_jtag_load.py", "murax_read_results.py"):
        shutil.copyfile(ROOT / "script/jtag_port/host" / file, out / HOST / file)
    template = ROOT / "dist/V2.9.3/program_fpga_sram.ps1"
    program = template.read_text(encoding="utf-8-sig").replace("MuraxV2.9.3.fs", name + ".fs")
    if name + ".fs" not in program:
        raise ValueError("Unexpected programming script template")
    (out / "program_fpga_sram.ps1").write_text(program, encoding="utf-8")
    (out / "download_dhrystone.ps1").write_text("""param(
    [string]$Image = (Join-Path $PSScriptRoot 'firmware/dhrystone_100.bin'),
    [string]$Python = 'python',
    [int]$Channel = 0,
    [string]$Ftd2xx = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/Programmer/bin/ftd2xx.dll'
)
$ErrorActionPreference = 'Stop'
& $Python -B "$PSScriptRoot/tools/jtag_port/host/murax_jtag_load.py" $Image --memory-bytes 12288 --channel $Channel --ftd2xx $Ftd2xx --log "$PSScriptRoot/logs/load.log"
if ($LASTEXITCODE -ne 0) { throw 'RAM download failed' }
""", encoding="utf-8")
    pin = ("启用电平中断，irq_pin 为 23 脚，LVCMOS18，下拉。接线前核对板卡电压和引脚，中断保持至被接受。"
           if irq else "默认版未引出外部中断。")
    if compressed:
        pin = ("外部中断关闭。MuraxJtag.v 是 b300 综合输入。MuraxJtag_original.v 是 SpinalHDL 生成的化简前版本，"
               "仅供对照，不能与 MuraxJtag.v 同时加入工程。可读版 26.827 MHz，未满足 27 MHz。"
               "b300 支持 C.NOP，C.EBREAK 等未支持编码可能跳转或写回。")
    (out / "README.md").write_text(f"""# Atto V{version} · Tang Nano 4K · {"RV32C b300" if compressed else "IRQ" if irq else "默认版"}

器件 GW1NSR-LV4CQN48PC6/I5，系统时钟 27 MHz，布线 Fmax {freq[1]} MHz。{pin}
指令 RAM 8 KiB，数据 RAM 4 KiB。地址越界检查关闭，越界访问可能发生地址镜像。未上板验证。

## 重建

解压后在工程目录用 Gowin Education 1.9.11.03 执行以下命令。无需 Scala 或 sbt。
工程为 {name}.gprj，顶层 murax_tangnano4k_jtag。保留同目录的 {RF}。
Tcl 设置 SystemVerilog 2017、布局选项 2 和布线选项 2。新位流在 impl/pnr 下，随包位流为 {name}.fs。

    gw_sh.exe build_gowin.tcl

## 单板操作

以下步骤按需手动执行。先检查连接，第二条命令会写入并校验 FPGA 配置 SRAM，不写 Flash。
默认使用 C:/Gowin 下的 Education 1.9.11.03。可用 -Programmer 指定 programmer_cli.exe。

    ./program_fpga_sram.ps1 -CheckOnly
    ./program_fpga_sram.ps1

下载脚本使用 Python 3.10+ 和 D2XX，写入 CPU RAM，回读校验后释放 CPU。
默认运行 Dhrystone 100 次。运行 CoreMark 时将下载命令换成 ./download_dhrystone.ps1 -Image ./firmware/coremark.bin。
程序完成后再读结果。读取会通过 USER1 让 CPU 保持复位，从数据 RAM 0x2000 取回状态、周期和详情。
成功状态为 0x80000000。给读取命令追加 --resume 会让 CPU 从复位重新运行。

    ./download_dhrystone.ps1
    python -B tools/jtag_port/host/murax_read_results.py

自定义 D2XX 路径时，下载用 -Ftd2xx，读取用 --ftd2xx。SHA256SUMS.txt 仅覆盖本工程的原始交付文件。
""", encoding="utf-8")
    manifest(out)
    return name


def archive_tree(folder, target, bitstream):
    stamp = ZipInfo.from_file(bitstream).date_time
    with ZipFile(target, "x") as archive:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                entry = ZipInfo(path.relative_to(folder).as_posix(), stamp)
                archive.writestr(entry, path.read_bytes(), ZIP_DEFLATED)


def dual_package(stage, assets, version):
    folder = stage / "default"
    folder.mkdir()
    for profile in ("RV32I", "RV32C"):
        name = project(folder / profile, False, version, compressed=profile == "RV32C")
        shutil.copyfile(folder / profile / f"{name}.fs", assets / f"{name}.fs")
    (folder / "README.md").write_text(f"""# Atto V{version} · Tang Nano 4K

| 目录 / Project | FPGA bitstream | 整机 / SoC CLS | Fmax |
|---|---|---:|---:|
| RV32I · 默认 / Default · Zmmul | AttoV{version}.fs | 327 | 33.250 MHz |
| RV32C · b300 · Zmmul | AttoV{version}_RVC.fs | 416 | 27.060 MHz |

进入所选目录，用 Gowin Education 1.9.11.03 运行 gw_sh.exe build_gowin.tcl。
两个工程都只编译本目录的 MuraxJtag.v。RV32C/MuraxJtag_original.v 为化简前的对照文件。
请勿将两个版本同时加入工程。参见各目录 README.md。两个版本均关闭中断，未上板验证。

Run gw_sh.exe build_gowin.tcl inside the selected directory. Each project uses its own
MuraxJtag.v. RV32C/MuraxJtag_original.v is the pre-optimization reference only.
Do not compile both files together. The reference misses 27 MHz. C.NOP is supported.
Unsupported encodings such as C.EBREAK can branch or write back. Interrupts are off.
Neither bitstream has been tested on hardware.
""", encoding="utf-8")
    manifest(folder)
    archive_tree(folder, assets / f"AttoV{version}.zip", folder / "RV32I" / f"AttoV{version}.fs")


def package(output, version):
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        assets = stage / "release"
        assets.mkdir()
        if version == "7.1.18":
            dual_package(stage, assets, version)
        else:
            for irq in ((False, True) if version == "7.0.0" else (False,)):
                folder = stage / ("irq" if irq else "default")
                name = project(folder, irq, version)
                bitstream = folder / f"{name}.fs"
                shutil.copyfile(bitstream, assets / bitstream.name)
                archive_tree(folder, assets / f"{name}.zip", bitstream)
        manifest(assets)
        if version == "7.0.0":
            (stage / "irq").rename(stage / "default/irq")
        assets.rename(stage / "default/release")
        (stage / "default").rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=("7.0.0", "7.0.1", "7.0.2", "7.0.3", "7.0.4", "7.0.5", "7.0.6", "7.0.7", "7.0.8", "7.0.9", "7.0.10", "7.0.11", "7.0.12", "7.0.13", "7.1.0", "7.1.1", "7.1.2", "7.1.3", "7.1.4", "7.1.5", "7.1.6", "7.1.7", "7.1.8", "7.1.9", "7.1.10", "7.1.11", "7.1.12", "7.1.13", "7.1.14", "7.1.15", "7.1.16", "7.1.17", "7.1.18"), default="7.1.18")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    package((args.output or ROOT / "dist" / f"V{args.version}").resolve(), args.version)
