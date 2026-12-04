import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch.dict(os.environ, {"SECRET_KEY": "test-signing-key-at-least-32-bytes", "GEMINI_API_KEY": ""}):
    import main
    from app import gemini_client
    from app.database import get_db


class LifeSyncTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        self.addCleanup(engine.dispose)

        def test_db():
            with Session(engine) as session:
                yield session

        main.app.dependency_overrides[get_db] = test_db
        self.addCleanup(main.app.dependency_overrides.pop, get_db)
        self.enterContext(patch.object(main, "engine", engine))
        self.gemini = Mock()
        self.enterContext(patch.object(gemini_client, "client", self.gemini))
        self.http = self.enterContext(TestClient(main.app))

    def signup(self, email):
        response = self.http.post("/api/auth/signup", json={
            "email": email, "password": "test-password",
        })
        self.assertEqual(response.status_code, 201, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def test_chat_and_history_are_scoped_to_the_signed_in_user(self):
        self.assertEqual(self.http.get("/").status_code, 200)
        self.assertEqual(self.http.get("/api/chat/history").status_code, 401)
        first = self.signup("first@example.com")
        second = self.signup("second@example.com")
        login = self.http.post("/api/auth/login", json={
            "email": "first@example.com", "password": "test-password",
        })
        self.assertEqual(login.status_code, 200, login.text)
        user = self.http.get("/api/auth/verify", headers=first)
        self.assertEqual(user.json()["email"], "first@example.com")

        self.gemini.models.generate_content.return_value = SimpleNamespace(text="AI reply")
        reply = self.http.post("/api/chat", headers=first, json={"message": "Hello"})
        self.assertEqual(reply.json(), {"response": "AI reply"})
        history = self.http.get("/api/chat/history", headers=first)
        self.assertEqual([item["message"] for item in history.json()], ["Hello"])
        self.assertEqual(self.http.get("/api/chat/history", headers=second).json(), [])

    def test_planning_validates_both_response_branches(self):
        headers = self.signup("planner@example.com")
        cases = [
            '{"needs_clarification":true,"question":"What is your starting point?"}',
            '{"needs_clarification":false,"title":"Pack lunch","steps":'
            '[{"order":1,"instruction":"Wash the fruit","duration_minutes":3}]}',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.gemini.models.generate_content.return_value = SimpleNamespace(text=text)
                result = self.http.post("/api/chat/plan", headers=headers, json={"goal": "Pack lunch"})
                self.assertEqual(result.status_code, 200, result.text)
                if result.json()["needs_clarification"]:
                    self.assertTrue(result.json()["question"])
                    self.assertEqual(result.json()["steps"], [])
                else:
                    self.assertEqual(result.json()["steps"][0]["duration_minutes"], 3)

        config = self.gemini.models.generate_content.call_args.kwargs["config"]
        self.assertEqual(config.response_mime_type, "application/json")
        self.assertIn("steps", config.response_json_schema["properties"])

    def test_blank_goal_and_unavailable_ai(self):
        headers = self.signup("planner@example.com")
        path = "/api/chat/plan"
        result = self.http.post(path, headers=headers, json={"goal": "   "})
        self.assertEqual(result.status_code, 422)
        self.gemini.models.generate_content.assert_not_called()
        with patch.object(gemini_client, "client", None):
            result = self.http.post(path, headers=headers, json={"goal": "Pack lunch"})
            self.assertEqual(result.status_code, 503)
        self.gemini.models.generate_content.return_value = SimpleNamespace(text="invalid JSON")
        result = self.http.post(path, headers=headers, json={"goal": "Pack lunch"})
        self.assertEqual(result.json(), {"detail": "Planning is temporarily unavailable."})
        self.assertEqual(result.status_code, 503)
