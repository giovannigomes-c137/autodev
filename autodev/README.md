# AutoDev — autonomous multi-agent dev on ONE machine

A portable, **local** kit that turns a single Claude Code session into an
autonomous team: you describe a task in any project, and it **plans → designs (for UI)
→ builds (in parallel) → reviews → fixes → ships** by itself.

No second machine, no background daemons — just subagents in **one** session.

## Why this works on one machine (the key idea)

Modern Claude Code has **subagents** and a **Workflow engine**: a *single* session
can spawn many agents that run **in parallel**. So one session acts as a whole team —
no supervisors, no PID files, no second machine, no background daemon.

Five roles, spawned on demand instead of looping forever:

| role | agent |
| --- | --- |
| Architect | `autodev-architect` (plans, never codes) |
| Builder ×3 | `autodev-builder` (codes; several run in parallel) |
| Critic | `autodev-critic` (reviews diff, never codes) |
| QA | `autodev-qa` (tests only) |
| *(new)* Designer | `autodev-designer` (UI only — brand + design direction, then critiques the real pixels) |
| Tech Lead + Foreman | **you don't run these** — the orchestrator (the main session) is both |

## What's installed (all under `~/.claude/`, local only)

```
~/.claude/
├── agents/
│   ├── autodev-architect.md   # plans, decomposes into parallel-safe phases
│   ├── autodev-builder.md     # writes code + tests for one phase
│   ├── autodev-critic.md      # reviews the diff, severity-tagged findings
│   ├── autodev-qa.md          # runs/writes tests (test files only)
│   └── autodev-designer.md    # UI only — design direction + visual critique
├── commands/
│   ├── autodev.md             # /autodev — flexible orchestrator (day to day)
│   ├── autodev-ultra.md       # /autodev-ultra — Workflow pipeline (big/risky)
│   └── autodev-designer.md    # /autodev-designer — design-led UI pipeline
└── autodev/
    ├── README.md              # this file
    ├── build-deck.py          # the text PDF deck (what changed, plain-language)
    ├── build-visual-deck.py   # the before/after visual deck (UI tasks)
    ├── brands/<client>/       # persistent per-client brand kit + deck brand cache
    ├── night-orchestrator.md  # headless "brain" for overnight runs
    └── autodev-night.ps1      # overnight loop runner (Windows)
```

Nothing is sent anywhere. These are plain config files on your machine.

## How to use it (in ANY project)

```
cd any-project
claude
> /autodev add a /health endpoint that returns 200 with the DB disconnected
```

or, for a large/risky change:

```
> /autodev-ultra migrate the auth layer from sessions to JWT, keep both during rollout
```

or, for a **design / landing** task (UI-only, design-led):

```
> /autodev-designer redesign the pricing page to match the Ember brand
```

That's it. The orchestrator will:

1. **Plan** — spawn the Architect to explore the repo and split the work into
   phases, naming its assumptions.
2. **Design (UI tasks only)** — for frontend/landing work, spawn the **Designer**:
   it anchors to the **real brand** (repo tokens + the client's site + product
   photos), captures the **BEFORE** screenshots, and writes `.agents/DESIGN.md` that
   Builders follow as law.
3. **Build in parallel** — fan out Builders on phases whose files don't overlap
   (concurrently), sequential where they do.
4. **Review** — run Critic + QA at the same time over the diff. For UI tasks the
   Designer then re-renders, captures the **AFTER**, critiques the real pixels, and
   writes `.agents/DESIGN-REPORT.md`.
5. **Fix by severity** — route critical/high findings + test failures back to
   Builders; loop (capped at 3 rounds) until clean and green.
6. **Ship** — run the project's lint/typecheck/test, then commit (Conventional
   Commits, no `Co-Authored-By`) and **push to a feature branch** `autodev/<slug>`.

**Every run ends with a simple, branded presentation.** When the work ships,
AutoDev writes a short **plain-language** `.agents/SUMMARY.md` and turns it into a
clean **PDF deck anyone can read** (cover + one slide per topic + closing) saved to
your **Desktop**. Keep it simple and non-technical — the deck shows only that story.
**For UI tasks it also builds a before/after deck** (`build-visual-deck.py`) — each
BEFORE paired with its AFTER side by side (ANTES/DEPOIS), styled with the client's accent.

