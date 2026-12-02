#!/usr/bin/env python3
"""Session digest: summarize recent pi sessions per project using a cheap model.

Phase 1 (deterministic): scan ~/.pi/agent/sessions, extract a compact evidence
digest per session (title, tail messages, pending tasks, PR/artifact links,
open-in-herdr flag).
Phase 2 (cheap LLM): one headless `pi -p --no-session --model <cheap>` call per
project turns the evidence into a concise plain-English markdown section.

Stdlib only. Run with --json-only to skip the LLM phase.
"""

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULTS = {
    "days": 14,
    "max_per_project": 5,
    "min_user_msgs": 3,
    "model": None,
    "concurrency": 4,
    "llm_timeout": 180,
    "sessions_dir": str(Path.home() / ".pi/agent/sessions"),
    "exclude_cwd_prefixes": ["/tmp", "/private/tmp", "/var/folders", "/private/var/folders"],
}

PR_URL_RE = re.compile(r"https?://(?:www\.)?(?:github\.com|gitlab\.com)/[^\s\"'<>)]+/(?:pull|merge_requests|issues)/\d+")
PLACEHOLDER_URL_RE = re.compile(r"/(OWNER|REPO|owner|repo|example|your-org|your-repo)/", re.I)
ART_CREATED_RE = re.compile(r"Created \w+ artifact (\S+) at (\S+?)\.?\s")
ART_RENDER_RE = re.compile(r"Artifact (\S+) rendered successfully.*?Preview: (\S+)")
ART_EXPORT_RE = re.compile(r"Exported artifact (\S+) to (\S+?) \(")
HERDR_CORE_TERMINALS = Path.home() / ".local/state/herdr-core/default/terminals.json"


def session_name_from_title(title):
    """pi sets terminal title to '<app> - <session name> - <cwd basename>'."""
    for prefix in ("π - ", "pi - "):
        if title.startswith(prefix):
            rest = title[len(prefix):]
            return rest.rsplit(" - ", 1)[0].strip() if " - " in rest else rest.strip()
    return None
PR_CMD_RE = re.compile(r"\b(?:gh\s+pr\s+create|glab\s+mr\s+create|hub\s+pull-request)\b")
ARTIFACT_TOOLS = {"scaffold_artifact", "render_artifact", "export_artifact", "preview_export"}
TASK_TOOLS = {"task_list_set", "task_list_add", "task_list_update", "task_list_clear"}
SHELL_TOOLS = {"bash", "ctx_execute", "ctx_batch"}


def trunc(s, n):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def text_of(content):
    """Extract plain text from a message content field (str or block list)."""
    if isinstance(content, str):
        return content
    out = []
    if isinstance(content, list):
        for b in content:
            if isinstance(b, dict) and b.get("type") == "text":
                out.append(b.get("text") or "")
            elif isinstance(b, str):
                out.append(b)
    return "\n".join(out)


