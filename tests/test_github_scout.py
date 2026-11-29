import contextlib
from datetime import date
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.scout import github_scout as scout


def repo(repo_id, stars, created="2026-01-06T00:00:00Z"):
    return {
        "id": repo_id, "full_name": f"owner/repo-{repo_id}",
        "html_url": f"https://github.com/owner/repo-{repo_id}",
        "description": None, "created_at": created, "stargazers_count": stars,
        "language": "Python", "topics": ["llm", "ai"],
    }


class ScoutTests(unittest.TestCase):
    def test_search_queries_each_topic_and_deduplicates(self):
        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"items": [repo(1, 10)], "incomplete_results": False}

        with patch.object(scout.requests, "get", return_value=Response()) as get:
            result = list(scout.search("example", date(2026, 1, 1), date(2026, 1, 7)))
        self.assertEqual(len(result), 1)
        self.assertEqual(get.call_count, 4)
        self.assertEqual(get.call_args_list[0].kwargs["headers"]["Authorization"], "Bearer " + "example")
        self.assertEqual(get.call_args_list[0].kwargs["params"]["q"], "topic:ai created:>2026-01-01 created:<2026-01-08")

    def test_ranking_and_seen_ids(self):
        result = scout.candidates([repo(1, 10, "2026-01-01T00:00:00Z"), repo(2, 8), repo(3, 100)], {3}, date(2026, 1, 7))
        self.assertEqual([item["id"] for item in result], [2, 1])
        self.assertEqual(result[0]["stars_per_day"], 4.0)

    def test_state_is_explicit_and_invalid_state_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "seen.json"
            with patch.object(scout, "STATE", state), patch.dict("os.environ", {"GITHUB_TOKEN": "example"}), patch.object(scout, "search", return_value=[repo(1, 10)]), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(scout.main(["--as-of", "2026-01-07"]), 0)
                self.assertFalse(state.exists())
                self.assertEqual(json.loads(output.getvalue())[0]["id"], 1)
                self.assertEqual(scout.main(["--as-of", "2026-01-07", "--mark-seen"]), 0)
                self.assertEqual(json.loads(state.read_text()), [1])
                state.write_text('{"bad": "state"}')
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(scout.main(["--as-of", "2026-01-07"]), 1)
                self.assertEqual(state.read_text(), '{"bad": "state"}')

    def test_incomplete_search_fails(self):
        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"incomplete_results": True, "items": []}

        with patch.object(scout.requests, "get", return_value=Response()):
            with self.assertRaises(ValueError):
                scout.search("example", date(2026, 1, 1), date(2026, 1, 7))


if __name__ == "__main__":
    unittest.main()
