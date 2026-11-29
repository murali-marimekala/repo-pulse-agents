import unittest

from src.ui_app import generate_ideas, render_markdown


def repo(repo_id, stars=20):
    return {
        "id": repo_id,
        "full_name": f"owner/repo-{repo_id}",
        "html_url": f"https://github.com/owner/repo-{repo_id}",
        "description": "A useful AI tool.",
        "stars": stars,
        "stars_per_day": 2.5,
        "language": "Python",
        "topics": ["llm", "agents"],
    }


class IdeaGeneratorTests(unittest.TestCase):
    def test_generates_ranked_ideas_with_selected_count(self):
        ideas = generate_ideas([repo(2, 30), repo(1, 10)], count=2)
        self.assertEqual([idea["rank"] for idea in ideas], [1, 2])
        self.assertIn("repo-2", ideas[0]["title"])
        self.assertIn("repository_url", ideas[0])

    def test_empty_candidates_return_empty_ideas(self):
        self.assertEqual(generate_ideas([]), [])

    def test_markdown_includes_timestamp_and_review_checklist(self):
        ideas = generate_ideas([repo(1)], count=1)
        markdown = render_markdown(ideas, "2026-11-28T19:31:15Z")
        self.assertIn("2026-11-28T19:31:15Z", markdown)
        self.assertIn("- [ ] Facts checked", markdown)


if __name__ == "__main__":
    unittest.main()
