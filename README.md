# repo-pulse-agents

An internal AI-repository radar: discover emerging GitHub projects, translate
their architectures into evidence-backed insights, and turn those signals into
practical R&D ideas. The design separates Paperclip governance from OpenClaw
agent execution and routes low-cost analysis and editorial synthesis to
different OpenAI models.

## Status and architecture

**Implemented:** a deterministic GitHub Search scout, local deduplication
state, a local UI with AI-assisted combined use cases, role prompts, and an
organization blueprint.
**Not yet implemented:** Paperclip/OpenClaw integration, scheduled execution,
README/structure fetching and in-depth LLM analysis, weekly storage and generation,
and budget enforcement. The blueprint describes the intended integration; it
does not install or configure either platform.

```mermaid
flowchart LR
    P[Paperclip: schedules, governance, budget] -. planned .-> S
    P -. planned .-> A
    P -. planned .-> E
    G[GitHub Search API] --> S[Scout: Python + gpt-4o-mini role]
    D[(Local seen IDs)] <--> S
    S -. candidate JSON .-> A[OpenClaw Tech Analyst: gpt-4o-mini]
    G -. README and structure .-> A
    A -. weekly analyses .-> E[OpenClaw Editor: gpt-4o]
    C[Skills and goals] -.-> E
    E -. drafts .-> O[Weekly radar + project proposals]
    O -.-> H[Human review]
```

Solid arrows denote the implemented scout; dotted arrows are planned
integration. The scout itself does not call an LLM.

## Layout

```text
src/scout/github_scout.py   GitHub search and local deduplication
src/ui_app.py               Local R&D web interface
src/analyst/                Placeholder for analysis implementation
src/editor/                 Placeholder for editorial implementation
config/                     Role prompts and skills profile
data/                       Local ignored scout state
paperclip/                  Organization and governance blueprint
posts/                      Intended weekly radar drafts
proposals/                  Intended R&D proposal drafts
scripts/readme_agent.py     README review and maintenance agent
tests/                      Offline tests
```


## Local setup

Requires Python 3.10+ and a GitHub token authorized to search public repositories.
The optional combined-use-case feature also requires an OpenAI API key with
access to `gpt-4o-mini`.

```bash
git clone https://github.com/murali-marimekala/repo-pulse-agents.git
cd repo-pulse-agents
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` locally with your own `GITHUB_TOKEN` and `OPENAI_API_KEY`; never
commit it. The scout loads the repository-root `.env` with `python-dotenv`.
Existing environment variables take precedence. The scout only requires the
GitHub token; combined-use-case generation uses the OpenAI key. Fill in
`config/my_skills_and_goals.md` before using the editor.

## Run the scout

```bash
python src/scout/github_scout.py --as-of 2026-01-07 --since 2026-01-01 --limit 20
python -m unittest discover -s tests -v
```

The script writes a JSON array to stdout and errors to stderr; a failed search
exits nonzero without changing state. It searches each topic separately, using
an inclusive GitHub creation-date range and descending star count, and merges duplicates by repository
ID. The default window is the seven days before the current UTC date; `--since`
is exclusive and `--as-of` is inclusive. Ranking uses current stars divided by
repository age at the end of `--as-of` in UTC, with a one-day minimum age;
ties break by stars then ID. This is an *average* since creation, not measured
recent star growth. Only the first 100 star-sorted results per topic are
examined, so some high-velocity repos may be missed. GitHub results can change
between runs, even with the same dates.

By default, the scout reads `data/seen_repos.json` (a JSON array of integer
IDs) but does not update it. After securely capturing and accepting a successful
scan, add its IDs to that file; alternatively, use `--mark-seen` to atomically
record emitted IDs before the JSON is printed. The latter is convenient for
interactive use but can lose candidates if output delivery fails, so a
production pipeline should persist its handoff before acknowledging IDs.
Run only one state writer at a time; the local file does not provide locking.
Do not mark unprocessed candidates as seen.

## Run the R&D interface

```bash
python src/ui_app.py --host 127.0.0.1 --port 8080
```

Open `http://127.0.0.1:8080`. Choose a date window and topics, scan GitHub, select
candidate repositories, and generate ranked 1–2 week R&D ideas. The interface
shows a loading indicator during discovery, uses the existing deterministic scout
and can optionally mark returned repositories
as seen. Exported proposals are Markdown drafts and should be reviewed before use.
Use **Save reviewed draft** to write a timestamped file under `proposals/`; use
**Export Markdown** to download a timestamped copy without writing to the
repository. Saved drafts include a review checklist and must be fact-checked
before committing or publishing.

To explore combinations, select 2–20 discovered repositories and choose
**Generate combined use cases**. A loading indicator appears while the request
is running. This sends their public names, descriptions,
languages and topics, along with your selected goal, difficulty and duration,
to OpenAI (`gpt-4o-mini`); API charges may apply. The model suggests up to
three use cases and explains each repository's proposed role and risks. It does
not inspect READMEs or source code, so review capabilities, compatibility and
other claims before using the suggestions. This feature does not enforce a
budget. The existing single-repository ideas and draft export remain separate.

## Intended weekly workflow

Configure Paperclip and OpenClaw according to `paperclip/org-blueprint.md` and
`config/agent_prompts.yaml`, implement the missing integrations, and verify
their controls before scheduling:

1. Daily, collect new scout candidates and save the handoff before acknowledging
   their IDs. Have the Tech Analyst examine each selected README and structure
   with `gpt-4o-mini`, citing evidence and noting uncertainty.
2. On Friday, pass the week's analyses and skills profile to the Editor & R&D
   Strategist using `gpt-4o`. Draft 5–7 repositories in
   `posts/YYYY-MM-DD-ai-radar.md` and three ranked 1–2 week project ideas in
   `proposals/YYYY-MM-DD-next-project.md`.
3. Review facts, citations, security, and sensitive information before publishing.
   Configure and independently verify the intended **$2.00/week** Paperclip
   budget guardrail; this repository does not enforce one.

## README maintenance

The deterministic README agent reviews required sections, documented Python
paths, environment variables, contributor guidance, and CI configuration.
See [CONTRIBUTING.md](CONTRIBUTING.md) and
[.github/workflows/tests.yml](.github/workflows/tests.yml).

```bash
python scripts/readme_agent.py --check
python scripts/readme_agent.py --update
python scripts/install_git_hooks.py
```

## Security design

- `.env`, databases, local logs, virtual environments, caches, and the seen
  state are ignored; `.env.example` contains placeholders only. Git ignore does
  not protect already-tracked files or files added with `git add -f`.
- Use a minimally scoped GitHub token; never print credentials or commit them.
  Rotate any credential exposed in logs or Git history.
- External README and repository data can contain prompt injection or malicious
  code. Treat them as untrusted, constrain agent tools and input size, and never
  execute discovered code. Review generated content and profile data before
  committing: drafts and the skills template are **not** ignored.
- The scout validates state and rejects incomplete GitHub searches. Search
  errors and rate limits must be handled operationally; no automatic retry,
  scheduler, distributed locking, or spending control is provided.

## Publishing a new repository safely

This project may already exist on GitHub. To create a **new**, private repository
under your authenticated account from a separate local checkout, first choose a
name that does not already exist. For the name below, review `git status` and
`git check-ignore -v .env data/seen_repos.json` before pushing:

```bash
gh auth login
gh repo create repo-pulse-agents --private --source=. --remote=publish
git push -u publish HEAD:main
```

If that name already exists, do not run the creation command unchanged; use a
different name or deliberately configure the correct existing remote. The
working checkout here is already a Git repository; `git init` is only needed
when starting from an uninitialized directory.
