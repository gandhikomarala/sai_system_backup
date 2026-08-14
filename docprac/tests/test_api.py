import unittest
import sys
import os
import json

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from api.main import app
import api.database as db

class TestMiniLLMAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Initialize DB tables
        db.init_db()
        cls.client = TestClient(app)
        cls.test_user = "testuser_api_123"
        cls.test_pass = "password123"

    def test_health_endpoint(self):
        # Verify /api/health endpoint
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertIn("cpu_usage_percent", data)
        self.assertIn("memory_usage_percent", data)

    def test_auth_and_chat_flow(self):
        # 1. Register test user
        reg_payload = {"username": self.test_user, "password": self.test_pass}
        # Delete if exists
        conn = db.get_db_connection()
        conn.execute("DELETE FROM users WHERE username = ?", (self.test_user,))
        conn.commit()
        conn.close()
        
        response = self.client.post("/api/auth/register", json=reg_payload)
        self.assertEqual(response.status_code, 200)
        
        # 2. Login user
        login_payload = {"username": self.test_user, "password": self.test_pass}
        response = self.client.post("/api/auth/login", json=login_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("access_token", data)
        token = data["access_token"]
        
        # 3. Test tokenization endpoint
        tok_payload = {"text": "Docker maps container ports."}
        response = self.client.post("/api/tokenize", json=tok_payload)
        self.assertEqual(response.status_code, 200)
        tok_data = response.json()
        self.assertIn("tokens", tok_data)
        self.assertIn("ids", tok_data)
        
        # Clean up database test user
        conn = db.get_db_connection()
        conn.execute("DELETE FROM users WHERE username = ?", (self.test_user,))
        conn.commit()
        conn.close()

if __name__ == "__main__":
    unittest.main()
