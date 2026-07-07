# Plan: ship skill and worktree-default implementers (v0.6.0)

**Spec:** `docs/specs/2026-07-06-ship-skill.md`

**Goal:** Add `/dapperpowers:ship`, the terminal gate that takes a verified feature branch through checks, fresh-context review, and triage before anything reaches origin, then opens the PR and watches CI with bounded auto-fix rounds, from either Claude Code or Codex - and make disposable worktrees the default working surface for every dapperpowers implementer, cleaned up after their commits merge.

**Architecture:** Pure-markdown skill following the implement skill's construction: a shared `skills/ship/SKILL.md` carrying the whole pipeline as exact command recipes with a host-compatibility table, a `review-brief.md` template rendered per run, and thin host reviewer agents (Claude `agents/ship-reviewer.md`, Codex `.codex/agents/dapperpowers-ship-reviewer.toml`).
State is recovery-first: re-derived from git and `gh` on every start, with only in-flight triage decisions in a scratchpad run file.

**Tech Stack:** Markdown skill and agent definitions, git worktrees, GitHub CLI (`gh`), `codex exec` / `claude -p` headless reviewer invocations, Python packaging validator (`scripts/validate_dual_plugin.py`).

**Global Constraints** (verbatim from the spec):

- Reviewer default, exact: `codex`, model `gpt-5.5`, reasoning effort `xhigh`, sandbox `read-only`.
- Codex reviewer command from Claude Code, exact: `codex exec -m gpt-5.5 -c model_reasoning_effort="xhigh" --sandbox read-only -C <worktree> "<prompt>"`.
- Round bounds, exact: 2 check-fix waves, 2 re-review rounds, 3 CI fix rounds.
- CI fix-round commit trailer, exact: `Ship-Ci-Round: <N>`.
- "A PR exists" everywhere means an open PR: `gh pr list --state open --head <branch>`.
- Review verdicts, exact strings: `Ship`, `Needs work`; finding classes, exact strings: `auto-fix`, `ask-user`.
- Review worktree creation, exact: `git worktree add --detach <scratchpad>/ship-<branch> <branch>`.
- Ship fix-wave worktree, exact: `git worktree add -b ship/fix-<N> <scratchpad>/ship-fix-<N> <branch>`; merge back, exact: `git merge --ff-only ship/fix-<N>`; cleanup after merging, exact: `git worktree remove <scratchpad>/ship-fix-<N>` then `git branch -d ship/fix-<N>`.
- Implement task worktree, exact: `git worktree add -b dapper/task-<N> <scratchpad>/dapper-task-<N> <feature-branch>`; merged only after both review verdicts are clean with `git merge --ff-only dapper/task-<N>`; worktree and temp branch removed after merging.
- No dispatched agent ever writes to the user's main working tree; every worktree is cleaned up after its commits merge.
- Never force-push; never rebase after a PR exists; never commit the user's uncommitted work.
- The skill, brief, and agent files follow existing repo conventions: sentence-per-line markdown, plain dash `-` (never an em dash), host-compatibility table in the skill header area.

---

### Task 1: ship skill and review brief