def parse_session(path):
    """Stream one session jsonl; return compact evidence dict or None."""
    info = {"file": str(path), "id": None, "cwd": None, "started": None,
            "title": None, "model": None, "last_activity": None,
            "user_msgs": 0, "assistant_msgs": 0}
    user_texts, asst_texts = [], []
    tasks = {}  # id -> {label, status, note}
    task_seq = 0
    pr_urls, pr_cmds, artifacts = set(), [], []
    artifact_calls = {}  # toolCallId -> args
    last_ts = None

    try:
        fh = open(path, "r", encoding="utf-8", errors="replace")
    except OSError:
        return None
    with fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = e.get("type")
            ts = e.get("timestamp")
            if ts and (last_ts is None or ts > last_ts):
                last_ts = ts
            if t == "session":
                info["id"] = e.get("id")
                info["cwd"] = e.get("cwd")
                info["started"] = ts
            elif t == "session_info":
                name = (e.get("name") or "").strip()
                info["title"] = name or None
            elif t == "model_change":
                info["model"] = f"{e.get('provider')}/{e.get('modelId')}"
            elif t == "message":
                m = e.get("message") or {}
                role = m.get("role")
                content = m.get("content")
                if role == "user":
                    txt = text_of(content).strip()
                    if txt:
                        info["user_msgs"] += 1
                        user_texts.append(txt)
                elif role == "assistant":
                    info["assistant_msgs"] += 1
                    txt = text_of(content).strip()
                    if txt:
                        asst_texts.append(txt)
                    if isinstance(content, list):
                        for b in content:
                            if not isinstance(b, dict) or b.get("type") != "toolCall":
                                continue
                            name, args = b.get("name"), b.get("arguments") or {}
                            if name in TASK_TOOLS:
                                if name == "task_list_set":
                                    tasks = {}
                                    task_seq = 0
                                    for label in args.get("tasks") or []:
                                        task_seq += 1
                                        tasks[task_seq] = {"label": trunc(str(label), 120), "status": "pending"}
                                elif name == "task_list_add":
                                    for label in args.get("tasks") or []:
                                        task_seq += 1
                                        tasks[task_seq] = {"label": trunc(str(label), 120), "status": "pending"}
                                elif name == "task_list_update":
                                    tid = args.get("id")
                                    if tid in tasks:
                                        tasks[tid]["status"] = args.get("status") or tasks[tid]["status"]
                                        if args.get("note"):
                                            tasks[tid]["note"] = trunc(str(args["note"]), 120)
                                elif name == "task_list_clear":
                                    tasks = {}
                            elif name in ARTIFACT_TOOLS:
                                artifact_calls[b.get("id")] = {"tool": name, "args": args}
                            elif name in SHELL_TOOLS:
                                cmd = args.get("command") or args.get("code") or ""
                                if isinstance(cmd, str) and PR_CMD_RE.search(cmd):
                                    pr_cmds.append(trunc(cmd, 200))
                                for u in PR_URL_RE.findall(cmd if isinstance(cmd, str) else ""):
                                    pr_urls.add(u)
                elif role == "toolResult":
                    txt = text_of(content)
                    for u in PR_URL_RE.findall(txt):
                        pr_urls.add(u)
                    tcid = m.get("toolCallId")
                    if tcid in artifact_calls:
                        rec = artifact_calls.pop(tcid)
                        a = rec["args"]
                        aid = a.get("id")
                        path = a.get("path") or a.get("outputPath")
                        url = None
                        mcre = ART_CREATED_RE.search(txt)
                        if mcre:
                            aid = aid or mcre.group(1)
                            path = path or mcre.group(2).rstrip(".")
                        mre = ART_RENDER_RE.search(txt)
                        if mre:
                            aid = aid or mre.group(1)
                            url = mre.group(2)
                        mex = ART_EXPORT_RE.search(txt)
                        if mex:
                            aid = aid or mex.group(1)
                            path = mex.group(2)  # exported file is the durable link
                        if aid or path or url:
                            artifacts.append({"id": aid, "title": a.get("title"),
                                              "path": path, "url": url,
                                              "ok": not m.get("isError")})
    if not info["cwd"] or not info["id"]:
        return None
    info["last_activity"] = last_ts or info["started"]
    info["first_ask"] = trunc(user_texts[0], 300) if user_texts else None
    info["recent_user_msgs"] = [trunc(t, 400) for t in user_texts[-5:]]
    info["last_assistant_texts"] = [trunc(t, 600) for t in asst_texts[-5:]]
    info["pending_tasks"] = [
        {"label": v["label"], "status": v["status"], **({"note": v["note"]} if v.get("note") else {})}
        for v in tasks.values() if v["status"] in ("pending", "in_progress", "blocked")
    ][:8]
    info["prs"] = sorted(u for u in pr_urls if not PLACEHOLDER_URL_RE.search(u))[:6]
    info["pr_commands"] = pr_cmds[-3:]
    merged = {}
    for a in artifacts:
        key = a.get("id") or a.get("path") or a.get("url")
        prev = merged.get(key, {})
        merged[key] = {**prev, **{k: v for k, v in a.items() if v is not None}}
    info["artifacts"] = list(merged.values())[-6:]
    for u in PR_URL_RE.findall("\n".join(asst_texts[-5:])):
        if u not in info["prs"] and len(info["prs"]) < 6 and not PLACEHOLDER_URL_RE.search(u):
            info["prs"].append(u)
    return info


