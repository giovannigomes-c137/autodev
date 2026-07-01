<#
.SYNOPSIS
  AutoDev Overnight - runs the AutoDev orchestrator unattended in an ISOLATED git
  worktree, re-invoking headless Claude Code until the task is done or a budget /
  stop condition is hit. Commits + pushes the feature branch each round.

.DESCRIPTION
  Defence is ISOLATION + BUDGET (permissions are bypassed so it never blocks):
    - works in a separate worktree on branch  autodev/night-<slug>  (your main
      working tree and main branch are never touched)
    - hard caps: -MaxHours, -MaxIterations, -MaxConsecutiveFailures
    - a STOP file (.agents/STOP in the worktree) halts it immediately
    - everything is logged to the worktree's .agents/night.log

.EXAMPLE
  powershell -File $HOME\.claude\autodev\autodev-night.ps1 -Task "add a /health endpoint + tests" -RepoPath "C:\Users\Giovanni\my-project"

.NOTES
  Stop it any time:   New-Item <worktree>\.agents\STOP -ItemType File
  Review next day:    git -C <worktree> log --oneline   (branch autodev/night-<slug>)
#>

[CmdletBinding()]
param(
  [string]$Task,
  [string]$RepoPath = (Get-Location).Path,
  [int]$MaxHours = 8,
  [int]$MaxIterations = 30,
  [int]$MaxConsecutiveFailures = 3,
  [int]$MaxTurns = 60,
  [int]$SleepSeconds = 20,
  [string]$Model = ""
)

$ErrorActionPreference = "Stop"

function Say($msg) { Write-Host ("[autodev-night] " + $msg) }

# --- Resolve repo + verify it is a git repo ---
$RepoPath = (Resolve-Path $RepoPath).Path
& git -C $RepoPath rev-parse --is-inside-work-tree | Out-Null
if ($LASTEXITCODE -ne 0) { Say "Not a git repo: $RepoPath"; exit 1 }

# --- Slug + branch + worktree path ---
if (-not $Task) {
  Say "No -Task given; will resume an existing worktree NIGHT-TASK.md if found."
}
if ($Task) { $slugSource = $Task } else { $slugSource = "resume" }
$slug = ($slugSource.ToLower() -replace '[^a-z0-9]+','-').Trim('-')
if ($slug.Length -gt 32) { $slug = $slug.Substring(0,32).Trim('-') }
if (-not $slug) { $slug = "task" }

$branch = "autodev/night-$slug"
$parent = Split-Path $RepoPath -Parent
$repoName = Split-Path $RepoPath -Leaf
$worktreePath = Join-Path $parent ("{0}.night-{1}" -f $repoName, $slug)

# --- Create / reuse the isolated worktree ---
$baseSha = (& git -C $RepoPath rev-parse HEAD)
$created = $false
if (-not (Test-Path $worktreePath)) {
  Say "Creating isolated worktree: $worktreePath (branch $branch)"
  & git -C $RepoPath worktree add -b $branch $worktreePath
  if ($LASTEXITCODE -ne 0) {
    # branch may already exist - attach a worktree to it
    & git -C $RepoPath worktree add $worktreePath $branch
    if ($LASTEXITCODE -ne 0) { Say "Could not create worktree."; exit 1 }
  }
  $created = $true
} else {
  Say "Reusing existing worktree: $worktreePath"
}

# --- Ensure .agents + task file ---
$agentsDir = Join-Path $worktreePath ".agents"
if (-not (Test-Path $agentsDir)) { New-Item -ItemType Directory -Force -Path $agentsDir | Out-Null }
# Record the base commit so the deck generator can diff base..HEAD.
$basePath = Join-Path $agentsDir "BASE"
if ($created -and $baseSha) { Set-Content -Path $basePath -Value $baseSha -Encoding utf8 }
$taskFile = Join-Path $agentsDir "NIGHT-TASK.md"
if ($Task) {
  Set-Content -Path $taskFile -Value $Task -Encoding utf8
} elseif (-not (Test-Path $taskFile)) {
  Say "No -Task and no existing NIGHT-TASK.md in the worktree. Nothing to do."; exit 1
}

$doneFile = Join-Path $agentsDir "DONE"
$stopFile = Join-Path $agentsDir "STOP"
$logFile  = Join-Path $agentsDir "night.log"
$sysPrompt = Join-Path $HOME ".claude\autodev\night-orchestrator.md"
if (-not (Test-Path $sysPrompt)) { Say "Missing night-orchestrator.md at $sysPrompt"; exit 1 }

