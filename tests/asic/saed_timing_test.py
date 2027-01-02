"""Exercise SAED32 profile selection without paying for an E_post mapping."""
from contextlib import redirect_stderr, redirect_stdout
import io
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"script/asic"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"script/fpga"))
import nangate45 as area
import package_rvc
import saed_timing as timing


class Policy(unittest.TestCase):
    def invoke(self, root, *args):
        argv = ["area", str(root), "--tech", "saed32", "--lib", __file__, *args]
        with patch.object(sys, "argv", argv), patch.object(area, "evaluate") as run:
            run.return_value = {"inputs_sha256": {"rtl": "a"}}
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                area.main()
            return [call.args[-2:] for call in run.call_args_list]

    def test_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            out = root/"saed32"
            self.assertEqual(self.invoke(root), [(out, "default")])
            for flags in (["--also-epost"], ["--release"], ["--release", "--also-epost"]):
                self.assertEqual(self.invoke(root, *flags),
                                 [(out, "default"), (out/"E_post", "E_post")])
            with self.assertRaises(SystemExit):
                self.invoke(root, "--source", "d6", "--release")
            with self.assertRaises(SystemExit):
                self.invoke(root, "--tech", "sky130", "--also-epost")

    def test_recipe(self):
        for src in ("rtl", "c2-ge", "c2-dc"):
            base = area.recipe("saed32", src, "default")[1]
            self.assertNotIn("mfsmap", base)
            self.assertEqual(area.recipe("saed32", src, "E_post")[1],
                             base + "; mfsmap -a -R 3 -S 4 -F 40 -e -z -v")

    def test_release_package(self):
        payload = {"Verilog": {"f2_decoder.v": b"module decoder; endmodule"}}
        with tempfile.TemporaryDirectory() as d, patch.object(package_rvc, "assets", return_value=payload), \
                patch.object(package_rvc.subprocess, "run") as run:
            package_rvc.package(Path(d)/"normal")
            run.assert_not_called()
            package_rvc.package(Path(d)/"release", release=True)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-3:], ["--tech", "saed32", "--release"])
            self.assertTrue(run.call_args.kwargs["check"])
            run.side_effect = RuntimeError("evaluation failed")
            with self.assertRaises(RuntimeError):
                package_rvc.package(Path(d)/"failed", release=True)
            self.assertFalse((Path(d)/"failed"/"SHA256SUMS.txt").exists())


class CompactCCS(unittest.TestCase):
    def test_charge(self):
        # With a linearly declining current the midpoint time is C V ln(2) / I.
        curves = {1: [1-i/10 for i in range(1, 10)]}
        for rise in (True, False):
            params = (0, 1 if rise else -1, 0 if rise else timing.VDD, 0, 1, 1)
            self.assertAlmostEqual(timing.crossing(params, curves, 1, rise), timing.VDD*math.log(2))
            reverse = (0, 1 if rise else -1, timing.VDD if rise else 0, 1, 1, 1)
            self.assertAlmostEqual(timing.crossing(reverse, curves, 1, rise), 1-timing.VDD*math.log(2))

    def test_library(self):
        with self.assertRaisesRegex(ValueError, "revision"):
            timing.read_lib(Path(__file__), set())

    def test_edge_budgets(self):
        cpu = {"ports": {"io_mainClk": {"bits": [1]}}, "cells": {}}
        modules = {area.CPU: cpu, area.TOP: {}}
        lib = {}
        for edge, kind in (("R", "DFF"), ("F", "DFFN")):
            lib[kind] = ({}, {"Q": [("CLK", [0.0], [0.5])]}, {"setup": 0.2, "hold": 0.1})
            for i in (2, 3):
                cpu["cells"][edge+str(i)] = {"type": kind, "connections": {
                    "CLK": [1], "D": [i], "Q": [2 if edge == "R" else 3] if i == 2 else [i+4+(edge == "R")]}}
        result = timing.estimate(modules, lib, False)
        for pair in ("RR", "FF", "RF", "FR"):
            half = pair[0] != pair[1]
            self.assertAlmostEqual(result["setup"][pair]["period_ns"], 1.4 if half else 0.7)
            self.assertAlmostEqual(result["hold"][pair]["slack_ns"], 20.4 if half else 0.4)


if __name__ == "__main__":
    unittest.main()