**Agent:** implementer
**Files:** create `skills/ship/SKILL.md`; create `skills/ship/review-brief.md`; read (style exemplars, do not modify) `skills/implement/SKILL.md`, `skills/implement/branch-review-brief.md`, `skills/verify/SKILL.md`, `docs/specs/2026-07-06-ship-skill.md`
**Interfaces:** Consumes: spec requirements 1-11 verbatim from `docs/specs/2026-07-06-ship-skill.md`. Produces: skill name `ship` (frontmatter `name: ship`); brief template `skills/ship/review-brief.md` with render slots `{{INTENT}}` (one-line statement of what the branch set out to do), `{{SPEC_FILE}}`, `{{PLAN_FILE}}`, `{{DIFF_FILE}}`, `{{CHECKS_OUTPUT_FILE}}`, `{{WORKTREE_PATH}}` (naming matches the existing `branch-review-brief.md` slot convention); brief output contract: first line verdict exactly `Ship` or `Needs work`, then findings each labeled exactly `auto-fix` or `ask-user` with file:line evidence; the reviewer-dispatch one-line prompt, exact: "Read this brief first - it is your review contract: `<brief-path>`. Review only from it."; absent-value convention: when no spec or plan exists, the corresponding slot renders the literal `(none)` and the brief tells the reviewer to weigh intent from `{{INTENT}}` alone.
**Acceptance criteria:**
1. `skills/ship/SKILL.md` has YAML frontmatter with `name: ship` and a `description:` that names the trigger conditions (after verify, before pushing or opening a PR) and states the terminal-gate role.
2. The skill opens with a host-compatibility section containing a reviewer matrix table with exactly the four cells from spec req. 7, including both exact invocation recipes and the cost rationale line (codex default rides the Codex subscription; `claude -p` from a Codex session is metered).
3. The skill states its defaults inline - reviewer `codex`, model `gpt-5.5`, effort `xhigh`, 2 check-fix waves, 2 re-review rounds, 3 CI fix rounds - and states that exactly one conversational override is recognized in this version: "use a claude reviewer" (switching the reviewer row of the matrix); any other requested override is declined with a pointer to the stated defaults.
4. The pipeline appears as ordered numbered steps exactly matching spec req. 1: preflight -> sync -> disposable worktree -> deterministic checks -> fresh-context review -> triage and fix -> push -> PR -> CI watch -> terminal report, each step green before the next.
5. Preflight encodes spec req. 2 exactly: refuse on default branch, stop on dirty tree with commit/stash instructions (never committing user work), `gh auth status` gate, `DEFAULT_BRANCH` from `origin/HEAD` with ask-the-user fallback, `BRANCH_BASE = git merge-base origin/<DEFAULT_BRANCH> HEAD`.
6. Sync encodes spec req. 3 exactly: fetch first; rebase only when behind AND no upstream on origin AND no open PR; conflict -> `git rebase --abort` and stop; recompute `BRANCH_BASE` after any rebase; never force-push; "PR exists" defined as `gh pr list --state open --head <branch>`.
7. Worktree step encodes spec req. 4 exactly: the exact creation command, dependency install in the worktree before checks with install/environment failures stopping for the user (not entering triage), and `git worktree remove` in the terminal step including failure paths.
8. Checks step encodes spec req. 5: project-own commands discovered from package scripts/Makefile/CI workflows, failures become findings, bound of 2 check-fix waves then stop and report.
9. Review step encodes spec req. 6: dossier contents (spec if present, plan if present, `BRANCH_BASE..HEAD` diff file built from `git log --oneline` + `git diff --stat` + `git diff`, checks output), ~50k token cap, render `review-brief.md`, dossier discipline sentence (confirm cited file:line only, no speculative exploration), and the exact dispatch prompt from Interfaces: "Read this brief first - it is your review contract: `<brief-path>`. Review only from it."
10. Triage step encodes spec req. 8: the four adjudication rules by name; one fresh implementer fix wave per round resolved through the host table; each wave in its own worktree per the Global Constraints recipe (`ship/fix-<N>` branch, single counter across all phases, brief names the worktree as working directory, `--ff-only` merge back after the fix re-check, worktree and temp branch removed after merging, failed merge stops); no dispatched agent writes to the main working tree; the implement skill's micro-fix exception mirrored verbatim (orchestrator-direct on the branch, recorded in the run file, `Ship-Ci-Round: <N>` trailer during CI rounds); review worktree removed and re-created at new HEAD; every fix wave re-runs deterministic checks first then the step that produced the findings; ask-user findings presented with evidence and recorded in the run file; bound of 2 re-review rounds then stop and report.
11. Push/PR step encodes spec req. 9: `git push -u origin <branch>`, PR body generated into a file (what/why, risk notes, verification evidence summary), `gh pr create --title "<title>" --body-file <file>`, title matching observed repo convention, skip creation when an open PR exists.
12. CI step encodes spec req. 10: `gh pr checks --watch`, no-checks-configured treated as green, failing run id resolved from `gh pr checks` output then `gh run view <run-id> --log-failed`, non-Actions check failures become ask-user findings, `Ship-Ci-Round: <N>` trailer on each CI fix wave's final commit, bound of 3 CI rounds, terminal report contents (PR URL, rounds used per phase, accepted-with-note findings).
13. A recovery section encodes spec req. 11: no persistent ledger; open PR with head equal to local tip -> skip to CI watch; any other pushed state re-runs the full pre-push pipeline; stale review worktrees removed and recreated; stale `ship/fix-*` worktrees or unmerged `ship/fix-*` branches surfaced to the user before removal, never silently deleted; CI round recovery by counting `Ship-Ci-Round:` trailers; scratchpad run file holds only in-flight triage decisions, re-asked if lost.
14. `skills/ship/review-brief.md` opens with an HTML comment marked as authoring guidance (matching `branch-review-brief.md`'s pattern), carries all six render slots from Interfaces including the `(none)` absent-value convention for `{{SPEC_FILE}}`/`{{PLAN_FILE}}`, instructs the reviewer it is read-only, and states the output contract: first line exactly `Ship` or `Needs work`, findings labeled exactly `auto-fix` or `ask-user`, each with file:line evidence.
15. If the chosen reviewer's CLI or agent is unavailable, the skill stops and asks; it never silently substitutes the other reviewer.
16. Both files use sentence-per-line markdown and contain no em dash characters.
**Tests to cover:** structural grep checks standing in for tests in this markdown-only repo - `grep -c "Ship-Ci-Round" skills/ship/SKILL.md` proves the trailer convention is stated; `grep -n "codex exec -m gpt-5.5" skills/ship/SKILL.md` proves the exact reviewer recipe is present; `grep -n "force-push\|force push" skills/ship/SKILL.md` proves the prohibition is stated; `grep -n "{{" skills/ship/review-brief.md` proves all six slots exist.
**Verify with:** `grep -n "name: ship" skills/ship/SKILL.md` prints the frontmatter line; `grep -c "gh pr list --state open --head" skills/ship/SKILL.md` prints >= 1; `grep -n "worktree add --detach" skills/ship/SKILL.md` prints the exact creation command; `grep -o "{{[A-Z_]*}}" skills/ship/review-brief.md | sort -u` prints exactly the six slot names; `grep -n "$(printf '\xe2\x80\x94')" skills/ship/SKILL.md skills/ship/review-brief.md` prints nothing (no em dashes; `grep -P` is unavailable in Git for Windows).
- [ ] implemented, reviewed, complete

### Task 2: ship reviewer agent definitions

**Agent:** implementer-lite
**Files:** create `agents/ship-reviewer.md`; create `.codex/agents/dapperpowers-ship-reviewer.toml`; read (style exemplars, do not modify) `agents/branch-reviewer.md`, `.codex/agents/dapperpowers-branch-reviewer.toml`, `skills/ship/review-brief.md`
**Interfaces:** Consumes: brief output contract from Task 1 (first line verdict exactly `Ship` or `Needs work`; findings labeled exactly `auto-fix` or `ask-user` with file:line evidence; brief file named in the dispatch prompt). Produces: Claude agent `dapperpowers:ship-reviewer` (file `agents/ship-reviewer.md`, frontmatter `name: ship-reviewer`); Codex agent `dapperpowers-ship-reviewer` (TOML `name = "dapperpowers-ship-reviewer"`).
**Acceptance criteria:**
1. `agents/ship-reviewer.md` frontmatter is exactly: `name: ship-reviewer`, `description:` (one sentence: reviews a verified branch's committed history against its spec as ship's gate reviewer, classifying findings auto-fix or ask-user; read-only), `model: inherit`, `effort: xhigh`, `tools: Read, Grep, Glob, Bash`.
2. The Claude agent body states the read-only contract (never mutate working tree, index, or HEAD; tools only to confirm cited file:line evidence, no speculative exploration), that the rendered brief file named in its dispatch is its entire input surface, and the output contract identical to the brief's: first line exactly `Ship` or `Needs work`, then findings labeled exactly `auto-fix` or `ask-user` with file:line evidence.
3. `.codex/agents/dapperpowers-ship-reviewer.toml` contains exactly: `name = "dapperpowers-ship-reviewer"`, a non-empty `description`, `model_reasoning_effort = "xhigh"`, `sandbox_mode = "read-only"`, and `developer_instructions` carrying the same read-only and output contract as the Claude agent (adapted prose, same exact contract strings).
4. Neither file pins a model name; both defer per-run specifics to the rendered brief file, matching the existing reviewer agents.
5. Both files use sentence-per-line prose and contain no em dash characters.
**Tests to cover:** structural checks - TOML parse proves the adapter is loadable; frontmatter greps prove the exact model/effort/tools values; contract-string greps in both files prove verdict and class strings match Task 1's brief exactly.
**Verify with:** `python -c "import tomllib,pathlib;d=tomllib.loads(pathlib.Path('.codex/agents/dapperpowers-ship-reviewer.toml').read_text(encoding='utf-8'));assert d['name']=='dapperpowers-ship-reviewer' and d['model_reasoning_effort']=='xhigh' and d['sandbox_mode']=='read-only' and d['developer_instructions'];print('toml ok')"` prints `toml ok`; `grep -n "model: inherit" agents/ship-reviewer.md` and `grep -n "effort: xhigh" agents/ship-reviewer.md` each print one line; `grep -c "Needs work" agents/ship-reviewer.md .codex/agents/dapperpowers-ship-reviewer.toml` prints >= 1 for each file.
- [ ] implemented, reviewed, complete

### Task 3: flow integration and packaging

**Agent:** implementer-lite
**Files:** modify `skills/verify/SKILL.md`, `README.md`, `scripts/validate_dual_plugin.py`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.codex-plugin/plugin.json`
**Interfaces:** Consumes: skill directory `skills/ship/` with `SKILL.md` (Task 1); agent files `agents/ship-reviewer.md` and `.codex/agents/dapperpowers-ship-reviewer.toml` (Task 2). Produces: plugin version `0.5.0` across packaging files; validator that enforces the ship skill and ship-reviewer adapter.
**Acceptance criteria:**
1. `skills/verify/SKILL.md`'s closing paragraph - the one ending with the exact sentence "Until then, it is not done." - gains this exact sentence appended after that ending: "Verified work that should reach origin has one more gate: run the dapperpowers ship skill, which validates the committed branch, pushes, opens the PR, and watches CI - do not push or open a PR by hand." (Note: the existing paragraph contains em dash characters; leave them untouched, they are pre-existing text.)
2. `README.md`'s flow table gains a ship row with this exact description cell: "The terminal gate: rebase, deterministic checks, a fresh-context review of committed history (codex reviewer by default, claude on request), and finding triage - then push, PR with a generated summary, and CI watch with bounded auto-fix rounds. Nothing reaches origin until every pre-push step is green." (first column `/dapperpowers:ship`, matching the existing rows' column shape).
3. `README.md`'s Compatibility section gains a paragraph stating, in sentence-per-line prose: the ship reviewer defaults to codex (`gpt-5.5`, `xhigh`, read-only sandbox); the `dapperpowers-ship-reviewer` TOML adapter is optional and the `codex exec` recipe applies without it; a claude reviewer is available on request, and from a Codex session it runs via `claude -p`, which may incur metered charges.
4. `scripts/validate_dual_plugin.py` adds `"ship"` to the shared-skill existence tuple and adds `"dapperpowers-ship-reviewer": {"model_reasoning_effort": "xhigh", "sandbox_mode": "read-only"}` to `EXPECTED_CODEX_AGENTS`.
5. Version is `0.6.0` in `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` (plugin entry), and `.codex-plugin/plugin.json` (0.5.0 already shipped as the micro-fix/xhigh release).
6. All modified markdown uses sentence-per-line prose and plain dashes; no em dash characters are introduced.
**Tests to cover:** `python scripts/validate_dual_plugin.py` proves packaging parity including the new skill and adapter; a deliberate-failure check (temporarily renaming the ship TOML would make the validator fail) proves the new validator entries are enforced - performed as reasoning over the validator code, not committed.
**Verify with:** `python scripts/validate_dual_plugin.py` prints `dual plugin metadata is consistent` and exits 0; `grep -n "dapperpowers:ship" README.md` prints the flow-table row; `grep -n "dapperpowers-ship-reviewer" README.md` prints the Compatibility paragraph line; `grep -n "0.6.0" .claude-plugin/plugin.json .claude-plugin/marketplace.json .codex-plugin/plugin.json` prints at least one line per file; `grep -n "dapperpowers ship skill" skills/verify/SKILL.md` prints the new terminal handoff sentence.
- [ ] implemented, reviewed, complete

### Task 4: worktree-default implementers in the implement skill

**Agent:** implementer
**Files:** modify `skills/implement/SKILL.md`, `skills/implement/implementer-brief.md`, `README.md` (Design principles list only); read (context, do not modify) `docs/specs/2026-07-06-ship-skill.md` (req. 13), `skills/implement/reviewer-brief.md`
**Interfaces:** Consumes: the implement-task worktree recipe verbatim from Global Constraints (`git worktree add -b dapper/task-<N> <scratchpad>/dapper-task-<N> <feature-branch>`, `git merge --ff-only dapper/task-<N>`, cleanup after merging); README.md as left by Task 3 (ship rows present; this task touches only the Design principles list). Produces: `{{WORKTREE_PATH}}` render slot in `skills/implement/implementer-brief.md`; nothing any later task consumes (final task).
**Acceptance criteria:**
1. The implement skill's Dispatch mechanics section states that every dispatched implementer works in a disposable worktree and never the user's main working tree, with the exact creation command `git worktree add -b dapper/task-<N> <scratchpad>/dapper-task-<N> <feature-branch>` run at dispatch, and that the rendered brief names the worktree path as the implementer's working directory.
2. The micro-fix exception paragraph is explicitly unaffected: micro-fixes stay orchestrator-direct on the branch, outside the worktree rule.
3. The per-task loop keeps BASE = the feature-branch tip at dispatch and builds the task diff file from `BASE..HEAD` of `dapper/task-<N>` instead of the feature branch.
4. Fix continuations (SendMessage to the same implementer) reuse the same worktree and temp branch; this is stated where fixes are routed.
5. The loop's completion step states: after both review verdicts are clean, run `git merge --ff-only dapper/task-<N>` from the main working tree, then `git worktree remove` the task worktree and `git branch -d dapper/task-<N>`, and only then commit the plan checkbox - with the invariant that the feature branch never advances while a task worktree is open except by the merge itself, and that a failed `--ff-only` merge stops and reports.
6. The branch-review fix wave uses the same recipe with branch `dapper/fix-branch`, including cleanup after merging.
7. The Recovery section adds: a stale `dapper/*` worktree or unmerged temp branch found on start is surfaced to the user before removal, never silently deleted.
8. `skills/implement/implementer-brief.md` gains a working-directory line carrying a `{{WORKTREE_PATH}}` slot, placed with the other rendered fields, and the SKILL.md brief-rendering step lists it among the slots to fill.
9. `README.md`'s Design principles list gains this exact bullet: "- **Agents never touch your checkout.** Implementers and fix waves work in disposable worktrees on temporary branches, fast-forward-merged back after review and cleaned up after merging."
10. All modified markdown uses sentence-per-line prose and plain dashes; no em dash characters are introduced; `python scripts/validate_dual_plugin.py` still passes.
**Tests to cover:** structural grep checks - the worktree creation command grep proves the recipe is verbatim; the `{{WORKTREE_PATH}}` grep proves the brief slot exists; the ff-only grep proves the merge-back rule is stated; the validator run proves packaging parity is untouched.
**Verify with:** `grep -n "dapper/task-" skills/implement/SKILL.md` prints the creation and merge lines; `grep -n "{{WORKTREE_PATH}}" skills/implement/implementer-brief.md skills/implement/SKILL.md` prints at least one line per file; `grep -n "ff-only" skills/implement/SKILL.md` prints the merge-back rule; `grep -n "Agents never touch your checkout" README.md` prints the new bullet; `python scripts/validate_dual_plugin.py` prints `dual plugin metadata is consistent` and exits 0.
- [ ] implemented, reviewed, complete
