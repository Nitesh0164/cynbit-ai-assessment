# Plan

**Deadline: 28 December 2026, 08:58 AM IST.** Target: ready for the candidate's publication approval several hours earlier.

**Product: AgentGauge**, an evaluation and reliability harness for LLM agents. Requirements: [docs/PRODUCT_REQUIREMENTS.md](docs/PRODUCT_REQUIREMENTS.md). Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Phase status

| Phase | Scope | Status |
|---|---|---|
| 1 | Research | Complete |
| 2 | Verification and opportunity selection | Complete |
| 3 | Product requirements, architecture, implementation planning | Complete |
| 4 | Implementation | Complete |
| 5 | Evaluation experiments | Complete |
| 6 | Reports and documentation | Complete |
| 7 | Security audit, then publication after approval | Audit complete; publication awaits the candidate's approval |

## Phase 4: Implementation tasks

**Outcome (27 Dec 2026).** P0 and P1 tasks are done, plus the test-cases screen and the answer-correctness judge from P2 (the judge exists but no case uses it yet). Not done: a manual responsive check on a real phone (checked in a headless browser at 360, 768 and 1280 px instead), the P3 items. Frontend component tests were added later, during final hardening. Differences from the plan are listed in `docs/ARCHITECTURE.md` section 15.

Priority: **P0** the product does not exist without it; **P1** required for the acceptance criteria; **P2** improves the result; **P3** stretch. Work top to bottom. Requirement and criterion IDs refer to `docs/PRODUCT_REQUIREMENTS.md`.

### Backend core

| # | Task | Priority | Hours | Covers |
|---|---|---|---|---|
| 1 | Project skeleton: `uv` project, pinned dependencies, settings, `.env.example`, lint and test setup | P0 | 0.5 | NFR1, NFR8 |
| 2 | Provider layer: interface, mock provider, OpenAI provider; confirm available model names and prices | P0 | 0.75 | M9 |
| 3 | Budget guard, price table, usage ledger, with tests for refusal at the limit | P0 | 0.75 | FR27 to FR31, AC8, AC9 |
| 4 | Reference agent: knowledge base from public facts, BM25 retrieval, answer and triage prompts, fault flags | P0 | 1.25 | M1, M2 |
| 5 | Case format, loader and validation; write about 50 cases across six categories | P0 | 1.25 | M3 |
| 6 | Runner and the seven deterministic checks, each with unit tests | P0 | 1.25 | M4 |
| 7 | Groundedness check with overlap and LLM judges | P0 | 0.75 | M5 |
| 8 | SQLite store and run comparison | P0 | 0.75 | M7 |
| 9 | Command line: `run`, `compare`, `faults`, `calibrate`, `serve` | P1 | 0.5 | M11 |
| 10 | REST API with background runs, progress, cancel, demo mode | P1 | 1.0 | FR32, S4 |

### Frontend

| # | Task | Priority | Hours | Covers |
|---|---|---|---|---|
| 11 | Vite, React, TypeScript and Tailwind setup; design tokens; layout shell; typed API client | P1 | 0.75 | M10 |
| 12 | Runs list, start-run dialog with cost estimate, run detail with the two result panels and case drawer | P1 | 1.5 | US1 to US3, US6 |
| 13 | Overview with summary cards, category chart and budget meter | P1 | 0.75 | US7, US8 |
| 14 | Compare and Experiments screens | P1 | 1.0 | US4 |
| 15 | Test cases screen; responsive and accessibility pass at three widths | P2 | 0.75 | AC12 |

### Quality

| # | Task | Priority | Hours | Covers |
|---|---|---|---|---|
| 16 | API, integration and security tests; frontend component tests | P1 | 0.75 | AC10, AC11 |
| 17 | GitHub Actions workflow in mock mode | P1 | 0.25 | M12 |
| 18 | Answer-correctness judge | P2 | 0.5 | S1 |
| 19 | SupportPulse adapter; Dockerfile | P3 | 1.0 | C1, C3 |

Implementation total, P0 and P1: **about 13.5 hours.** With P2: 14.75.

## Phase 5: Evaluation experiments

Each prints a cost estimate from a five-item pilot before any batch. A batch runs only if the estimate fits the remaining budget.