**Per-project branding (logo + colours).** If the repo has a `.autodev/brand.json`
with the company site — `{"url": "https://your-company.com"}` — (or you pass
`--site <url>`), the deck is auto-**branded**: it fetches the company **logo** and
derives the **brand colour** from the site's CSS, and styles every slide in it
(text contrast auto-adjusts). Brand assets cache globally under
`~/.claude/autodev/brands/`, so the repo isn't touched; `--refresh-brand` re-fetches.
Monochrome logos / SPAs that hide the colour fall back to the default theme.
Needs Python + `reportlab` + `pillow`.

### Resume an interrupted run (checkpoint)

Every run keeps a tiny ledger at **`.agents/RUN.md`** — the task, the branch, which steps
are done, and what a resume needs (baseline counts, brand kit, phases, open findings). If a
run is interrupted (closed session, crash, you stop it), just run **`/autodev --resume`** in
the same project — it reads the ledger and continues from the **Next step** instead of
redoing the plan/build. `/autodev-ultra` also resumes its Workflow natively via the run's
`runId`. The ledger is marked `COMPLETE` when it ships.

### The design layer (UI / landing tasks)

`autodev-designer` (opus) is the design brain — it only wakes for UI work:

- **Palette from the real brand**, not the generic AI default: it reads the repo's
  tokens, the client's **site** (WebFetch), and any **product/brand photos** you drop
  into `.agents/brand/` (it sees images and pixel-picks the colours), noting each
  token's source in `DESIGN.md`.
- **Remembered per client**: the derived kit (palette, fonts, logo, sources) is saved to
  `~/.claude/autodev/brands/<client>/brand.json` and **reused on every future project for
  that client** — consistent brand, no re-asking.
- **Before → after**: it screenshots the target routes while the tree is still
  original (`.agents/shots/before-*`), then again after the build (`after-*`), at
  desktop + mobile — so every shot pairs.
- **It owns the design report** — `.agents/DESIGN-REPORT.md` (palette used, before→after
  per route, visual verdict), which becomes the before/after deck.

`/autodev-ultra` has the same layer (a **Design** phase in its Workflow + a visual-review
pass). The orchestrators only coordinate — the Designer owns all visual/screenshot/report work.
You can also run the Designer **on its own** with **`/autodev-designer`** — a design-led
redesign, or `--audit` for a review-only pass on a page that already exists.

### `/autodev` vs `/autodev-ultra`

| | `/autodev` | `/autodev-ultra` |
| --- | --- | --- |
| Engine | orchestrator drives subagents directly | Claude Code **Workflow** pipeline |
| Parallelism | **parallel builds** on disjoint files + parallel review | **exhaustive, adversarial review** (many lenses + skeptic voting); sequential builds |
| Best for | everyday features/fixes | large, risky, security-sensitive work |
| Model | **Sonnet 5** — orchestrator + all subagents (cost-saving) | **Opus** — quality on big/risky work |
| Cost | moderate | high (many agents) |

**`/autodev-designer`** is the UI-only, **design-led** variant — same brand / before-after /
report machinery, but it skips the Architect/Critic/QA fan-out. Best for landing pages and
visual polish; add `--audit <route>` to review an existing page **without changing code**.
Like `/autodev`, it runs the orchestrator + all its subagents on **Sonnet 5** to keep cost
down. Need Opus-grade design depth? Run the design layer inside `/autodev-ultra` instead.

## What each role does

Each subagent carries real depth, not just a title:

| Role | What it brings |
| --- | --- |
| Architect | risk scoring (1–10 + factors), STRIDE threat models, fitness functions, atomic-migration rule, tech-debt signals |
| Builder | pre-flight checks, post-edit error checklist (renames/signatures/test-count/security), JSDoc on new exports |
| Critic | semantic security review, architectural security (RLS/auth/webhooks), supply-chain + dead-code + breaking-change + deprecation checks, cross-cutting partial-migration detection, fuzz scenarios |
| QA | acceptance/TDD, property-based, destructive/adversarial categories, mutation/coverage/chaos/fitness, flaky quarantine |
| Designer | brand-anchored design tokens + a look-at-the-pixels visual feedback loop (UI/landing only) |

External tools (Stryker, Knip, madge, MSW, fast-check, `/security-review`,
CodeRabbit) are treated as **optional** — each role uses them *if the project has
them*, else skips silently. So the kit runs in any project without those installed.

## Safety (built in)

