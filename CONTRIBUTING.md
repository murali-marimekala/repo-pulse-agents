# Contributing

## Before you start

1. Fork the repository and create a focused branch.
2. Use Python 3.10 or newer and a virtual environment.
3. Copy `.env.example` to `.env`; never commit `.env`, tokens, logs, or local state.
4. Keep generated candidates and published drafts evidence-based and review the
   repository content for prompt-injection or sensitive-data risks.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python src/ui_app.py
python scripts/readme_agent.py --check
```

Optionally install the local pre-commit agent:

```bash
python scripts/install_git_hooks.py
```

## Pull requests

- Add or update focused tests for behavior changes.
- Do not change the scout ranking or local state behavior unintentionally.
- Do not include real API keys or GitHub repository IDs from private activity.
- Mark draft proposals as reviewed before adding them to `posts/` or `proposals/`.
