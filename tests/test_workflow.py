import unittest, os, tempfile, json
from pathlib import Path
from fastapi.testclient import TestClient
from app import app, CONFIG
from engine import run

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=os.environ.get("DEMO_DB")
        os.environ["DEMO_DB"]=str(Path(self.tmp.name)/"test.sqlite3")
        self.client=TestClient(app)
        self.sample=CONFIG["sample"].copy()
        self.clean=json.loads((Path(__file__).parents[1]/"examples/clean.json").read_text())
    def tearDown(self):
        self.client.close()
        if self.old is None:os.environ.pop("DEMO_DB",None)
        else:os.environ["DEMO_DB"]=self.old
        self.tmp.cleanup()
    def create(self,data=None):
        response=self.client.post("/api/runs",json=data if data is not None else self.sample)
        self.assertEqual(response.status_code,201,response.text[:300])
        return response.json()
    def act(self,r,action):
        return self.client.post("/api/runs/"+r["id"]+"/action",json={"action":action})
    def test_health_config_home(self):
        self.assertEqual(self.client.get("/health").json()["status"],"ok")
        self.assertEqual(self.client.get("/api/config").json()["sample"],self.sample)
        self.assertEqual(self.client.get("/").status_code,200)
    def test_sample_review_export_history(self):
        r=self.create()
        self.assertTrue(r["actions"])
        self.assertTrue(r["table"]["rows"])
        self.assertEqual(self.act(r,"Unsafe action").status_code,409)
        action=r["actions"][0]
        accepted=self.act(r,action)
        self.assertEqual(accepted.status_code,200)
        result=accepted.json()
        self.assertNotEqual(result["status"],r["status"])
        self.assertEqual(result["actions"],[])
        self.assertEqual(self.act(r,action).status_code,409)
        self.assertEqual(self.client.get("/api/runs").json()[0]["status"],result["status"])
        response=self.client.get("/api/runs/"+r["id"]+"/download")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["id"],r["id"])
        self.assertIn("attachment",response.headers["content-disposition"])
    def test_invalid_input_and_missing_run(self):
        self.assertEqual(self.client.post("/api/runs",json={}).status_code,422)
        self.assertEqual(self.client.get("/api/runs/missing/download").status_code,404)
        self.assertEqual(self.client.post("/api/runs/missing/action",json={"action":"x"}).status_code,404)
    def test_mismatch_and_candidate(self):
        r=run(self.sample)
        self.assertEqual(r["status"],"Exceptions detected")
        self.assertFalse(r["match_ready"])
        self.assertEqual(r["po_total_cents"],56600)
        self.assertEqual(r["invoice_total_cents"],58650)
        self.assertEqual(r["suggestions"]["rows"][0][:2],["VALVE-B02","VALVE-B2"])
        self.assertEqual(r["actions"],["Record exception escalation"])
    def test_exact_match_and_duplicate_history(self):
        r=self.create(self.clean)
        self.assertEqual(r["status"],"Exact three-way match")
        self.assertEqual(r["po_total_cents"],r["invoice_total_cents"])
        self.assertEqual(self.act(r,"Record match approval").status_code,200)
        new=self.create(self.clean)
        self.assertEqual(new["status"],"Duplicate invoice blocked")
        self.assertFalse(new["match_ready"])
    def test_pending_duplicate_rechecked(self):
        a=self.create(self.clean);b=self.create(self.clean)
        self.assertEqual(self.act(a,"Record match approval").status_code,200)
        self.assertEqual(self.act(b,"Record match approval").status_code,409)
    def test_duplicate_registry_and_ref_mismatch(self):
        r=run(dict(self.clean,invoice_ref="DEMO-INV-099"))
        self.assertTrue(r["duplicate"])
        r=run(dict(self.clean,receipt_po_ref="DEMO-PO-999"))
        self.assertFalse(r["match_ready"])
    def test_bad_line_inputs(self):
        for invalid in ["SKU,2,1.001","SKU,-2,1.00","SKU,2,1.00\nSKU,1,1.00","SKU,1"]:
            self.assertEqual(self.client.post("/api/runs",json=dict(self.sample,po_lines=invalid)).status_code,422)
    def test_price_only_discrepancy(self):
        r=run(dict(self.clean,invoice_lines="FILTER-A1,12,20.51\nVALVE-B2,8,40.00"))
        self.assertFalse(r["match_ready"])
        self.assertEqual(r["invoice_total_cents"]-r["po_total_cents"],12)