if (Test-Path $doneFile) { Say "DONE already present - task looks finished. Delete it to re-run."; exit 0 }
if (Test-Path $stopFile) { Remove-Item $stopFile -Force }  # clean slate on launch

$iterationPrompt = "Continue the overnight task. Read .agents/NIGHT-TASK.md and .agents/PROGRESS.md, then do the NEXT bounded chunk per your appended Night Orchestrator instructions. Commit and push the branch. Update .agents/PROGRESS.md. Write .agents/DONE only when the whole task is complete and the quality gate is green (or BLOCKED)."

Say "Branch: $branch"
Say ("Budget: max {0} h, max {1} iterations, stop after {2} consecutive failures." -f $MaxHours, $MaxIterations, $MaxConsecutiveFailures)
Say "To stop: create  $stopFile"
("`n===== AutoDev Night run started {0} =====" -f (Get-Date -Format "u")) | Out-File -FilePath $logFile -Append -Encoding utf8

$start = Get-Date
$iter = 0
$fails = 0
$reason = "max iterations reached"

while ($true) {
  if (Test-Path $stopFile) { $reason = "STOP file"; break }
  if (Test-Path $doneFile) { $reason = "DONE"; break }
  if ($iter -ge $MaxIterations) { $reason = "max iterations"; break }
  if (((Get-Date) - $start).TotalHours -ge $MaxHours) { $reason = "max hours"; break }
  if ($fails -ge $MaxConsecutiveFailures) { $reason = "too many consecutive failures"; break }

  $iter++
  $stamp = Get-Date -Format "u"
  Say ("--- iteration {0} ({1}) ---" -f $iter, $stamp)
  ("`n----- iteration {0} {1} -----" -f $iter, $stamp) | Out-File -FilePath $logFile -Append -Encoding utf8

  $claudeArgs = @(
    '-p', $iterationPrompt,
    '--permission-mode', 'bypassPermissions',
    '--append-system-prompt-file', $sysPrompt,
    '--max-turns', "$MaxTurns"
  )
  if ($Model -ne "") { $claudeArgs += @('--model', $Model) }

  Push-Location $worktreePath
  try {
    & claude @claudeArgs 2>&1 | Tee-Object -FilePath $logFile -Append
    $code = $LASTEXITCODE
  } catch {
    ("ERROR invoking claude: {0}" -f $_) | Out-File -FilePath $logFile -Append -Encoding utf8
    $code = 1
  } finally {
    Pop-Location
  }

  if ($code -eq 0) {
    $fails = 0
  } else {
    $fails++
    $backoff = [Math]::Min(300, 30 * $fails)
    Say ("iteration exited with code {0} - failure {1}/{2}, backing off {3}s" -f $code, $fails, $MaxConsecutiveFailures, $backoff)
    Start-Sleep -Seconds $backoff
  }

  if (Test-Path $doneFile) { $reason = "DONE"; break }
  Start-Sleep -Seconds $SleepSeconds
}

$summary = ("===== AutoDev Night finished: {0} after {1} iterations, {2:n1}h =====" -f $reason, $iter, ((Get-Date) - $start).TotalHours)
Say $summary
$summary | Out-File -FilePath $logFile -Append -Encoding utf8
Say "Worktree: $worktreePath"
Say ("Review:   git -C `"{0}`" log --oneline   (branch {1})" -f $worktreePath, $branch)

# --- Generate the PowerPoint-style PDF deck on the Desktop ---
try {
  $desktop = [Environment]::GetFolderPath('Desktop')
  $deckOut = Join-Path $desktop ("autodev-" + $slug + "-" + (Get-Date -Format 'yyyyMMdd-HHmm') + ".pdf")
  $deckArgs = @((Join-Path $HOME ".claude\autodev\build-deck.py"), "--repo", $worktreePath, "--title", $repoName, "--out", $deckOut)
  if (Test-Path $basePath) {
    $b = (Get-Content $basePath -Raw).Trim()
    if ($b -ne "") { $deckArgs += @("--base", $b) }
  }
  & python @deckArgs
  if (Test-Path $deckOut) { Say ("Presentation (PDF) saved to Desktop: " + $deckOut) }
  else { Say "Deck generation ran but produced no file (is python + reportlab installed?)." }
} catch {
  Say ("Deck generation failed: " + $_)
}
