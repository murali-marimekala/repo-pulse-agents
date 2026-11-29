#!/usr/bin/env python3
"""Local web interface for discovering repositories and drafting R&D ideas."""

import argparse
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
import requests
from openai import APIError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.scout import github_scout as scout
from src.use_cases import generate_use_cases


def clean_text(value, limit=200):
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit]


def markdown_text(value):
    value = clean_text(value, 400)
    return value.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def render_markdown(ideas, generated_at):
    lines = [
        "# Ranked R&D Ideas",
        "",
        f"Generated: `{generated_at}`",
        "",
        "## Review Status",
        "",
        "- [ ] Facts checked",
        "- [ ] Repository links checked",
        "- [ ] Security and prompt-injection risks reviewed",
        "",
    ]
    for idea in ideas:
        lines.extend([
            f"## {idea['rank']}. {markdown_text(idea['title'])}",
            "",
            f"- Repository: [{markdown_text(idea['repository'])}]({idea['repository_url']})",
            f"- Problem: {markdown_text(idea['problem'])}",
            f"- Approach: {markdown_text(idea['approach'])}",
            f"- Duration: {markdown_text(idea['duration'])}",
            f"- Milestone: {markdown_text(idea['milestone'])}",
            f"- Uncertainty: {markdown_text(idea['uncertainty'])}",
            "",
            "### Outcomes",
            "",
        ])
        lines.extend(f"- {markdown_text(outcome)}" for outcome in idea["outcomes"])
        lines.append("")
    return "\n".join(lines)


def generate_ideas(candidates, goal="practical prototype", difficulty="Intermediate",
                   duration="1-2 weeks", count=3):
    goal = clean_text(goal, 80) or "practical prototype"
    difficulty = clean_text(difficulty, 40) or "Intermediate"
    duration = clean_text(duration, 40) or "1-2 weeks"
    ranked = sorted(candidates, key=lambda item: (
        -item.get("stars_per_day", 0),
        -item.get("stars", 0),
        item.get("id", 0),
    ))

    ideas = []
    for index, repo in enumerate(ranked[:count], start=1):
        name = repo.get("full_name", "Unknown repository").rsplit("/", 1)[-1]
        description = clean_text(repo.get("description"), 180)
        language = clean_text(repo.get("language"), 40) or "the repository stack"
        topics = [clean_text(topic, 40) for topic in repo.get("topics", []) if clean_text(topic, 40)]
        topic_text = ", ".join(topics[:4]) or "AI tooling"

        ideas.append({
            "rank": index,
            "title": f"{name}: focused {goal}",
            "repository": repo.get("full_name"),
            "repository_url": repo.get("html_url"),
            "problem": description or f"A practical application inspired by {name}'s approach.",
            "approach": (
                f"Build a {difficulty.lower()} {goal} using {language}, "
                f"adapting the repository's {topic_text} patterns without copying or executing its code."
            ),
            "duration": duration,
            "outcomes": [
                f"Validate the core workflow with a small real-world dataset.",
                f"Compare the prototype against a simple baseline.",
                f"Document architecture, tradeoffs, and one extension opportunity.",
            ],
            "milestone": f"Produce a documented demo and findings within {duration}.",
            "uncertainty": (
                "Treat this as an evidence gap until the README and source structure are reviewed."
            ),
        })
    return ideas


HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Repo Pulse R&D Agent</title>
  <style>
    :root { --ink:#172033; --muted:#667085; --line:#e7eaf0; --blue:#3157d5; --blue2:#eef2ff; --green:#147d64; --bg:#f5f7fb; }
    * { box-sizing:border-box; }
    body { margin:0; font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; color:var(--ink); background:var(--bg); }
    header { padding:22px 32px; background:white; border-bottom:1px solid var(--line); display:flex; justify-content:space-between; align-items:center; }
    h1 { margin:0; font-size:20px; } h2 { font-size:16px; margin:0 0 14px; } h3 { margin:0; }
    .status { color:var(--green); font-size:13px; font-weight:700; }
    main { max-width:1180px; margin:auto; padding:24px 32px 48px; display:grid; grid-template-columns:290px 1fr; gap:20px; }
    .panel { background:white; border:1px solid var(--line); border-radius:12px; padding:18px; }
    .controls { align-self:start; position:sticky; top:20px; }
    label { display:block; font-size:12px; font-weight:700; margin:14px 0 6px; }
    input, select { width:100%; border:1px solid #d5d9e2; border-radius:8px; padding:9px 10px; background:white; color:var(--ink); }
    .topics { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
    .topics label { margin:0; display:flex; align-items:center; gap:7px; font-weight:600; }
    .topics input { width:auto; }
    button { border:0; border-radius:8px; padding:10px 13px; cursor:pointer; font-weight:750; }
    .primary { width:100%; margin-top:18px; background:var(--blue); color:white; }
    .primary:disabled { cursor:wait; opacity:.8; }
    .spinner { display:inline-block; width:14px; height:14px; margin-right:8px; vertical-align:-2px; border:2px solid rgba(255,255,255,.4); border-top-color:white; border-radius:50%; animation:spin .8s linear infinite; }
    @keyframes spin { to { transform:rotate(360deg); } }
    @media (prefers-reduced-motion:reduce) { .spinner { animation:none; } }
    .secondary { background:var(--blue2); color:var(--blue); }
    .secondary:disabled { cursor:default; opacity:.8; }
    .secondary .spinner { border-color:rgba(49,87,213,.25); border-top-color:var(--blue); }
    .toolbar { display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; }
    .count { color:var(--muted); font-size:13px; }
    .candidates { display:grid; gap:10px; }
    .card { border:1px solid var(--line); border-radius:10px; padding:14px; display:grid; grid-template-columns:24px 1fr auto; gap:10px; }
    .card.selected { border-color:#9aaaf0; background:#fafbff; }
    .card input { width:auto; margin-top:3px; }
    .card p { color:var(--muted); font-size:13px; margin:6px 0 8px; line-height:1.45; }
    .meta { display:flex; gap:12px; color:var(--muted); font-size:12px; }
    .velocity { text-align:right; min-width:75px; }
    .velocity strong { display:block; color:var(--blue); font-size:16px; }
    .ideas { margin-top:18px; display:grid; gap:12px; }
    .idea { border:1px solid var(--line); border-left:4px solid var(--blue); border-radius:10px; padding:16px; }
    .idea a { color:var(--blue); text-decoration:none; } .idea p { line-height:1.5; font-size:14px; }
    .idea ul { color:var(--muted); font-size:13px; line-height:1.6; }
    .error { color:#b42318; background:#fff4f2; border:1px solid #fecdca; padding:10px; border-radius:8px; }
    .notice { color:var(--muted); font-size:13px; line-height:1.5; }
    [hidden] { display:none !important; }
    @media (max-width:800px) { main { grid-template-columns:1fr; padding:16px; } header { padding:16px; } .controls { position:static; } }
  </style>
</head>
<body>
  <header><h1>Repo Pulse R&D Agent</h1><div class="status" id="status" role="status" aria-live="polite">Ready</div></header>
  <main>
    <aside class="panel controls">
      <h2>Discovery options</h2>
      <label for="since">Created since</label><input id="since" type="date">
      <label for="asOf">As of</label><input id="asOf" type="date">
      <label>Topics</label>
      <div class="topics">
        <label><input type="checkbox" name="topic" value="ai" checked> AI</label>
        <label><input type="checkbox" name="topic" value="llm" checked> LLM</label>
        <label><input type="checkbox" name="topic" value="ai-agents" checked> AI agents</label>
        <label><input type="checkbox" name="topic" value="mcp" checked> MCP</label>
      </div>
      <label for="limit">Candidate limit</label><input id="limit" type="number" min="1" max="100" value="20">
      <label for="goal">R&D goal</label><select id="goal"><option>practical prototype</option><option>developer tool</option><option>research experiment</option><option>open-source contribution</option></select>
      <label for="difficulty">Difficulty</label><select id="difficulty"><option>Beginner</option><option selected>Intermediate</option><option>Advanced</option></select>
      <label for="duration">Project duration</label><select id="duration"><option>1 week</option><option selected>1-2 weeks</option><option>2-4 weeks</option></select>
      <label><input id="markSeen" type="checkbox" style="width:auto"> Mark returned repositories as seen</label>
      <button class="primary" id="scan"><span class="spinner" id="scanSpinner" aria-hidden="true" hidden></span><span id="scanLabel">Discover repositories</span></button>
    </aside>
    <section>
      <div class="toolbar"><h2>1. Discover and select repositories</h2><button class="secondary" id="generate" disabled>Generate R&D ideas</button></div>
      <div id="error" class="error" hidden></div>
      <div class="count" id="count">Choose options and discover repositories.</div>
      <div class="candidates" id="candidates"></div>
      <section id="useCaseSection">
        <div class="toolbar" style="margin-top:24px"><h2>2. Combine repositories into use cases</h2><button class="secondary" id="generateUseCases" disabled><span class="spinner" id="useCasesSpinner" aria-hidden="true" hidden></span><span id="useCasesLabel">Generate combined use cases</span></button></div>
        <p class="notice">Select 2–20 repositories above. This sends their public names, descriptions, languages and topics, plus your selected options, to OpenAI using gpt-4o-mini. API charges may apply. Repository capabilities and compatibility must be verified.</p>
        <div class="ideas" id="useCases" aria-live="polite"></div>
      </section>
      <section id="ideasSection" hidden>
        <div class="toolbar" style="margin-top:24px"><h2>Ranked R&D ideas</h2><div><button class="secondary" id="saveDraft">Save reviewed draft</button> <button class="secondary" id="export">Export Markdown</button></div></div>
        <div class="ideas" id="ideas"></div>
      </section>
    </section>
  </main>
  <script>
    let repositories = [];
    let ideasMarkdown = "";
    const $ = id => document.getElementById(id);
    function isoOffset(days) { const d = new Date(); d.setUTCDate(d.getUTCDate() + days); return d.toISOString().slice(0,10); }
    $("asOf").value = isoOffset(0);
    $("since").value = isoOffset(-7);

    async function request(url, options) {
      const response = await fetch(url, options);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Request failed");
      return payload;
    }

    $("scan").addEventListener("click", async () => {
      $("error").hidden = true; $("status").textContent = "Scanning...";
      $("scan").disabled = true;
      $("scanSpinner").hidden = false;
      $("scanLabel").textContent = "Discovering repositories...";
      try {
        const topics = [...document.querySelectorAll('input[name="topic"]:checked')].map(item => item.value);
        if (!topics.length) throw new Error("Select at least one topic.");
        const payload = await request("/api/scan", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({
          since:$("since").value, as_of:$("asOf").value, limit:Number($("limit").value), topics,
          mark_seen:$("markSeen").checked
        })});
        repositories = payload.candidates;
        renderCandidates();
        $("status").textContent = `${repositories.length} candidates`;
      } catch (error) {
        $("error").textContent = error.message; $("error").hidden = false; $("status").textContent = "Scan failed";
      } finally {
        $("scan").disabled = false;
        $("scanSpinner").hidden = true;
        $("scanLabel").textContent = "Discover repositories";
      }
    });

    function renderCandidates() {
      const host = $("candidates"); host.innerHTML = "";
      $("useCases").replaceChildren();
      $("ideasSection").hidden = true;
      $("count").textContent = repositories.length ? `${repositories.length} repositories found` : "No new repositories found.";
      $("generate").disabled = repositories.length === 0;
      $("generateUseCases").disabled = repositories.length < 2;
      repositories.forEach(repo => {
        const card = document.createElement("div"); card.className = "card";
        card.innerHTML = `<input type="checkbox" class="repo-select" value="${Number(repo.id)}" checked>
          <div><h3><a href="${escapeHtml(repo.html_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(repo.full_name)}</a></h3>
          <p>${repo.description ? escapeHtml(repo.description) : "No description provided."}</p>
          <div class="meta"><span>${escapeHtml(repo.language || "Unknown language")}</span><span>${escapeHtml(String(repo.stars))} stars</span></div></div>
          <div class="velocity"><strong>${escapeHtml(String(repo.stars_per_day))}</strong><span>stars/day</span></div>`;
        const checkbox = card.querySelector("input"); checkbox.addEventListener("change", () => {
          card.classList.toggle("selected", checkbox.checked);
          $("useCases").replaceChildren();
        });
        card.classList.add("selected"); host.appendChild(card);
      });
      $("generate").disabled = repositories.length === 0;
    }

    function escapeHtml(value) { const span = document.createElement("span"); span.textContent = value; return span.innerHTML; }

    $("generateUseCases").addEventListener("click", async () => {
      const ids = new Set([...document.querySelectorAll(".repo-select:checked")].map(item => Number(item.value)));
      const selected = repositories.filter(repo => ids.has(repo.id));
      if (selected.length < 2 || selected.length > 20) {
        $("error").textContent = "Select between 2 and 20 repositories."; $("error").hidden = false; return;
      }
      $("error").hidden = true;
      $("useCases").replaceChildren();
      $("generateUseCases").disabled = true;
      $("useCasesSpinner").hidden = false;
      $("useCasesLabel").textContent = "Generating use cases...";
      $("status").textContent = "Generating combined use cases...";
      try {
        const payload = await request("/api/use-cases", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({
          candidates:selected, goal:$("goal").value, difficulty:$("difficulty").value, duration:$("duration").value
        })});
        const currentIds = [...document.querySelectorAll(".repo-select:checked")].map(item => Number(item.value));
        if (currentIds.length !== ids.size || currentIds.some(id => !ids.has(id))) {
          $("status").textContent = "Selection changed; generate use cases again.";
          return;
        }
        if (!payload.use_cases.length) {
          $("useCases").textContent = "The available metadata did not support a plausible combination. Try different repositories.";
        } else {
          $("useCases").innerHTML = payload.use_cases.map(useCase => `<article class="idea">
            <h3>${escapeHtml(useCase.title)}</h3>
            <p><strong>Problem:</strong> ${escapeHtml(useCase.problem)}</p>
            <p><strong>How they work together:</strong> ${escapeHtml(useCase.workflow)}</p>
            <ul>${useCase.repositories.map(repo => `<li><a href="https://github.com/${encodeURI(repo.repository)}" target="_blank" rel="noopener noreferrer">${escapeHtml(repo.repository)}</a>: ${escapeHtml(repo.role)}</li>`).join("")}</ul>
            <p><strong>Prototype:</strong> ${escapeHtml(useCase.prototype)}</p>
            <p><strong>Assumptions and risks:</strong> ${escapeHtml(useCase.assumptions_and_risks)}</p>
          </article>`).join("");
        }
        $("status").textContent = `${payload.use_cases.length} combined use cases drafted`;
      } catch (error) {
        $("error").textContent = error.message; $("error").hidden = false; $("status").textContent = "Use-case generation failed";
      } finally {
        $("generateUseCases").disabled = repositories.length < 2;
        $("useCasesSpinner").hidden = true;
        $("useCasesLabel").textContent = "Generate combined use cases";
      }
    });

    $("generate").addEventListener("click", async () => {
      const ids = new Set([...document.querySelectorAll(".repo-select:checked")].map(item => Number(item.value)));
      const selected = repositories.filter(repo => ids.has(repo.id));
      if (!selected.length) { $("error").textContent = "Select at least one repository."; $("error").hidden = false; return; }
      $("error").hidden = true;
      try {
        const payload = await request("/api/ideas", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({
          candidates:selected, goal:$("goal").value, difficulty:$("difficulty").value, duration:$("duration").value
        })});
        renderIdeas(payload.ideas);
        $("status").textContent = `${payload.ideas.length} R&D ideas drafted`;
      } catch (error) {
        $("error").textContent = error.message; $("error").hidden = false;
      }
    });

    function renderIdeas(ideas) {
      $("ideasSection").hidden = false;
      $("ideas").innerHTML = ideas.map(idea => `<article class="idea">
        <h3>#${idea.rank} ${escapeHtml(idea.title)}</h3>
        <p><strong>Repository:</strong> <a href="${idea.repository_url}" target="_blank" rel="noreferrer">${escapeHtml(idea.repository)}</a></p>
        <p><strong>Problem:</strong> ${escapeHtml(idea.problem)}</p>
        <p><strong>Approach:</strong> ${escapeHtml(idea.approach)}</p>
        <p><strong>Duration:</strong> ${escapeHtml(idea.duration)}</p>
        <ul>${idea.outcomes.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
        <p><strong>Milestone:</strong> ${escapeHtml(idea.milestone)}</p>
        <p><strong>Uncertainty:</strong> ${escapeHtml(idea.uncertainty)}</p>
      </article>`).join("");
      const generatedAt = new Date().toISOString();
      ideasMarkdown = "# Ranked R&D Ideas\n\nGenerated: `" + generatedAt + "`\n\n" +
        "## Review Status\n\n- [ ] Facts checked\n- [ ] Repository links checked\n- [ ] Security and prompt-injection risks reviewed\n\n" +
        ideas.map(idea =>
        `## ${idea.rank}. ${idea.title}\n\n- Repository: [${idea.repository}](${idea.repository_url})\n- Problem: ${idea.problem}\n- Approach: ${idea.approach}\n- Duration: ${idea.duration}\n- Milestone: ${idea.milestone}\n- Uncertainty: ${idea.uncertainty}\n\n### Outcomes\n\n${idea.outcomes.map(item => `- ${item}`).join("\n")}`
      ).join("\n\n");
    }

    $("export").addEventListener("click", () => {
      const stamp = new Date().toISOString().replace(/[:.]/g,"-");
      const blob = new Blob([ideasMarkdown], {type:"text/markdown"});
      const url = URL.createObjectURL(blob); const link = document.createElement("a");
      link.href = url; link.download = `repo-pulse-${stamp}-rd-ideas.md`; link.click(); URL.revokeObjectURL(url);
    });

    $("saveDraft").addEventListener("click", async () => {
      const ids = new Set([...document.querySelectorAll(".repo-select:checked")].map(item => Number(item.value)));
      const selected = repositories.filter(repo => ids.has(repo.id));
      if (!selected.length) { $("error").textContent = "Select at least one repository."; $("error").hidden = false; return; }
      try {
        const payload = await request("/api/save-draft", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({
          candidates:selected, goal:$("goal").value, difficulty:$("difficulty").value, duration:$("duration").value
        })});
        $("status").textContent = `Saved ${payload.path}`;
      } catch (error) {
        $("error").textContent = error.message; $("error").hidden = false;
      }
    });
  </script>
</body>
</html>"""


class AgentHandler(BaseHTTPRequestHandler):
    server_version = "RepoPulseAgent/1.0"

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlparse(self.path).path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 1_000_000:
                self.send_json(413, {"error": "Request too large"})
                return
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            if path == "/api/scan":
                self.handle_scan(payload)
            elif path == "/api/ideas":
                self.handle_ideas(payload)
            elif path == "/api/use-cases":
                self.handle_use_cases(payload)
            elif path == "/api/save-draft":
                self.handle_save_draft(payload)
            else:
                self.send_json(404, {"error": "Not found"})
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            self.send_json(400, {"error": str(exc)})

    def handle_scan(self, payload):
        load_dotenv(ROOT / ".env")
        token = os.getenv("GITHUB_TOKEN")
        if not token:
            self.send_json(400, {"error": "GITHUB_TOKEN is required; set it in .env"})
            return

        since = date.fromisoformat(payload["since"])
        as_of = date.fromisoformat(payload["as_of"])
        limit = payload.get("limit", 20)
        topics = payload.get("topics")
        if since >= as_of:
            raise ValueError("--since must precede --as-of")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer from 1 to 100")
        if not isinstance(topics, list) or not topics:
            raise ValueError("Select at least one topic")
        allowed = set(scout.TOPICS)
        if any(topic not in allowed for topic in topics):
            raise ValueError("Unsupported topic")

        try:
            seen = scout.load_seen(scout.STATE)
            candidates = scout.candidates(
                scout.search(token, since, as_of, topics=topics),
                seen,
                as_of,
            )[:limit]
            if payload.get("mark_seen"):
                scout.save_seen(scout.STATE, seen | {repo["id"] for repo in candidates})
            self.send_json(200, {"candidates": candidates})
        except (requests.RequestException, ValueError, KeyError, TypeError, OSError) as exc:
            self.send_json(502, {"error": f"Scout failed: {exc}"})

    def handle_ideas(self, payload):
        candidates = payload.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ValueError("Select at least one repository")
        if len(candidates) > 100:
            raise ValueError("At most 100 repositories can be analyzed")
        ideas = generate_ideas(
            candidates,
            goal=payload.get("goal"),
            difficulty=payload.get("difficulty"),
            duration=payload.get("duration"),
        )
        generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        self.send_json(200, {
            "ideas": ideas,
            "generated_at": generated_at,
        })

    def handle_use_cases(self, payload):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Content-Type must be application/json.")
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            self.send_json(403, {"error": "Cross-origin requests are not allowed."})
            return
        load_dotenv(ROOT / ".env")
        try:
            use_cases = generate_use_cases(
                payload.get("candidates"), os.getenv("OPENAI_API_KEY"),
                payload.get("goal"), payload.get("difficulty"), payload.get("duration"),
            )
        except APIError as exc:
            print(f"OpenAI use-case generation failed: {type(exc).__name__}", file=sys.stderr)
            self.send_json(502, {"error": "OpenAI request failed. Check your API key, model access, and quota."})
            return
        self.send_json(200, {"use_cases": use_cases})

    def handle_save_draft(self, payload):
        candidates = payload.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ValueError("Select at least one repository")
        ideas = generate_ideas(
            candidates,
            goal=payload.get("goal"),
            difficulty=payload.get("difficulty"),
            duration=payload.get("duration"),
        )
        generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        date_stamp = generated_at[:10]
        time_stamp = generated_at[11:19].replace(":", "-")
        output_dir = ROOT / "proposals"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{date_stamp}-{time_stamp}-rd-ideas.md"
        markdown = render_markdown(ideas, generated_at)
        output_path.write_text(markdown, encoding="utf-8")
        self.send_json(200, {
            "path": str(output_path.relative_to(ROOT)),
            "generated_at": generated_at,
        })

    def log_message(self, format, *args):
        sys.stderr.write("%s - - [%s] %s\n" % (
            self.address_string(),
            self.log_date_time_string(),
            format % args,
        ))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)
    load_dotenv(ROOT / ".env")
    server = ThreadingHTTPServer((args.host, args.port), AgentHandler)
    print(f"Repo Pulse R&D Agent running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
