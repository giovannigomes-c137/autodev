# AutoDev — local multi-agent dev kit for Claude Code

A portable, **local** kit that turns a single Claude Code session into an autonomous
team: describe a task in any project and it **plans → designs (for UI) → builds (in
parallel) → reviews → fixes → ships** by itself. Everything runs on your machine.

## Install

Copy the folders into your Claude Code config dir (`~/.claude`):

```bash
mkdir -p ~/.claude/agents ~/.claude/commands ~/.claude/autodev
cp    agents/*.md   ~/.claude/agents/
cp    commands/*.md ~/.claude/commands/
cp -r autodev/*     ~/.claude/autodev/
```

<details><summary>PowerShell (Windows)</summary>

```powershell
Copy-Item agents\*.md   $HOME\.claude\agents\   -Force
Copy-Item commands\*.md $HOME\.claude\commands\ -Force
Copy-Item autodev\*     $HOME\.claude\autodev\  -Recurse -Force
```
</details>

Then, in **any** project:

```
/autodev <task>              # everyday: plan → build (parallel) → review → ship  (Sonnet 5)
/autodev-ultra <big task>    # heavy/risky: Workflow pipeline, adversarial review  (Opus)
/autodev-designer <ui task>  # design-led UI/landing pipeline, before/after deck   (Sonnet 5)
```

The PDF decks need `pip install reportlab pillow`; UI screenshots need Playwright
(`pip install playwright && python -m playwright install chromium`).

## What's here

| Path | What |
| --- | --- |
| `agents/autodev-*.md` | the 5 subagents — architect, builder, critic, qa, designer |
| `commands/autodev*.md` | the 3 slash commands — `/autodev`, `/autodev-ultra`, `/autodev-designer` |
| `autodev/build-*.py` | PDF decks (text summary + before/after visual) |
| `autodev/autodev-night.ps1` + `night-orchestrator.md` | unattended overnight runner |
| `autodev/github-action/` | optional cloud-run Action **template** (read before using) |

**Full documentation:** [`autodev/README.md`](autodev/README.md).

---

Private tooling — keep it that way. The kit itself never sends anything anywhere; it's
plain config + scripts that run locally.
