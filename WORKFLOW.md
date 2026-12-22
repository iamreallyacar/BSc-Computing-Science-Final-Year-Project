# Workflow (Walking Skeleton + Vertical Slices)

Run Stages 1–3 for v1. For v2+, start back at Stage 1 (skipping the v1-only setup).

```mermaid
flowchart TD
    subgraph S1["1. Start"]
        REQ["Grill & write/update REQUIREMENTS.md"]
        ARCH["v2+ only: Run xray + review DIAGRAMS/architecture.md"]
        DOC["Approve & commit docs -> open fresh session"]
        SKEL["v1 only: README, AGENTS.md, skills + Walking Skeleton"]
        REQ -->|"v2+"| ARCH --> DOC
        REQ -->|"v1"| DOC
        DOC -->|"v1"| SKEL
    end

    subgraph S2["2. Vertical Slice Loop (Fresh Session per Slice)"]
        PICK["Pick 1 small slice from REQUIREMENTS.md"]
        SCOPE["Scope check: needed now? smallest version?"]
        BUILD["Black-box tests -> implement -> mark items done -> verify green"]
        PLAY["Playtest -> approve -> regenerate diagrams & commit"]
        MORE{"More unchecked items?"}
        PICK --> SCOPE --> BUILD --> PLAY --> MORE
        MORE -->|"Yes (fresh session)"| PICK
    end

    subgraph S3["3. Finish Version (Fresh Session)"]
        WVV["Phase 1: neon-low runs whole-version-verify (parallel: DeepSeek webapp-adversarial-audit)"]
        FIX["Phase 2: Feed DeepSeek report to neon-low -> verify, merge, auto-fix Medium+ -> verify green"]
        FULL["Full playtest (core flows, bad inputs, reload, errors)"]
        SHIP["Update README if needed -> regenerate diagrams -> commit & tag/push"]
        WVV --> FIX --> FULL --> SHIP
    end

    DOC -->|"v2+"| PICK
    SKEL --> PICK
    MORE -->|"No (fresh session)"| WVV
    SHIP -->|"Next version"| REQ
```

## 1. Start
- Have the agent grill you and challenge the premise -> write/update `REQUIREMENTS.md` (goal, explicit **Non-Goals**, and plain-English user flows and acceptance criteria using `- [ ]` checkboxes; no technical design).
- *(v2+ only)* **Architecture check:** Run the repo's `X-Ray` command (read-only structural report) and review it alongside `DIAGRAMS/architecture.md` against the updated `REQUIREMENTS.md`. Add a dedicated refactor slice (Slice 0) *only* where a hotspot collides with upcoming requirements.
- Review and approve -> agent commits docs and stops. Open a fresh session.
- *(v1 only)* Write `README.md` (human front door: what the project is and how to run/verify it), copy `WORKFLOW/V5/AGENTS.md` and `WORKFLOW/V5/.agents/skills/` into the repo, fill in the `Project` slots (including a brief `Layout` map), and build the **Walking Skeleton**: thinnest end-to-end running app + single `play` command (builds latest code and launches the app locally in one step) + single `verify` command (mechanically banning code comments, inline lint/type suppressions, skipped tests, runtime/engine stderr errors, circular imports, and forbidden cross-package/layer imports—confirm each check fails on a real violation; run independent static/unit checks in parallel from day one, and parallelize/isolate integration and E2E suites once `verify` exceeds ~2m) + code-diagram script + read-only `xray` script (prints coupling, size/complexity, git churn/co-change, non-table clones, and dead files/exports to stdout—not committed).
- **Done when:** Docs are committed (and for v1, app runs end-to-end, `verify` passes, and you understand the generated code diagram).

## 2. Vertical Slice Loop *(repeat in a fresh session per slice until all items are `[x]`)*
- **Pick 1 slice:** Choose one small, user-visible capability from `[ ]` items in `REQUIREMENTS.md`. If it contains *"and"*, split it.
- **Scope check:** Ask the agent if it is needed now; if so, ask what the smallest version is.
- **Build & verify:** Define observable behavior -> agent writes black-box tests (including a deterministic-seed fuzz/chaos test whenever a slice touches timers, state machines, or concurrency/networking), implements, marks delivered items `[x]`, and runs `verify` until green.
- **Playtest & commit:** Run the `Play` command, use the app yourself, and approve -> agent regenerates the code diagram, commits, and stops. Open a fresh session for the next slice.
- **Done when:** Works in your hands, `verify` is green, committed.

## 3. Finish Version
- **Whole-version check (dual-model parallel audit):**
  1. Open a brand-new Antigravity session (`neon-low`) and run `.agents/skills/whole-version-verify/SKILL.md` (Phase 1 independent read-only audit; stops before fixing).
  2. In parallel, open OpenCode with DeepSeek and run `.agents/skills/webapp-adversarial-audit/SKILL.md` for web apps (or `whole-version-verify` Phase 1 read-only for non-web repos) to write `/tmp/audit-<repo-name>/FINAL_REPORT.md`.
  3. Hand DeepSeek's report back to the `neon-low` session for Phase 2: Neon verifies DeepSeek's findings against the code and `REQUIREMENTS.md`, merges them with its own findings, **auto-fixes all confirmed in-scope `Medium+` findings** (`Critical`, `High`, `Medium`) with permanent black-box regression tests until `verify` is green, and reports `Low` / deferred / dropped items without fixing them.
- **Full playtest:** Walk through every core flow in `REQUIREMENTS.md` (including bad inputs, reload, error states).
- **Ship:** Confirm `verify` is green, update `README.md` if usage changed, regenerate diagrams, commit, tag/push the version.
