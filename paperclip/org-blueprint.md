# Paperclip organization blueprint

This is a design document, not an importable Paperclip configuration. Configure
the roles, schedules, model access, and controls in your own Paperclip and
OpenClaw installations; no integration is provisioned by this repository.
Use `config/agent_prompts.yaml` as the source for role prompts.

| OpenClaw role | Model | Responsibility | Handoff |
| --- | --- | --- | --- |
| Scout | `gpt-4o-mini` | Run the deterministic GitHub scout daily; prioritize new candidates. The script itself makes no OpenAI calls. | Candidate JSON with IDs and URLs |
| Tech Analyst | `gpt-4o-mini` | Inspect each selected README and repository structure; extract problems, stack, architectural notes, and evidence. | Evidence-backed analyses |
| Editor & R&D Strategist | `gpt-4o` | On Friday, synthesize analyses and the skills profile into a radar and three ranked projects. | Two Markdown drafts for human review |

## Workflow and governance

1. Schedule the scout daily in UTC. Persist its candidate output securely before
   acknowledging IDs as seen; use a single writer for local state.
2. Provide the analyst with bounded README and structure data from public GitHub
   repositories. Route its results to a persistent weekly collection.
3. Each Friday, provide the editor with that collection and
   `config/my_skills_and_goals.md`. Write drafts to
   `posts/YYYY-MM-DD-ai-radar.md` and `proposals/YYYY-MM-DD-next-project.md`,
   using the Friday UTC date. Have a human review drafts before publication.
4. Configure a **$2.00 per week** Paperclip budget guardrail and stop or require
   approval before spending beyond it. Verify the actual budget controls and
   OpenAI usage independently; this document does not enforce a spending limit.

Use least-privilege credentials, restrict tool access and outbound destinations,
set input/output and cost limits, and treat retrieved repository text as hostile.
Do not grant agents permission to execute downloaded code or publish autonomously.