def live_pi_processes():
    """[(pid, cwd, start_naive_local)] for running pi processes."""
    out = []
    try:
        pids = subprocess.run(["pgrep", "-x", "pi"], capture_output=True, text=True, timeout=10).stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        return out
    for pid in pids:
        cwd, start = None, None
        try:
            r = subprocess.run(["lsof", "-a", "-d", "cwd", "-p", pid, "-Fn"],
                               capture_output=True, text=True, timeout=10)
            for ln in r.stdout.splitlines():
                if ln.startswith("n/"):
                    cwd = ln[1:]
                    break
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            r = subprocess.run(["ps", "-o", "lstart=", "-p", pid], capture_output=True, text=True, timeout=10)
            start = datetime.strptime(r.stdout.strip(), "%a %b %d %H:%M:%S %Y")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        if cwd:
            out.append((int(pid), cwd, start))
    return out


def herdr_core_live_panes():
    """[(pid, cwd, session_name_from_title)] for live pi panes in herdr-core."""
    out = []
    try:
        d = json.loads(HERDR_CORE_TERMINALS.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return out
    for t in (d.get("terminals") or {}).values():
        if t.get("state") != "live":
            continue
        fg = t.get("foreground") or {}
        name = fg.get("name") or ""
        argv = fg.get("argv") or []
        is_pi = name == "pi" or any(isinstance(a, str) and os.path.basename(a) == "pi" for a in argv)
        if not is_pi:
            continue
        title = t.get("title") or ""
        sess_name = session_name_from_title(title)
        out.append((fg.get("pid"), fg.get("cwd") or t.get("cwd"), sess_name))
    return out


def mark_open(projects):
    for p in projects:
        for s in p["sessions"]:
            s["open"] = False
    by_cwd = {p["cwd"]: p["sessions"] for p in projects}

    def flag(s):
        s["open"] = True

    # 1) herdr-core live panes: match terminal title (session name) within cwd.
    core_pids = set()
    for pid, cwd, sess_name in herdr_core_live_panes():
        core_pids.add(pid)
        sessions = by_cwd.get(cwd) or []
        if sess_name:
            matches = [s for s in sessions if (s.get("title") or "") == sess_name]
            if matches:
                flag(max(matches, key=lambda s: s["last_activity"] or ""))
                continue
        # title missing/renamed: fall back to process-start proximity below
        if pid:
            for _, pcwd, start in live_pi_processes_cached():
                if pcwd == cwd and start:
                    _flag_by_start(sessions, start)
                    break

    # 2) pi processes outside herdr-core (or unmatched panes): start-time proximity.
    for pid, cwd, start in live_pi_processes_cached():
        if pid in core_pids or start is None:
            continue
        _flag_by_start(by_cwd.get(cwd) or [], start)


def _flag_by_start(sessions, start):
    for s in sessions:
        if s.get("open"):
            continue
        try:
            st = datetime.fromisoformat(s["started"].replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
        except (ValueError, AttributeError, TypeError):
            continue
        if abs((st - start).total_seconds()) <= 120:
            s["open"] = True
            return


_LIVE_CACHE = None


def live_pi_processes_cached():
    global _LIVE_CACHE
    if _LIVE_CACHE is None:
        _LIVE_CACHE = live_pi_processes()
    return _LIVE_CACHE


def collect(cfg):
    cutoff = datetime.now(timezone.utc) - timedelta(days=cfg["days"])
    cutoff_iso = cutoff.strftime("%Y-%m-%dT%H:%M:%S")
    root = Path(cfg["sessions_dir"])
    by_cwd = {}
    for proj_dir in sorted(root.iterdir()) if root.is_dir() else []:
        if not proj_dir.is_dir():
            continue
        for f in proj_dir.glob("*.jsonl"):
            try:
                if datetime.fromtimestamp(f.stat().st_mtime, timezone.utc) < cutoff:
                    continue
            except OSError:
                continue
            s = parse_session(f)
            if not s:
                continue
            if (s["last_activity"] or "") < cutoff_iso:
                continue
            if any(s["cwd"].startswith(p) for p in cfg["exclude_cwd_prefixes"]):
                continue
            by_cwd.setdefault(s["cwd"], []).append(s)
    # Detect open sessions BEFORE filtering: open-but-trivial sessions are
    # exactly the ones the user wants to see (and close).
    all_projects = [{"cwd": c, "name": Path(c).name or c, "sessions": ss}
                    for c, ss in by_cwd.items()]
    mark_open(all_projects)
    projects = []
    for p in all_projects:
        sessions = p["sessions"]
        opened = [s for s in sessions if s.get("open")]
        closed = [s for s in sessions
                  if not s.get("open") and s["user_msgs"] >= cfg["min_user_msgs"]]
        closed.sort(key=lambda s: s["last_activity"] or "", reverse=True)
        sel = opened + closed[: cfg["max_per_project"]]
        if not sel:
            continue
        sel.sort(key=lambda s: s["last_activity"] or "", reverse=True)
        projects.append({"cwd": p["cwd"], "name": p["name"], "sessions": sel})
    projects.sort(key=lambda p: p["sessions"][0]["last_activity"] or "", reverse=True)
    return projects


SYSTEM_PROMPT = """You are a terse technical summarizer. Output only GitHub-flavored markdown body text: NO headings (no #), NO horizontal rules (---), NO code fences, NO emoji, NO preamble.

Given JSON describing recent pi coding-agent sessions in ONE project, output exactly:
1. First line(s): a plain-text overview paragraph, 1-2 sentences, synthesizing what the user was working on across these sessions and where things stand overall.
2. Then one bullet block per session, in the given order, using EXACTLY this shape:
- **<topic, max 7 words>** — <one sentence: what the user was trying to do at the END of the session>. Prefer the given title only if it still matches the end-of-session work; otherwise infer a better topic from the messages.
  - Pending: <short comma-separated unresolved/todo items, or "none">
  - Links: <markdown links for PRs and artifacts using the EXACT urls/paths given; omit this line entirely if there are none>
  - Resume: `cd <cwd> && pi --session <id>` (include ONLY if open is true)

Hard rules: max 90 words per session block; plain English; be concrete; never invent urls, ids, or facts not present in the JSON; ignore trivial pleasantries; total output under 500 words."""


def clean_body(text):
    """Enforce body-only markdown: drop headings, rules, and code fences."""
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("```") or re.match(r"^#{1,6}\s", s) or re.match(r"^-{3,}$", s):
            continue
        out.append(ln)
    return "\n".join(out).strip()


def apply_open_flags(body, proj):
    """Deterministically mark [OPEN] on blocks whose Resume line cites an open session id."""
    body = body.replace(" [OPEN]", "").replace("[OPEN]", "")
    lines = body.splitlines()
    open_ids = {s["id"] for s in proj["sessions"] if s.get("open")}
    for i, ln in enumerate(lines):
        m = re.search(r"pi --session ([0-9a-f-]{36})", ln)
        if not m or m.group(1) not in open_ids:
            continue
        for j in range(i - 1, -1, -1):
            if lines[j].startswith("- "):
                if not lines[j].rstrip().endswith("[OPEN]"):
                    lines[j] = lines[j].rstrip() + " [OPEN]"
                break
    return "\n".join(lines)


def llm_section(proj, cfg):
    payload = []
    for s in proj["sessions"]:
        payload.append({k: s[k] for k in (
            "id", "title", "open", "started", "last_activity", "first_ask",
            "recent_user_msgs", "last_assistant_texts", "pending_tasks",
            "prs", "pr_commands", "artifacts", "model", "user_msgs")})
    msg = (f"Project cwd: {proj['cwd']}\nSessions JSON:\n"
           + json.dumps(payload, ensure_ascii=False)
           + "\n\nWrite the section body now: overview first, then the session blocks.")
    pi = shutil.which("pi")
    if not pi:
        raise RuntimeError("pi CLI not found on PATH")
    cmd = [pi, "-p", "--no-session", "--no-tools", "--no-extensions", "--no-mcp",
           "--no-skills", "--no-prompt-templates", "--no-context-files",
           "--thinking", "off", *(["--model", cfg["model"]] if cfg.get("model") else []),
           "--system-prompt", SYSTEM_PROMPT, "--", msg]
    env = dict(os.environ)
    env.pop("PI_SESSION_FILE", None)
    env.pop("PI_SESSION_ID", None)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=cfg["llm_timeout"],
                       cwd="/tmp", env=env)
    body = apply_open_flags(clean_body(r.stdout), proj)
    if r.returncode != 0 or not body:
        raise RuntimeError(f"pi exited {r.returncode}: {trunc(r.stderr, 300)}")
    return body


def fallback_section(proj):
    lines = ["Overview: recent work across "
             + ", ".join(trunc(s["title"] or s["first_ask"] or "untitled", 60) for s in proj["sessions"])
             + ". (cheap-model summary unavailable; raw extract below)"]
    for s in proj["sessions"]:
        topic = trunc(s["title"] or s["first_ask"] or "untitled", 60)
        flag = " [OPEN]" if s.get("open") else ""
        lines.append(f"- **{topic}**{flag} — last ask: {trunc(s['recent_user_msgs'][-1] if s['recent_user_msgs'] else s['first_ask'] or '', 160)}")
        pend = ", ".join(t["label"] for t in s["pending_tasks"]) or "none"
        lines.append(f"  - Pending: {pend}")
        links = [f"[PR]({u})" for u in s["prs"]]
        links += [f"[artifact: {trunc(a.get('title') or a.get('id') or 'file', 40)}]({a['url'] or a['path']})"
                  for a in s["artifacts"] if a.get("url") or a.get("path")]
        if links:
            lines.append("  - Links: " + " · ".join(links))
        if s.get("open"):
            lines.append(f"  - Resume: `cd {s['cwd']} && pi --session {s['id']}`")
    return "\n".join(lines)


STRUCTURED_SYSTEM_PROMPT = """You are a terse technical summarizer. Output ONLY a valid JSON object, no code fences, no commentary:
{"overview": "<1-2 plain-English sentences synthesizing the user's work across these sessions and where things stand>",
 "sessions": [{"id": "<exact session id>", "topic": "<max 7 words>", "goal": "<one sentence: what the user was trying to do at the END of this session>", "pending": ["<short unresolved/todo item>", ...], "links": [{"label": "<e.g. PR #78 or artifact name>", "url": "<EXACT url or file path from the evidence>"}]}]}

Rules: one entry per given session, same order; prefer the given title as topic only if it still matches the end-of-session work, else infer from messages; pending comes from pending_tasks and clearly unfinished asks (empty array if none); links ONLY from prs/artifacts evidence, never invented; plain English; concrete; goal under 25 words; total JSON under 600 words."""


def session_payload(s):
    return {k: s[k] for k in (
        "id", "title", "open", "started", "last_activity", "first_ask",
        "recent_user_msgs", "last_assistant_texts", "pending_tasks",
        "prs", "pr_commands", "artifacts", "model", "user_msgs")}


def run_cheap(system_prompt, msg, cfg):
    pi = shutil.which("pi")
    if not pi:
        raise RuntimeError("pi CLI not found on PATH")
    cmd = [pi, "-p", "--no-session", "--no-tools", "--no-extensions", "--no-mcp",
           "--no-skills", "--no-prompt-templates", "--no-context-files",
           "--thinking", "off", *(["--model", cfg["model"]] if cfg.get("model") else []),
           "--system-prompt", system_prompt, "--", msg]
    env = dict(os.environ)
    env.pop("PI_SESSION_FILE", None)
    env.pop("PI_SESSION_ID", None)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=cfg["llm_timeout"],
                       cwd="/tmp", env=env)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"pi exited {r.returncode}: {trunc(r.stderr, 300)}")
    return r.stdout.strip()


