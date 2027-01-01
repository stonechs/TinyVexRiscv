"""Collect matched routed resources and standard cell GE, refusing mixed inputs."""
import csv
import hashlib
import json
from pathlib import Path

from phase_stats import HEADER, stats, SDC
import sys
sys.path.append(str(Path(__file__).resolve().parents[1] / "asic"))
from nangate45 import LIBRARIES


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def collect(root, d6, *, bdd=False):
    keys = ["A", "split", "exact", "C", "D", "E", "F", "G", "reuse", "D6"]
    for key in keys:
        if key == "reuse" and bdd:
            continue
        folder = d6 if key == "D6" else root/key
        if key == "D6":
            with (d6/"routed.csv").open() as f:
                row, = list(csv.DictReader(f))
            design = "D6.v"
            source = "d6"
            assert digest(d6/"MuraxJtag.v") == digest(root/"A/MuraxJtag.v")
        else:
            for f in [SDC, SDC.with_suffix(".cst"), "build_gowin.tcl", "MuraxV4.8.44.gprj"]:
                assert digest(root/"A"/f) == digest(folder/f)
            row = dict(zip(HEADER, stats(folder), strict=True))
            design = "MuraxJtag.v"
            source = "rtl"
        assert row["audit"] == "pass" and int(row["pure_rf"]) == 10
        row["name"] = key
        row["sha256"] = digest(folder/design)
        for tech, lib in LIBRARIES.items():
            areas = json.loads((folder/tech/"area.json").read_text())
            assert areas["source"] == source and areas["liberty_sha256"] == lib["sha256"]
            assert areas["inputs_sha256"][design] == row["sha256"]
            for mode in ("logic", "with_rf"):
                for scope in ("cpu", "soc"):
                    row[f"{tech}_{mode}_{scope}"] = round(areas[mode][scope]["total_ge"])
        print(key, row["pure"], row["cpu_lut"], row["lut"], row["cpu_cls"], row["cls"], flush=True)
        yield row


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("d6", type=Path)
    parser.add_argument("--bdd", action="store_true", help="Use the multilevel series without the PLA reuse variant")
    parser.add_argument("--checks", type=Path, help="Require per-stage check_<name>/results.json")
    args = parser.parse_args()
    root = args.root
    rows = list(collect(root, args.d6, bdd=args.bdd))
    if args.checks:
        for row in rows:
            key = row["name"]
            report = json.loads((args.checks/f"check_{key}"/"results.json").read_text())[key]
            tests = ["routed_iram_tb", "routed_rvc_tb"]
            if key != "D6":
                tests.extend(["rvc_iram_tb", "rvc_wrap_tb"])
            assert all(report[test].startswith("PASS ") for test in tests)
            for fw in ("o3_coremark", "o3_dhrystone_100"):
                for field in ("cycles", "elapsed"):
                    row[fw+"_"+field] = report[fw][field]

    with (root/"results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
