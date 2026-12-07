# Taiyi · AI OS Foundation

[中文](README.md) | English

> **Taiyi · AI OS Foundation** — an AI operating-system base built on a 12-capability-domain × 5-level autonomy rating framework. Capabilities define permissions; hash-chained rating ledgers keep every claim verifiable. Pure Python.

When agent systems grow up, the landscape often looks like this: gateways, memory, ledgers, tools, and individual project repos each take shape on their own, stitched together by bridges and conventions — every module runs fine in isolation, yet together they lack a unified foundation to hold them. The rooms keep multiplying, but the beams and the foundation have always been borrowed.

Taiyi is that foundation. It is not one more module; it is the integration surface that turns "grafting" into "fusion":

- **12 capability domains are the unified slots** — every capability lands in its domain and stops talking past the others;
- **Five gates and four permission tiers are the unified behavioral language** — every action passes the same gates, and the capability tier defines the permission boundary;
- **The hash-chained rating ledger is the unified bookkeeping** — tiers and evidence are append-only with SHA-256 chained hashing; tampering breaks the chain, and every external claim comes from the ledger.

Fusion into one does not mean mashing all modules into a lump — it means that, for the first time, they have the possibility of growing into a single body.

The skeleton is the "12 capability domains × 5 autonomy tiers" rating framework: capability domains define coverage, autonomy level defines the grade, and permissions are linked to capabilities.

## What it looks like running

Actual output of the four-step self-assessment flow (cell-by-cell rating of all 12 domains, weakest-link grading, ledger chain verification):

<p align="center">
  <img src="docs/demo-self-assess.svg" alt="Taiyi AI OS foundation self-assessment demo: all 12 capability domains rated cell by cell, graded A1 by the weakest-link rule, hash-chained ledger verification passed" width="560">
</p>

## Architecture overview

Full system view (five layers + two bridging channels):

<p align="center">
  <img src="docs/architecture-overview.svg" alt="Taiyi AI OS full-system architecture: external interface layer (ATH/A2A) → tool layer (MCP/skill packages) → Taiyi AI OS foundation → cloud dual kernel → central governance hub, with seed feeding and audit interconnect attached on the side" width="480">
</p>

Foundation runtime main path:

```
Task → ① Task intake (rate limiting) → ② Five gates (validation / sanitization / authorization / rate limiting / audit)
     → ③ Permission gate (read / write / execute / approval × capability tier linkage)
     → ④ Execution control (retry / timeout) → ⑤ Output delivery + audit trail
                      ↘ Rating ledger (append-only hash chain)
```

## Rating framework

- **Rating axis**: A1 fully human-driven → A2 human-supervised → A3 intervention on anomaly → A4 conditional autonomy → A5 autonomous closed loop. The grade measures not how capable the system is, but how far the human has stepped back.
- **12 capability domains**: task intake, task planning, agent orchestration, resource scheduling, execution control, contextual memory, model inference, tools & skills, multi-agent communication, output & delivery, trust & governance, permission tiers.
- **Aggregation rule**: weakest link — the system-wide grade takes the lowest tier across all domains; weak domains are reported honestly, with no weighted inflation.
- **Capabilities define permissions**: read operations need only the base tier; writes require A2, execution A3, and sensitive operations such as approvals A4 with mandatory audit. If the tier is insufficient, the permission stays closed.
- **Rating ledger**: append-only + SHA-256 chained hashing; tampering breaks the chain. Every external claim comes from the ledger.
- **Symbol disambiguation**: A1–A5 in this repo describe **degree of autonomy** (who is driving), which is a different axis from the L1–L5 **capability levels** in the "Agent Operating System Capability Rating Standard"; the two are not equivalent and not interchangeable.
- **CAICT alignment note** (confirmed 2026-12-07): the first 10 of the 12 domains (task intake, task planning, agent orchestration, resource scheduling, execution control, contextual memory, model inference, tools & skills, multi-agent communication, output & delivery) share the same names and axes as the ten dimensions of CAICT's "Agent Operating System Capability Evaluation Method", so alignment is natural. Trust & governance and permission tiers are self-added domains corresponding to the standard's trustworthiness requirements ("functional trustworthiness, permission reliability") and are kept rather than removed; the standard's "intervenable behavior" has no standalone domain for now and is recorded as an observation point. A1–A5 serve only as a loose reference to the five AICloudMSP levels — no application, no formal mapping.

See [docs/RATING-SPEC.md](docs/RATING-SPEC.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for details.

## Quick start

```bash
# Self-assess: print the 12-domain grid and the overall grade
python3 self_assess.py

# Record into the rating ledger (snapshot; appended to the runtime
# snapshot ledger/ratings.jsonl, gitignored)
python3 self_assess.py --record
# Note: the single source of truth for external claims is the archived
# ledger/rating_ledger.json (checked in) — a different file from the
# runtime snapshot ratings.jsonl written by --record. Do not mix them.

# Run tests (pytest; 47 passing is the baseline)
python3 -m pytest tests/ -q

# Or use the standard library
python3 -m unittest discover -s tests -v
```

```python
from core.kernel import TaiyiKernel
from governance import permissions as perm

kernel = TaiyiKernel()
# At tier A1: read operations are allowed
kernel.submit({"id": "t1", "action": "echo", "domain": "execution_control"}, op=perm.READ)
# At tier A1 (task_ingest domain): execution is not granted; overreach is intercepted automatically
kernel.submit({"id": "t2", "action": "run", "domain": "task_ingest"}, op=perm.EXECUTE)  # PermissionDenied
```

## Current status

v0.3: the execution-control domain moved up to A3 (batch execution + intervention-on-anomaly path: failure-rate circuit breaker, manual reset), multi-agent communication moved up to A2 (message envelope integrity hash + handshake protocol), and output & delivery moved up to A2 (content safety checks: prohibited patterns / sensitive numbers / length). The overall grade remains A1 (weakest-link rule, reported honestly). 9 of 12 domains implemented: task intake rate limiting, task planning DAG, agent orchestration routing, execution control (retry/timeout/batch/circuit breaker), multi-agent communication (envelope/handshake), output delivery (content safety), and contextual memory (file persistence) are functionally implemented; the five gates and the four-tier permission gate are skeleton-level (the path is wired end to end, with rules at demo-grade blacklists and fixed tier mapping — automation depth to be raised in later versions); the rating ledger and the self-assessment CLI are usable. The remaining domains are interface placeholders, to be upgraded domain by domain through the rating process.

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md): advance on a quarterly rating cadence, weakest domains first; major changes trigger re-rating.

## Documentation

- [Changelog](CHANGELOG.md): notable changes per version.
- [Glossary](docs/GLOSSARY.md): project metaphors vs. common terms — recommended first read for new contributors.
- [Rating spec](docs/RATING-SPEC.md): the rating criteria for 12 capability domains × 5 autonomy tiers.
- [Architecture notes](docs/ARCHITECTURE.md): kernel closed loop and component design.
- [Engineering-stage classification & autonomy-tier criteria spec (draft)](docs/specs/工程化阶段分级与自治档判据规范-v0.1-draft.md): the E0–E4 engineering-stage axis with objective autonomy-tier criteria, v0.1 draft under review.
- [Review-gate alignment & evidence backlog (draft)](docs/specs/评审门对齐与证据补强清单-v0.1-draft.md): per-domain gaps, cross-cutting basics, and priorities, v0.1 draft under review.

## License

Apache License 2.0