def fallback_summary(s):
    links = [{"label": "PR", "url": u} for u in s.get("prs", [])]
    for a in s.get("artifacts", []):
        target = a.get("path") or a.get("url")
        if target:
            links.append({"label": trunc(a.get("title") or a.get("id") or "artifact", 40), "url": target})
    last_ask = (s.get("recent_user_msgs") or [None])[-1] or s.get("first_ask") or ""
    return {
        "topic": trunc(s.get("title") or s.get("first_ask") or "untitled", 60),
        "goal": trunc(last_ask, 160),
        "pending": [t["label"] for t in s.get("pending_tasks", [])],
        "links": links[:6],
    }


def llm_project_structured(proj, cfg, sessions):
    msg = (f"Project cwd: {proj['cwd']}\nSessions JSON:\n"
           + json.dumps([session_payload(s) for s in sessions], ensure_ascii=False)
           + "\n\nReturn the JSON object now.")
    raw = run_cheap(STRUCTURED_SYSTEM_PROMPT, msg, cfg)
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    data = json.loads(raw)
    by_id = {x.get("id"): x for x in data.get("sessions", []) if isinstance(x, dict)}
    out = {}
    for s in sessions:
        x = by_id.get(s["id"]) or {}
        fb = fallback_summary(s)
        out[s["id"]] = {
            "topic": trunc(str(x.get("topic") or fb["topic"]), 80),
            "goal": trunc(str(x.get("goal") or fb["goal"]), 220),
            "pending": [trunc(str(p), 140) for p in (x.get("pending") or fb["pending"]) if p][:8],
            "links": [{"label": trunc(str(l.get("label") or "link"), 50), "url": str(l["url"])}
                      for l in (x.get("links") or fb["links"]) if isinstance(l, dict) and l.get("url")][:6],
        }
    overview = trunc(str(data.get("overview") or ""), 400)
    return overview, out


