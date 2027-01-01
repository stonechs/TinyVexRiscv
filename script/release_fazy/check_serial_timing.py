"""Audit the Gowin report after an Atto -SerialTiming build."""
import argparse
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("design", type=Path)
args = parser.parse_args()
report = (args.design / "impl/pnr/MuraxV4_tr_content.html").read_text(encoding="utf-8")
rules = Path(__file__).with_name("atto_serial.sdc").read_text().splitlines()
# Gowin repeats headers in later sections. Use the first timing path table.
tables = {}
for section in report.split("<h4>Timing Path Constraint[")[1:]:
    header, _, body = section.partition("</h4>")
    tables.setdefault(header.split("]: ", 1)[-1], body[:2400])

if len(rules) != 14:
    raise SystemExit("Expected seven setup/hold pairs in atto_serial.sdc")
if 'rvcHalf' in (args.design / "MuraxJtag.v").read_text():
    rules += [r.replace('ram_ram_*/DO*', 'rvcHalf*/Q') for r in rules if 'ram_ram_*/DO*' in r]
    if len(rules) != 26:
        raise SystemExit("Expected six additional RVC selector pairs")
errors = []
for mode in ("Setup", "Hold"):
    match = re.search(r"Numbers of " + mode + r" Violated Endpoints</td>\s*<td>(\d+)", report)
    if not match or int(match[1]):
        errors.append(mode + " missing or violated")

for setup, hold in zip(rules[::2], rules[1::2]):
    key = setup.split(" -setup")[0]
    if not all(rule in tables for rule in (setup, hold)):
        errors.append("Missing rule: " + key)
        continue
    # C[0] is at least four characters. Exclude CE and CLK from the
    # exception and require the generated DSP to have no preload port.
    if "/upper/C" in key:
        rtl = (args.design / "MuraxJtag.v").read_text()
        if "/upper/C???*}" not in key or "savedImm" in rtl or "preload" in rtl or not re.search(
                r"\.advance\s*\(execute_arbitration_isFiring\s*\)", rtl):
            errors.append("Unsafe DSP C exception: " + key)
    rows = [re.findall(r"<td>([^<>]*)</td>", tables[rule]) for rule in (setup, hold)]
    if any("No timing paths to report!" in tables[rule] for rule in (setup, hold)):
        errors.append("Missing timing path: " + key)
        continue
    edges = ["sys_clk:[F]", "sys_clk:[R]"] if "instructionRam" in key else ["sys_clk:[R]", "sys_clk:[F]"]
    if any(row[5:7] != edges or float(row[0]) < 0 for row in rows):
        errors.append("Check launch/capture or slack: " + key)
        continue
    print("Setup", rows[0][0], "Hold", rows[1][0], "ns", key)
if errors:
    raise SystemExit("\n".join(errors))
