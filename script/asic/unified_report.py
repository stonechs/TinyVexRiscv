"""Collect matched routed resources and standard cell GE, refusing mixed inputs."""
import csv
import hashlib
import json
from pathlib import Path
import sys

from phase_stats import HEADER, stats, SDC
from nangate45 import LIBRARIES


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def collect(root, d6):
    keys = ["A", "split", "exact", "C", "D", "E", "F", "G", "reuse", "D6"]
    for key in keys:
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
    root, d6 = map(Path, sys.argv[1:])
    rows = list(collect(root, d6))
    with (root/"results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
