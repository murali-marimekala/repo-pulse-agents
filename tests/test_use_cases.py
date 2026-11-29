import json
import os
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

from src import use_cases
from src.ui_app import AgentHandler


def repo(name):
    return {"full_name": name, "description": "A public tool", "language": "Python", "topics": ["ai"]}


def response(names=("owner/first", "owner/second")):
    return use_cases.UseCases(use_cases=[use_cases.UseCase(
        title="Incident triage",
        problem="Slow incident response",
        workflow="Combine detection and triage.",
        repositories=[use_cases.RepositoryRole(repository=name, role="Proposed role") for name in names],
        prototype="Build a small demo.",
        assumptions_and_risks="Check compatibility.",
    )])


class UseCaseTests(unittest.TestCase):
    def test_sends_only_bounded_public_metadata_and_preferences(self):
        candidates = [repo("owner/first"), repo("owner/second")]
        candidates[0]["private_field"] = "not for transmission"
        with patch.object(use_cases, "OpenAI") as client:
            client.return_value.responses.parse.return_value = SimpleNamespace(output_parsed=response())
            result = use_cases.generate_use_cases(candidates, "test-key", "prototype", "Intermediate", "1 week")
        request = client.return_value.responses.parse.call_args.kwargs
        data = json.loads(request["input"])
        self.assertNotIn("private_field", data["repositories"][0])
        self.assertEqual(len(result[0]["repositories"]), 2)
        self.assertEqual(data["preferences"]["duration"], "1 week")
        self.assertIn("untrusted", request["instructions"])

    def test_rejects_insufficient_or_duplicate_repositories_and_missing_key(self):
        for candidates in ([repo("owner/first")], [repo("owner/first"), repo("owner/first")]):
            with self.assertRaises(ValueError):
                use_cases.prepare_repositories(candidates)
        with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
            use_cases.generate_use_cases([repo("a/b"), repo("c/d")], "", "prototype", "Beginner", "1 week")

    def test_rejects_model_output_with_unselected_or_single_repository(self):
        with patch.object(use_cases, "OpenAI") as client:
            for names in (("owner/first", "outside/repo"), ("owner/first",)):
                client.return_value.responses.parse.return_value = SimpleNamespace(output_parsed=response(names))
                with self.assertRaisesRegex(ValueError, "repository references"):
                    use_cases.generate_use_cases(
                        [repo("owner/first"), repo("owner/second")], "test-key",
                        "prototype", "Intermediate", "1 week",
                    )

    def test_empty_model_result_is_not_fabricated(self):
        with patch.object(use_cases, "OpenAI") as client:
            client.return_value.responses.parse.return_value = SimpleNamespace(
                output_parsed=use_cases.UseCases(use_cases=[])
            )
            result = use_cases.generate_use_cases(
                [repo("owner/first"), repo("owner/second")], "test-key", "prototype", "Beginner", "1 week"
            )
        self.assertEqual(result, [])


class UseCaseEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), AgentHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, payload, headers=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        connection.request("POST", "/api/use-cases", json.dumps(payload),
                           headers or {"Content-Type": "application/json"})
        response = connection.getresponse()
        body = json.loads(response.read())
        connection.close()
        return response.status, body

    def test_endpoint_returns_generated_use_cases(self):
        payload = {"candidates": [repo("owner/first"), repo("owner/second")],
                   "goal": "prototype", "difficulty": "Beginner", "duration": "1 week"}
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}), \
             patch("src.ui_app.generate_use_cases", return_value=response().model_dump()["use_cases"]) as generate:
            status, body = self.post(payload)
        self.assertEqual(status, 200)
        self.assertEqual(body["use_cases"][0]["title"], "Incident triage")
        self.assertEqual(generate.call_args.args[0], payload["candidates"])

    def test_endpoint_rejects_cross_origin_request(self):
        with patch("src.ui_app.generate_use_cases") as generate:
            status, _ = self.post({}, {"Content-Type": "application/json", "Origin": "https://attacker.example"})
        self.assertEqual(status, 403)
        generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