- **Never** works on `main`/`master`/`develop` — always a feature branch.
- **Never** `reset --hard`, `push --force`, or `rebase` shared history.
- **Never** commits `.env*` / secrets.
- No git repo → it does the work, runs the gate, and stops before git.
- **No false "done"** — every role reports real results; missing creds/services are
  surfaced, not faked.

You chose **full autonomy** (commit + push to a feature branch). To dial it back,
edit `~/.claude/commands/autodev.md` step 6 — e.g. "commit but do not push", or
"stop before committing and show the diff".

## Overnight (100% autonomous, unattended)

For "set it going and go to sleep" runs there's a loop runner that re-invokes
**headless** Claude Code in an **isolated git worktree** until the task is done or
a budget/stop condition hits — an unattended, single-loop AFK pattern.

```
~/.claude/autodev/night-orchestrator.md   # the brain of each headless round
~/.claude/autodev/autodev-night.ps1        # the loop runner (Windows PowerShell)
```

**Run it:**
```powershell
powershell -ExecutionPolicy Bypass -File $HOME\.claude\autodev\autodev-night.ps1 `
  -Task "add full CRUD for the projects resource with tests and docs" `
  -RepoPath "C:\Users\Giovanni\my-project"
```

What happens, each round, **unattended**:
1. Creates (once) an isolated worktree `..\<repo>.night-<slug>` on branch
   `autodev/night-<slug>` — your real working tree and `main` are never touched.
2. Runs `claude -p ... --permission-mode bypassPermissions` with the Night
   Orchestrator prompt → it does **one bounded chunk** (plan, or a build wave, or a
   review→fix round) using the `autodev-*` subagents, **commits + pushes** the
   branch, and updates `.agents/PROGRESS.md`.
3. Loops until `.agents/DONE`, or a budget cap, or you stop it.

**Controls (all params, with defaults):** `-MaxHours 8`, `-MaxIterations 30`,
`-MaxConsecutiveFailures 3`, `-MaxTurns 60`, `-Model ""` (inherit), `-SleepSeconds 20`.

**Stop it any time:** create the file `<worktree>\.agents\STOP` — the current round
finishes its safety exit and the loop ends.

**In the morning:** `git -C "<worktree>" log --oneline` (branch `autodev/night-<slug>`);
read `<worktree>\.agents\night.log` and `PROGRESS.md`. Merge the branch if you like it.

**Start at a set time (optional, Windows Task Scheduler):**
```powershell
schtasks /create /tn "AutoDevNight" /sc once /st 23:30 /tr `
  "powershell -ExecutionPolicy Bypass -File %USERPROFILE%\.claude\autodev\autodev-night.ps1 -Task \"...\" -RepoPath \"C:\path\""
```

> Verified: the setup mechanics (worktree, branch, task file, budget caps) were
> smoke-tested on this machine. A full overnight run hasn't been done yet — that's
> the real test, and it spends tokens.

### ⚠️ Read before using overnight

- `bypassPermissions` means **no approval all night** — the agent runs any command
  on its own. The defence is **isolation (worktree) + budget caps + the STOP file**,
  not "it asks first". Don't run it elevated/as admin.
- It **commits and pushes the feature branch** while you sleep — you wake up to a
  branch to review, **never** to changes on `main`. Review before merging.
- It can still produce wrong code or get stuck; the caps + STOP bound the damage,
  but treat the output as a fast junior team's overnight draft, not a guarantee.

## Honest limits

- **~10 agents run at once** (Claude Code's cap) — extra phases queue. Real
  parallelism, not infinite.
- **Token usage** scales with fan-out; your **Max** plan helps, but big
  `/autodev-ultra` runs are heavy.
- **The session must stay open** while it runs. For unattended/overnight runs,
  wrap it with `/loop` (e.g. a periodic `/autodev finish the open phases in .agents/`).
- It's **autonomous, not omniscient** — it states assumptions and ships a branch;
  you review the branch. Treat it like a fast junior team, not a guarantee.

## Optional hardening

Add a global git-safety allow/deny list to `~/.claude/settings.json` (or
`settings.local.json`) so the deny rules apply everywhere, not just via the command
instructions:

```json
{
  "permissions": {
    "deny": [
      "Bash(git reset --hard:*)",
      "Bash(git push --force:*)",
      "Bash(git push -f:*)",
      "Bash(git rebase:*)",
      "Write(.env*)"
    ]
  }
}
```
