"""Source policy and optional end-to-end consumer SAT regression on an S36 build."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "script/asic"))
import nangate45 as ng


class Source(unittest.TestCase):
    def test_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/"MuraxJtag.v").write_text("// Unrecognized input")
            self.assertEqual(ng.select_source(p, "auto"), "rtl")
            (p/"D6.v").touch()
            self.assertEqual(ng.select_source(p, "auto"), "d6")
            (p/"intermediate").mkdir()
            f = p/"intermediate/manifest.json"
            f.write_text('{"f2":{}}')
            self.assertEqual(ng.select_source(p, "auto"), "c2-ge")
            for old in ng.GE_SOURCES:
                f.write_text(json.dumps(dict(f2=dict(variant="S36", asic=old))))
                self.assertEqual(ng.select_source(p, "auto"), "c2-bdd-sta")
                for source in ("rtl", *ng.GE_SOURCES):
                    self.assertEqual(ng.select_source(p, source), source)

    def test_launch_profile(self):
        from bdd_sta import BASE, launches
        self.assertEqual(launches(BASE), [24, 24, 16])
        self.assertFalse(launches("unknown"))
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"area.json"
            views = {}
            for view, bit in (("logic", 20), ("with_rf", 3)):
                path = {"start": f"IR_iBus_rsp_payload_inst_{bit}"}
                timing = dict(models=dict(default=path), rf_checks={"addr": path} if bit == 20 else {})
                views[view] = dict(cpu=dict(timing=timing))
            f.write_text(json.dumps(dict(inputs_sha256={"MuraxJtag.v": BASE}, drive=dict(views=views))))
            self.assertEqual(launches(BASE, f), [20, 20, 3])
            with self.assertRaisesRegex(ValueError, "different C2"):
                launches("other", f)

    def test_same_recipe(self):
        for tech in ng.LIBRARIES:
            for profile in ("default", "E_post"):
                for source in ng.DC_SOURCES:
                    self.assertEqual(ng.recipe(tech, "c2-ge", profile), ng.recipe(tech, source, profile))

    @unittest.skipUnless(os.getenv("ASIC_S36_BUILD"), "Set ASIC_S36_BUILD to run the Yosys proof")
    def test_consumer_sat(self):
        import c2_dc
        src = Path(os.environ["ASIC_S36_BUILD"])
        suite = Path(os.environ.get("OSS_CAD_SUITE", ng.LOCAL / "oss-cad-suite"))
        os.environ["PATH"] = os.pathsep.join([str(suite/"bin"), str(suite/"lib"), os.environ["PATH"]])
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for f in src.glob("MuraxJtag.v*"):
                shutil.copy2(f, d/f.name)
            rtl = d/"MuraxJtag.v"
            gold = rtl.read_text()
            self.assertEqual(ng.select_source(d, "auto"), "c2-bdd-sta")
            info = c2_dc.apply(d)
            self.assertEqual(info["sha256"], hashlib.sha256(rtl.read_bytes()).hexdigest())
            self.assertEqual(sum(i["consumer_dc"] for i in info["fields"]), 91534)
            self.assertEqual(rtl.read_text().count(" : 1'bx;") - gold.count(" : 1'bx;"), 32)
            with tempfile.TemporaryDirectory() as tmp2:
                trial = Path(tmp2)
                for f in src.glob("MuraxJtag.v*"):
                    shutil.copy2(f, trial/f.name)
                new = c2_dc.apply(trial, bdd_sta=True)
                body = (trial/"MuraxJtag.v").read_text()
                self.assertEqual(new["fields"], info["fields"])
                self.assertEqual(new["independent_x"], 0)
                self.assertEqual(new["bdd_sta"]["outputs"], [0, 1, 5, 13, 14])
                self.assertEqual(new["bdd_sta"]["candidates"], 241)
                self.assertIn("wire dc_bdd_", body)
                self.assertNotIn("dc_care[", body)
                self.assertEqual(body.count("1'bx"), gold.count("1'bx"))
            # Deliberately drop the branch/store displacement. An unrestricted
            # X at this bit must fail the joint proof, even if the seed omits it.
            lines = [s for s in rtl.read_text().splitlines() if s.startswith(
                ("  wire dc_mask_", "  assign dc_data[", "  assign dc_care["))]
            i, = [i for i, s in enumerate(lines) if "dc_care[9]" in s]
            lines[i] = "  assign dc_care[9] = &dc_h[1:0];"
            with self.assertRaisesRegex(RuntimeError, "proof did fail"):
                c2_dc.prove(d/"negative", d, gold, lines)


if __name__ == "__main__":
    unittest.main()
