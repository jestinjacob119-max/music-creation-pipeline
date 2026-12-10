# Findings & Decisions

## Requirements
All nine items in the current todo list correspond to the approved design plus the December 3 audit. Closure requires execution evidence, not merely files or a plan.

## Historical starting-state findings
- Current head is b5728074dd0c1cf33d07c423b2c298ab1de0c05b; only the older regional helper/tests are untracked.
- v3 is staged and previously passed 181 tests, one native-singing skip and 129 subtests; ten actual-model checks passed first try. v2 remains active until verified activation.
- No local model/server is initially running.
- Seven protected historical files and rejected regional audio must remain unchanged.

## Technical Decisions
- Stage recon returned a design artifact only, not integrated code. Its gap numbers do not match the parent nine-item ledger, it points at generic local_llm.py instead of the live engines/local_llm.py adapter, and its catalogue sketch assumes unexpanded tilde paths/configuration keys/program availability. Do not apply its pseudocode directly or count it as closure.
- Recovery and quality workers failed with upstream HTTP 429; parent recovered the originals and reproduced 17 production Ruff F findings. No provider fallback/configuration change was made. Existing tools are mypy 1.20.2 and Ruff 0.15.1. Quality scope expands to all 56 released Python files, where Ruff found 47 findings including tests/scripts. Previously excluded regional experiments remain outside the release scope.
Retain the current Python coordinator, local 9B decision engine, score renderer and safe snapshot/version machinery. Do not introduce a new application framework.

## Additional Source Findings
- cleanup.py validates an explicit inactive delivery-verified manifest and only disposable cache/tmp paths. The coordinator still needs real manifest issuance and a post-delivery dry-run/apply lifecycle; do not weaken the existing safeguards.
- learning.py accepts attributable human/technical/test events, filters tests by default and respects locked preferences, but has no audience provenance ingestion or automatic bounded source-learning integration.
- Item 1 is now verified complete. Do not rerun the one-shot activation script, which uses exclusive output paths.
- Item 8 is now verified complete: both original 18-part orchestra versions recovered outside scratch with all 242 source/render files hash-matched, independent master decodes and exact old durations preserved. Report project_sha256 is the compact sorted JSON identity, distinct from the raw pretty-printed score SHA. Both forms match their respective historical evidence. No found script was executed.
- Current source HEAD e4f77b6 implements a separate bounded PLAN call after motif selection, with actual instruction/example/card consumption and real form/velocity effects. The reusable compiler still has three parts and lacks independent harmony/arrangement/performance/review inference. Preserve its computed clock/tail and require actual downstream effects for each added stage. The active immutable release remains v3, not this checkout.

## Historical recovery discovery, resolved by verified item 8 recovery
Parent verified existing cache/scratch/comet.json (title Voyage of the Comet), comet4.json, original composition scripts, comet_render and comet4_render folders. Earlier reported Others paths are missing, but recovery sources may still be intact. Do not execute the scripts or call recovery complete until exact audio/score linkage and byte-preserving durable copies are verified. Desktop LOM/LMO do not exist at lookup time.

## Issues Encountered
Genuine listening and new controlled-vocal acquisition/budgets require human input; do not block independent software work on these.

## December 3 remaining-work review
Current HEAD e4f77b6 and active v3 pointer were reread. Two of the original nine items are complete; seven remain partly or fully open. Detailed scope, dependencies and pass criteria are in remaining-fixes-review.md. Feedback already affects rhythm/development selection; do not claim that hook is absent. The study directory has one card and the comparison corpus has five items; equal-length transposition/retiming already works, while near-length matching remains unqualified.

New genuine defect reproduced with a loopback HTTP protocol fixture: failed motif generation consumed three attempts, then resume issued three additional requests and created a new failed model job in CANDIDATES. The PLAN job has a persistent guard, but the earlier motif path does not. No real inference or audio render occurred. Evidence: Tests/Nine-Fixes-20261203-668e5ede/motif-resume-budget-audit.json. This is separate from the adjudicated unsupported PLAN review claims. Fix this before adding further inference stages: reserve the motif job before inference, retain failures and interrupted receipts, and verify resume adds zero automatic requests. Current review writes planning/evidence only, not a production patch or new generation authorization.

## Resources
- docs/DESIGN.md
- docs/SESSION-AUDIT.md
- /Users/jestin/Desktop/OutPut/Music-Work/Tests/Nine-Fixes-20261203-668e5ede
