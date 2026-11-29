---
name: pr-review-approve
description: Review someone else's GitHub PR end to end. A high-effort code review keeps only severe or high-priority issues, then one adversarial subagent per finding tries to refute it. The skill drafts a decision (approve / request changes / comment) with short conventional comments, waits for the user's OK, and then posts one review with inline comments. Use when the user invokes /pr-review-approve with a PR link or number, or asks to review, verify and approve or reject a PR.
argument-hint: "<pr-url | pr-number | owner/repo#number>"
---

# PR Review → Verify → Approve

Flow: **review → adversarial verify → draft decision and comments → STOP for the
user's OK → post one review.** Nothing goes to GitHub until the user approves the
exact text in chat.

Ported from my work backup and generalized: no work-specific repos, paths or
tooling. It uses pi's subagents, the `review-pr` prompt and `ask_user_question`.

## Hard rules

1. **Never post, approve or reject without the user's explicit OK** on the drafted
   decision and comments in this conversation. If the user edits the drafts, show
   the final text again only when the edits change meaning; otherwise apply them
   and post.
2. **No AI attribution** in review bodies or comments. No "Generated with" line,
   no trailer.
3. **Read-only on code.** Don't check out branches, edit files or push. Read with
   `git show <ref>:<path>` and `git diff`.
4. **Severe or high priority only.** Leave out style nits, cleanups and
   speculative issues unless the user asks for them.
5. Write comments in plain, direct language. Each one names the concrete failure
   and the fix, in under 100 words.

## Phase 0: Resolve the target

- Accept a PR URL, `owner/repo#N`, or a bare number. For a bare number, take the
  repo from the current directory's `git remote get-url origin`. If ambiguous, ask.
- `gh pr view <N> --repo <owner/repo> --json title,body,author,baseRefName,headRefName,headRefOid,state,files,reviews`.
- Note the **author**. If it is the current `gh` user, GitHub won't allow APPROVE
  or REQUEST_CHANGES, so the decision can only be COMMENT.
- Note the **head SHA** (`headRefOid`). Every inline comment is posted against it.
- **Stacked PRs:** if the base isn't the default branch, find the PR whose head is
  that base branch and read its review comments
  (`gh api repos/<o>/<r>/pulls/<base#>/comments`). Don't re-report a finding
  already raised there; note whether this PR fixes it.
- **Local clone:** look for a local clone of the repo nearby (a folder whose
  `origin` matches). Folder names can differ from repo names. Use `git -C <dir>`
  in a single Bash call. If there is no clone, `gh repo clone` it into a scratch
  directory. Then `git fetch origin <head> <base>`.

## Phase 1: Review

Do a high-effort review with the `review-pr` prompt (or `pi-pr-review`), asking it
to report back **only severe or high-priority issues/gaps**. Give the user a short
status line before moving on.

## Phase 2: Adversarial verification

Launch **one `general-purpose` subagent per finding, in parallel** (pi-herdr-agents).
Give each a self-contained brief:

- The PR URL, the head and base refs, the local clone path, and how to read code:
  `git show <ref>:<path>`. No checkout, no edits, `gh` read-only, never post.
- The claim, with `file:line` and its failure scenario.
- The instruction to **try to refute it** from every angle: a guard elsewhere
  (callers, handler, downstream), intent documented in the PR body, code comments,
  linked or stacked PRs or tickets, whether the triggering state can actually
  occur, test coverage, and whether the impact is real.
- **Cross-repo behavior:** when the impact depends on another service (a consumer,
  a downstream guard), point the agent at that repo's local clone and its open
  PRs. PR descriptions can be stale — a guard may already exist in another repo's
  open PR.
- Output format: verdict **HOLDS / PARTIAL / REFUTED**, `file:line` evidence,
  under 200 words.

Don't predict results. Say a line as each verifier reports. If a verifier surfaces
a new fact that changes the impact of **another** finding, check that fact yourself
before drafting.

## Phase 3: Draft and STOP

Keep findings that HOLD. Narrow PARTIAL ones to what survived. Drop REFUTED
findings and any whose real impact went away. Present all of this in chat:

1. **Recommendation, first and explicit:** "I recommend you **approve** this PR"
   or "I recommend you **reject** this PR (request changes)", with a one-line
   reason, followed by the review body and every inline comment (items 2–3). The
   user approves the decision and the comments together.

   **Default to unblocking the author.** Recommend **approve** with
   **non-blocking** comments and a follow-up PR when the surviving issues:
   - are rare (unusual timing, state or operator action, or off the normal path); or
   - are about **logging, docs, monitoring or alerting**.

   Recommend **reject** (comments labelled `blocking`) only when a finding can
   happen on the normal path and does damage that is hard to undo: data loss or
   corruption, wrong money or tax amounts, emails or external actions sent wrongly
   at scale, a security or PII exposure, or a deploy that breaks a working feature.
   Name the finding and say why a follow-up PR isn't enough. When unsure, approve.
2. **Review body:**
   - Approve: > Changes are good to go. I only found some non-blocking issues
     regarding <area>, which can be fixed in another PR (see inline comments).
   - Reject: > Requesting changes for <finding(s)>, see the inline comments. The
     rest looks good.
3. **Each inline comment:** `path:line` plus its verification verdict, then the
   body in Conventional Comments form:
   > **issue (non-blocking):** <one-line claim>
   >
   > <why it happens, with code names> <concrete failure> <suggested fix>
   - The anchor line must be an added or context line **in this PR's diff** (RIGHT
     side). If the defect sits outside the diff, anchor to the closest related
     diff line and name the real `file:line` in the comment.
4. **Dropped findings:** one line each on why they were dropped.
5. **Side notes** that aren't comments, such as a stale PR description.

Then call `ask_user_question` with the recommendation ("Approve the PR with these
comments?" / "Reject the PR with these comments?"), offering the recommendation
and the alternative. **End the turn and wait.** If the user picks the alternative,
relabel the comments (`blocking` ↔ `non-blocking`) and the review body to match;
show them again only if the meaning changed.

## Phase 4: Post (only after the user's OK)

Write the payload to a scratch JSON file and post **one** review:

```json
{
  "commit_id": "<headRefOid>",
  "event": "APPROVE | REQUEST_CHANGES | COMMENT",
  "body": "<review body>",
  "comments": [
    {"path": "<file>", "line": 1, "side": "RIGHT", "body": "<comment>"}
  ]
}
```

```bash
gh api repos/<owner>/<repo>/pulls/<N>/reviews --method POST --input <file.json> --jq '"\(.state) \(.html_url)"'
```

- If the head SHA moved since the review, re-fetch it and check the anchor lines
  still exist before posting. If they changed, tell the user.
- Confirm afterwards with
  `gh api repos/<owner>/<repo>/pulls/<N>/comments --jq '.[] | "\(.path):\(.line) \(.body[0:60])"'`.
- Report the review link, the decision and where each comment landed. Note any
  comment you had to re-anchor and why.