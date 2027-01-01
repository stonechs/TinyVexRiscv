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
            for old in ("c2-ge", "c2-dc"):
                f.write_text(json.dumps(dict(f2=dict(variant="S36", asic=old))))
                self.assertEqual(ng.select_source(p, "auto"), "c2-dc")
                for source in ("rtl", "c2-ge", "c2-dc"):
                    self.assertEqual(ng.select_source(p, source), source)

    def test_same_recipe(self):
        for tech in ng.LIBRARIES:
            for profile in ("default", "E_post"):
                self.assertEqual(ng.recipe(tech, "c2-ge", profile), ng.recipe(tech, "c2-dc", profile))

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
            self.assertEqual(ng.select_source(d, "auto"), "c2-dc")
            info = c2_dc.apply(d)
            self.assertEqual(info["sha256"], hashlib.sha256(rtl.read_bytes()).hexdigest())
            self.assertEqual(sum(i["consumer_dc"] for i in info["fields"]), 91534)
            self.assertEqual(rtl.read_text().count(" : 1'bx;") - gold.count(" : 1'bx;"), 32)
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