def project_sig(sessions):
    return "|".join(sorted(f"{s['id']}:{s['mtime_ns']}:{s['size']}" for s in sessions))


def update_cache(cfg, cache_path):
    projects = collect(cfg)
    for p in projects:
        for s in p["sessions"]:
            st = os.stat(s["file"])
            s["mtime_ns"] = st.st_mtime_ns
            s["size"] = st.st_size
    old = {}
    old_projects = {}
    try:
        prev = json.loads(Path(cache_path).read_text(encoding="utf-8"))
        if prev.get("version") == 1 and prev.get("days") == cfg["days"]:
            for p in prev.get("projects", []):
                old_projects[p["cwd"]] = p
                for s in p.get("sessions", []):
                    old[s["id"]] = s
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        pass

    llm_calls = 0
    reused = 0
    results = {}

    def work(p):
        nonlocal llm_calls
        prev = old_projects.get(p["cwd"])
        sig = project_sig(p["sessions"])
        if prev and prev.get("sig") == sig and all(s["id"] in old and old[s["id"]].get("summary") for s in p["sessions"]):
            return p["cwd"], prev.get("overview", ""), {s["id"]: old[s["id"]]["summary"] for s in p["sessions"]}, False
        changed = [s for s in p["sessions"]
                   if not (s["id"] in old and old[s["id"]].get("mtime_ns") == s["mtime_ns"]
                           and old[s["id"]].get("size") == s["size"] and old[s["id"]].get("summary"))]
        summaries = {s["id"]: old[s["id"]]["summary"] for s in p["sessions"]
                     if s["id"] in old and s not in changed and old[s["id"]].get("summary")}
        overview = prev.get("overview", "") if prev else ""
        if changed:
            try:
                ov, new = llm_project_structured(p, cfg, changed)
                summaries.update(new)
                overview = ov or overview
                llm_calls += 1
            except Exception as e:
                print(f"warning: LLM failed for {p['cwd']}: {e}", file=sys.stderr)
                for s in changed:
                    summaries.setdefault(s["id"], fallback_summary(s))
        for s in p["sessions"]:
            summaries.setdefault(s["id"], fallback_summary(s))
        if not overview:
            overview = "Recent work: " + "; ".join(summaries[s["id"]]["topic"] for s in p["sessions"]) + "."
        return p["cwd"], overview, summaries, True

    with concurrent.futures.ThreadPoolExecutor(max_workers=cfg["concurrency"]) as ex:
        futs = [ex.submit(work, p) for p in projects]
        for fut in concurrent.futures.as_completed(futs):
            cwd, overview, summaries, refreshed = fut.result()
            results[cwd] = (overview, summaries)
            if not refreshed:
                reused += 1

    out_projects = []
    for p in projects:
        overview, summaries = results[p["cwd"]]
        out_projects.append({
            "cwd": p["cwd"], "name": p["name"], "overview": overview,
            "sig": project_sig(p["sessions"]),
            "sessions": [{**s, "summary": summaries[s["id"]]} for s in p["sessions"]],
        })
    cache = {
        "version": 1, "days": cfg["days"], "model": cfg["model"],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "projects": out_projects,
    }
    Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
    tmp = str(cache_path) + ".tmp"
    Path(tmp).write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, cache_path)
    n_sess = sum(len(p["sessions"]) for p in out_projects)
    print(json.dumps({"ok": True, "cache": str(cache_path), "projects": len(out_projects),
                      "sessions": n_sess, "llm_calls": llm_calls, "projects_reused": reused}))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int)
    ap.add_argument("--max-per-project", type=int)
    ap.add_argument("--min-user-msgs", type=int)
    ap.add_argument("--model")
    ap.add_argument("--concurrency", type=int)
    ap.add_argument("--llm-timeout", type=int)
    ap.add_argument("--sessions-dir")
    ap.add_argument("--json-only", action="store_true", help="print raw evidence JSON, skip LLM")
    ap.add_argument("--cache", metavar="PATH", help="write/update structured summary cache JSON (for UIs); prints tiny status")
    ap.add_argument("--config", default=str(Path(__file__).resolve().parent.parent / "config.json"))
    args = ap.parse_args()

    cfg = dict(DEFAULTS)
    cfg_path = Path(args.config)
    if cfg_path.is_file():
        try:
            cfg.update(json.loads(cfg_path.read_text()))
        except (OSError, json.JSONDecodeError) as e:
            print(f"warning: bad config {cfg_path}: {e}", file=sys.stderr)
    for k in ("days", "max_per_project", "min_user_msgs", "model", "concurrency", "llm_timeout", "sessions_dir"):
        v = getattr(args, k.replace("-", "_"), None)
        if v is not None:
            cfg[k] = v

    projects = collect(cfg)
    if args.cache:
        update_cache(cfg, args.cache)
        return
    if args.json_only:
        print(json.dumps({"days": cfg["days"], "projects": projects}, ensure_ascii=False, indent=1))
        return
    if not projects:
        print(f"No non-trivial pi sessions found in the last {cfg['days']} days.")
        return

    bodies = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=cfg["concurrency"]) as ex:
        futs = {ex.submit(llm_section, p, cfg): p["cwd"] for p in projects}
        for fut in concurrent.futures.as_completed(futs):
            cwd = futs[fut]
            try:
                bodies[cwd] = fut.result()
            except Exception as e:
                print(f"warning: LLM failed for {cwd}: {e}", file=sys.stderr)
                bodies[cwd] = None

    n_sess = sum(len(p["sessions"]) for p in projects)
    n_open = sum(1 for p in projects for s in p["sessions"] if s.get("open"))
    today = datetime.now().strftime("%Y-%m-%d")
    out = [f"# Session digest — last {cfg['days']} days",
           f"{len(projects)} projects · {n_sess} sessions · {n_open} still open · {today}"]
    for p in projects:
        out.append(f"\n## {p['name']}\n`{p['cwd']}`\n")
        out.append(bodies[p["cwd"]] or fallback_section(p))
    print("\n".join(out))


if __name__ == "__main__":
    main()