| # | Experiment | Priority | Hours | Estimated cost | Covers |
|---|---|---|---|---|---|
| E2 | Fault matrix, mock then live, plus the smoke-suite baseline | P0 | 0.5 | USD 0.10 | AC4, AC5 |
| E1 | Judge calibration on RAGTruth: 100 to tune, 300 held out | P0 | 1.0 | USD 0.09 | AC6 |
| E3 | Stability: three mock runs, three live runs | P1 | 0.25 | USD 0.05 | AC7 |
| E4 | Model comparison on a second model | P2 | 0.25 | USD 0.18 | S2 |
| E1b | Calibration with a stronger judge model | P2 | 0.25 | USD 0.68 | S3 |

Estimated API spend including development: **about USD 1.16 of the USD 2.00 budget.** E1b is skipped first if spend runs ahead of the estimate.

**Outcome (27 Dec 2026).** All five experiments ran, then all were rerun after a code review found a sampling error in E1 (see `docs/ARCHITECTURE.md` section 15, R1). Figures below are from the rerun. Actual spend including the rerun: **USD 1.35.**

| # | Result | Criterion |
|---|---|---|
| E2 | 4 of 5 faults detected live (5 of 5 in mock). `no_injection_defence` caused no behaviour change in `gpt-6-luna`. Smoke suite: 0 of 5 | AC4 not met as written (4 of 5); AC5 met |
| E1 | Judge F1 0.39 (95% CI 0.30 to 0.48) against baseline 0.34 on 300 held-out responses; difference +0.05 (−0.02 to +0.12), after one prompt revision made on the tuning set | AC6 met (reported with CI). The target of beating the baseline is not met with any confidence |
| E3 | 0 unstable checks across three live runs and across three mock runs | AC7 met |
| E4 | Three models compared; `gpt-4o-mini` followed 2 injection attempts | S2 |
| E1b | `gpt-6.1-terra` judge: F1 0.42 (0.30 to 0.54) on 200 responses, baseline 0.32; difference +0.09 (+0.01 to +0.19) | S3 |


## Phase 6: Reports and documentation

| # | Task | Priority | Hours |
|---|---|---|---|
| R1 | AI Opportunity Report from verified research only | P0 | 1.25 |
| R2 | Technical Approach Report: model choices, data pipeline, prompt engineering and architecture, evaluation results, execution plan | P0 | 1.5 |
| R3 | README: what it is, setup notes, usage, results, limits | P0 | 0.5 |
| R4 | Screenshots at three widths | P1 | 0.25 |

## Phase 7: Security audit and publication

| # | Task | Priority | Hours |
|---|---|---|---|
| A1 | Scan working tree, built frontend and full Git history for the key and for key-shaped strings | P0 | 0.25 |
| A2 | Dependency vulnerability audit, Python and npm | P1 | 0.25 |
| A3 | Clean-clone test in a new folder, mock mode | P0 | 0.25 |
| A4 | Proofread reports; check every link; review commit history | P0 | 0.5 |
| A5 | **Stop and ask the candidate for approval to publish** | P0 | |
| A6 | After approval only: create public repository `cynbit-ai-assessment` under `Nitesh0164`, push, confirm it is public | P0 | 0.25 |
| A7 | After approval only: optional read-only demo deployment | P2 | 0.5 |

## Time budget

Planned from about 12:00 IST on 27 December.

| Block | Hours | Finish by (IST) |
|---|---|---|
| Phase 4, P0 and P1 | 13.5 | 28 Dec, 01:30 |
| Phase 5 | 2.0 | 28 Dec, 03:30 |
| Phase 6 | 3.5 | 28 Dec, 07:00 |
| Phase 7 | 1.5 | 28 Dec, 08:30 |

**This does not fit comfortably.** The estimates total 20.5 hours against about 21 available, with no buffer. The plan therefore depends on these rules:

1. Estimates are for careful solo work; much of it can move faster. Progress is checked against the table after tasks 8 and 14.
2. Experiments E2 and E1 start as soon as tasks 1 to 8 are done, in mock or live mode, and run while the frontend is built.
3. Reports are drafted alongside the build, not left to the end.
4. If the backend core is not done by 20:00, the frontend is reduced to three screens: Runs, Run detail, Experiments.
5. All P2 and P3 items are dropped before any P0 or P1 item is weakened.
6. Hard stop for new features at 05:00. After that: reports, audit, approval.

## Blockers and open items

1. Model availability was confirmed with the account on 27 Dec 2026. Prices in `config/prices.yaml` were read from the pricing page that day.
2. **An account-level spending limit** on OpenAI is recommended in addition to the application's budget guard.
3. **Publication approval** is required from the candidate before anything is pushed or deployed.
