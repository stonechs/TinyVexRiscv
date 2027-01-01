"""Package a versioned Atto default build. V7.0.0 also includes the original IRQ build."""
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


def project(out, irq, version):
    name = f"AttoV{version}" + ("_IRQ" if irq else "")
    prefix = "v" + version.replace(".", "") + "_socdsp0"
    src = ROOT / "build" / (prefix + ("_irq" if irq else "") + "_soc")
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
    (out / "README.md").write_text(f"""# Atto V{version} · Tang Nano 4K · {"IRQ" if irq else "默认版"}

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


def package(output, version):
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        assets = stage / "release"
        assets.mkdir()
        for irq in ((False, True) if version == "7.0.0" else (False,)):
            folder = stage / ("irq" if irq else "default")
            name = project(folder, irq, version)
            shutil.copyfile(folder / f"{name}.fs", assets / f"{name}.fs")
            # Use one build timestamp so that repacking the same inputs is reproducible.
            stamp = ZipInfo.from_file(folder / f"{name}.fs").date_time
            with ZipFile(assets / f"{name}.zip", "x") as archive:
                for path in sorted(folder.rglob("*")):
                    if path.is_file():
                        entry = ZipInfo(path.relative_to(folder).as_posix(), stamp)
                        archive.writestr(entry, path.read_bytes(), ZIP_DEFLATED)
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
