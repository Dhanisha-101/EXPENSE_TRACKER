import unittest
import json
from app import app
from database import init_db, get_db_connection

class ExpenseTrackerApiTests(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        # Initialize fresh DB state
        init_db()

    def test_01_health_check(self):
        response = self.app.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data["status"], "ok")

    def test_02_get_categories(self):
        response = self.app.get("/api/categories")
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn("credit_categories", data)
        self.assertIn("debit_categories", data)
        self.assertIn("Salary", data["credit_categories"])
        self.assertIn("Food & Dining", data["debit_categories"])

    def test_03_seed_data(self):
        response = self.app.post("/api/seed", json={"force": True})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertTrue(data["seeded"])

    def test_04_create_credit_and_debit_transactions(self):
        # Create Credit (Income)
        credit_payload = {
            "title": "Project Consulting Bonus",
            "amount": 1200.50,
            "type": "credit",
            "category": "Freelance & Consulting",
            "date": "2026-08-20",
            "payment_method": "Bank Transfer",
            "notes": "Q3 completion bonus"
        }
        res_credit = self.app.post("/api/transactions", json=credit_payload)
        self.assertEqual(res_credit.status_code, 201)
        credit_data = json.loads(res_credit.data)
        self.assertEqual(credit_data["title"], "Project Consulting Bonus")
        self.assertEqual(credit_data["type"], "credit")
        self.assertEqual(credit_data["amount"], 1200.50)
        credit_id = credit_data["id"]

        # Create Debit (Expense)
        debit_payload = {
            "title": "Grocery Supermarket Trip",
            "amount": 150.25,
            "type": "debit",
            "category": "Groceries & Essentials",
            "date": "2026-08-21",
            "payment_method": "Credit Card",
            "notes": "Weekly produce and pantry"
        }
        res_debit = self.app.post("/api/transactions", json=debit_payload)
        self.assertEqual(res_debit.status_code, 201)
        debit_data = json.loads(res_debit.data)
        self.assertEqual(debit_data["title"], "Grocery Supermarket Trip")
        self.assertEqual(debit_data["type"], "debit")
        self.assertEqual(debit_data["amount"], 150.25)
        debit_id = debit_data["id"]

        # Test GET single transaction
        res_get = self.app.get(f"/api/transactions/{credit_id}")
        self.assertEqual(res_get.status_code, 200)
        self.assertEqual(json.loads(res_get.data)["id"], credit_id)

        # Test PUT (Update)
        res_put = self.app.put(f"/api/transactions/{debit_id}", json={
            "title": "Grocery Supermarket Premium",
            "amount": 175.00
        })
        self.assertEqual(res_put.status_code, 200)
        updated_data = json.loads(res_put.data)
        self.assertEqual(updated_data["title"], "Grocery Supermarket Premium")
        self.assertEqual(updated_data["amount"], 175.00)

        # Test DELETE
        res_del = self.app.delete(f"/api/transactions/{credit_id}")
        self.assertEqual(res_del.status_code, 200)
        res_del_verify = self.app.get(f"/api/transactions/{credit_id}")
        self.assertEqual(res_del_verify.status_code, 404)

    def test_05_validation_errors(self):
        # Missing title
        res = self.app.post("/api/transactions", json={"amount": 100, "type": "credit"})
        self.assertEqual(res.status_code, 400)

        # Negative amount
        res = self.app.post("/api/transactions", json={"title": "Bad", "amount": -50, "type": "credit"})
        self.assertEqual(res.status_code, 400)

        # Invalid type
        res = self.app.post("/api/transactions", json={"title": "Bad", "amount": 50, "type": "unknown"})
        self.assertEqual(res.status_code, 400)

    def test_06_filter_and_search(self):
        # Reset with seed data
        self.app.post("/api/seed", json={"force": True})

        # Filter by credit only
        res_credit = self.app.get("/api/transactions?type=credit")
        self.assertEqual(res_credit.status_code, 200)
        data = json.loads(res_credit.data)
        for t in data["transactions"]:
            self.assertEqual(t["type"], "credit")

        # Filter by debit only
        res_debit = self.app.get("/api/transactions?type=debit")
        self.assertEqual(res_debit.status_code, 200)
        data_d = json.loads(res_debit.data)
        for t in data_d["transactions"]:
            self.assertEqual(t["type"], "debit")

        # Search keyword
        res_search = self.app.get("/api/transactions?search=Rent")
        self.assertEqual(res_search.status_code, 200)
        data_s = json.loads(res_search.data)
        self.assertGreaterEqual(len(data_s["transactions"]), 1)

    def test_07_summary_calculations(self):
        self.app.post("/api/seed", json={"force": True})
        res = self.app.get("/api/summary")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertIn("total_credit", data)
        self.assertIn("total_debit", data)
        self.assertIn("net_balance", data)
        self.assertEqual(data["net_balance"], data["total_credit"] - data["total_debit"])
        self.assertGreater(data["total_transactions"], 0)
        self.assertIsInstance(data["debit_by_category"], list)
        self.assertIsInstance(data["credit_by_category"], list)
        self.assertIsInstance(data["monthly_trends"], list)

    def test_08_export_csv(self):
        self.app.post("/api/seed", json={"force": True})
        res = self.app.get("/api/export")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.headers.get("Content-Type", ""))
        self.assertIn(b"Title,Amount,Type", res.data)

if __name__ == "__main__":
    unittest.main()
