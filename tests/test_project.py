import json
import unittest
from pathlib import Path
from build import generate, summarize, MONTHS, ROOT, METRICS

class TestProject(unittest.TestCase):
    def setUp(self):
        self.projects,self.periods,self.facts=generate()
    def test_grain_and_integrity(self):
        self.assertEqual(len(self.facts),48)
        self.assertEqual(len({(r[0],r[1]) for r in self.facts}),48)
        self.assertEqual({r[0] for r in self.facts},{p[0] for p in self.projects})
        self.assertEqual({r[1] for r in self.facts},{m[0] for m in self.periods})
        self.assertTrue(all(min(r[2:])>0 for r in self.facts))
    def test_bac_and_totals(self):
        total,rows=summarize(self.projects,self.facts,MONTHS[-1])
        self.assertEqual(total["bac"],3500000)
        self.assertEqual((total["pv"],total["ev"],total["ac"]),(2229900,2135160,2200693))
        self.assertAlmostEqual(total["cpi"],total["ev"]/total["ac"])
        self.assertAlmostEqual(total["spi"],total["ev"]/total["pv"])
        self.assertAlmostEqual(total["eac"],sum(r["bac"]/r["cpi"] for r in rows))
        self.assertEqual(total["risk"],2)
    def test_filter_and_month(self):
        total,rows=summarize(self.projects,self.facts,MONTHS[0],"Automation")
        self.assertEqual(len(rows),3)
        self.assertEqual(total["bac"],1520000)
        self.assertEqual(total["pv"],95140)
        self.assertTrue(all(r["stream"]=="Automation" for r in rows))
        self.assertLess(total["pv"],summarize(self.projects,self.facts,MONTHS[-1],"Automation")[0]["pv"])
    def test_budget_not_double_counted(self):
        for p in self.projects:
            _,rows=summarize(self.projects,self.facts,MONTHS[-1],project=p[0])
            self.assertLessEqual(rows[0]["ev"],p[4])
            self.assertLessEqual(rows[0]["pv"],p[4])
    def test_report_bindings_and_layout(self):
        parent=ROOT/"PowerBI"
        model=json.loads((parent/"IndustrialPMO.SemanticModel/model.bim").read_text())
        items={t["name"]:{**{c["name"]:"Column" for c in t["columns"]},**{m["name"]:"Measure" for m in t.get("measures",[])}} for t in model["model"]["tables"]}
        pages=list((parent/"IndustrialPMO.Report/definition/pages").glob("*/page.json"))
        self.assertEqual(len(pages),2)
        for page in pages:
            raw=json.loads(page.read_text())
            boxes=[]
            for path in page.parent.glob("visuals/*/visual.json"):
                v=json.loads(path.read_text())
                b=v["position"]; self.assertEqual(v["name"],path.parent.name)
                self.assertLessEqual(b["x"]+b["width"],raw["width"]);self.assertLessEqual(b["y"]+b["height"],raw["height"])
                for prior in boxes:
                    self.assertTrue(b["x"]>=prior["x"]+prior["width"] or prior["x"]>=b["x"]+b["width"] or b["y"]>=prior["y"]+prior["height"] or prior["y"]>=b["y"]+b["height"])
                boxes.append(b)
                for role in v["visual"]["query"]["queryState"].values():
                    for pr in role["projections"]:
                        kind,info=next(iter(pr["field"].items()))
                        self.assertEqual(items[info["Expression"]["SourceRef"]["Entity"]][info["Property"]],kind)
        self.assertEqual(len(items["Progress"])-len(self.facts[0]),len(METRICS))
if __name__=="__main__":unittest.main()
