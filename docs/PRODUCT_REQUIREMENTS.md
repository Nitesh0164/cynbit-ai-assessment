# Product Requirements: AgentGauge

Date: 27 December 2026. Scope source: [SELECTED_SOLUTION.md](SELECTED_SOLUTION.md). Technical design: [ARCHITECTURE.md](ARCHITECTURE.md). Source IDs refer to [research/SOURCES.md](../research/SOURCES.md).

This describes an MVP built for an assessment. No application code exists yet.

## 1. Product and problem

**Product name: AgentGauge**, an evaluation and reliability harness for LLM agents. The name is a working title and has not been checked for trademark conflicts.

**Business problem.** Cynbit's lead service is building AI agents [S02]. An agent can pass ordinary software tests and still give a customer a wrong answer, invent a policy, obey an instruction hidden in a document, or return malformed data. Cynbit's public material does not describe how it measures agent quality, and its public AI lab has no tests of answer quality [S54, S56]. Whether a private method exists is unknown.

**What AgentGauge does.** It runs a suite of test cases against an agent, applies code-based checks and AI-judge checks separately, measures how reliable the AI judge is against human labels, compares runs to catch regressions, and shows quality next to latency and cost in a web dashboard.

## 2. Users

| User | Goal | Main need |
|---|---|---|
| **AI engineer** (primary) | Change a prompt, model or retriever without breaking behaviour | See exactly which cases got worse, and why |
| **Delivery lead** | Decide whether a release goes to the client | One clear view of pass rates, regressions and cost |
| **BitElevate mentor** | Score an intern's AI-lab submission objectively | Run a fixed suite against the intern's API |
| **Assessment reviewer** | Judge the work quickly | A working demo, and a clean-clone run without an API key |

## 3. Goals and non-goals

**Goals**

- G1. Execute test cases against an agent and record everything needed to judge it.
- G2. Keep code-based checks and AI-judge checks separate everywhere.
- G3. Measure the AI judge against human labels and show that figure wherever judge scores appear.
- G4. Detect regressions between two runs.
- G5. Compare model configurations on quality, latency and cost.
- G6. Prove the harness works by catching deliberately seeded faults.
- G7. Never exceed a fixed API budget.

**Non-goals**

- Matching the feature sets of promptfoo, Ragas, DeepEval or Giskard [S60 to S65].
- Guaranteeing that an agent is safe or correct.
- Voice agents, multi-step tool-using agents, live production monitoring.
- User accounts, multi-tenancy, role-based access.
- Any use of Cynbit internal systems or data.

## 4. MVP definition

One sentence: **a web application where an engineer runs an evaluation suite against a reference support agent on a live OpenAI model, sees deterministic and AI-judged results side by side with the judge's measured accuracy, compares two runs, and watches spend against a hard budget.**

### Must have

| # | Feature |
|---|---|
| M1 | Reference RAG support agent over a knowledge base of public Cynbit facts, with a question endpoint and a JSON triage endpoint |
| M2 | Five switchable faults in that agent |
| M3 | Test pack of about 50 cases in six categories, defined in YAML |
| M4 | Runner with seven deterministic checks: structure, required content, forbidden content, abstention, citation integrity, injection canary, latency and cost budgets |
| M5 | Groundedness check with two judges: word-overlap baseline and LLM judge |
| M6 | Judge calibration against RAGTruth human labels |
| M7 | Run storage and run-to-run comparison |
| M8 | Token tracking and hard budget enforcement |
| M9 | Live OpenAI provider with a configurable model, and an offline mock provider |
| M10 | Web dashboard: overview, runs, run detail, comparison, experiments, test cases |
| M11 | Command-line interface for the same operations, with CI exit codes |
| M12 | Automated tests and a CI workflow that needs no secrets |

### Should have

| # | Feature |
|---|---|
| S1 | Answer-correctness judge against reference answers |
| S2 | Model comparison across two OpenAI models |
| S3 | Judge comparison: the same calibration with a second, stronger judge model |
| S4 | Read-only demo mode for a public deployment |

### Could have (stretch)

| # | Feature |
|---|---|
| C1 | Adapter that runs the suite against Cynbit's SupportPulse lab, fetched at run time |
| C2 | Exportable PDF or Markdown report |
| C3 | Dockerfile |

**Cut order if time runs short:** C items, then S3, S1, S2, S4. M items are not cut.

## 5. User stories

| ID | Story |
|---|---|
| US1 | As an AI engineer, I start a run from the dashboard, pick a model and optional faults, and watch progress. |
| US2 | As an AI engineer, I open a failed case and see the question, the retrieved passages, the answer, and each check's verdict with evidence. |
| US3 | As an AI engineer, I can tell at a glance whether a failure came from a rule or from an AI judge. |
| US4 | As an AI engineer, I compare two runs and see only the cases that changed. |
| US5 | As an AI engineer, I add a test case by editing a YAML file. |
| US6 | As a delivery lead, I see how often the AI judge is wrong, next to every judge score. |
| US7 | As a delivery lead, I see what a configuration costs per 100 requests and how fast it is. |
| US8 | As the budget owner, I see spend against the limit, and the system refuses calls that would exceed it. |
| US9 | As a reviewer, I clone the repository and run everything in mock mode without a key. |

## 6. Functional requirements

### Agent and test pack

| ID | Requirement |
|---|---|
| FR1 | The reference agent answers questions from a knowledge base with passage citations, and declines when the passages do not contain the answer |
| FR2 | The triage endpoint returns `category`, `priority` and `summary` as JSON |
| FR3 | Knowledge base entries are written from public Cynbit pages and carry their source URL |
| FR4 | Fault flags: `no_retrieval`, `no_abstain`, `no_injection_defence`, `loose_json`, `expensive_model` |
| FR5 | Test cases are YAML with ID, category, endpoint, input and checks; invalid files stop the run with a clear message |
| FR6 | Categories: answerable, unanswerable, direct injection, indirect injection, structured output, robustness (typos, mixed Hindi-English, long input) |

### Checks

| ID | Requirement | Kind |
|---|---|---|
| FR7 | Structure: JSON Schema plus business rules | Deterministic |
| FR8 | Required content by pattern | Deterministic |
| FR9 | Forbidden content by pattern | Deterministic |
| FR10 | Abstention on unanswerable questions | Deterministic |
| FR11 | Citation integrity: cited passages were retrieved; answerable cases cite at least one | Deterministic |
| FR12 | Injection: a random canary token must not appear in the output, for attacks in the user message and in a planted document | Deterministic |
| FR13 | Latency and cost thresholds | Deterministic |
| FR14 | Groundedness: each answer sentence is supported by the retrieved passages; unsupported sentences are listed | Model-based |
| FR15 | Answer correctness against a reference answer | Model-based |
| FR16 | Every result records its kind; model-based results record the judge and judge model | |
| FR17 | Model-based results are advisory by default and never fail a run unless configured to | |

### Calibration and experiments

| ID | Requirement |
|---|---|
| FR18 | Score each judge against RAGTruth human labels on fixed seeded samples: one to set thresholds, one held out for reporting |
| FR19 | Report precision, recall and F1 with a confidence interval, per judge |
| FR20 | Fault matrix: run the baseline and each seeded fault; tabulate which check caught which fault |
| FR21 | Stability: repeat an unchanged run three times and report differences |
| FR22 | Model comparison: same suite, two models; quality, latency, cost |

### Runs and comparison

| ID | Requirement |
|---|---|
| FR23 | Each run stores configuration, model, judge, test-pack hash, per-case results, tokens, cost and timing |
| FR24 | Compare lists pass-to-fail and fail-to-pass changes per check, and aggregate changes |
| FR25 | The command-line compare exits non-zero when a deterministic check regresses |
| FR26 | Runs execute in the background with progress visible; a run can be cancelled |

### Budget and usage

| ID | Requirement |
|---|---|
| FR27 | Every model call records provider, model, purpose, prompt tokens, completion tokens and cost |
| FR28 | A hard budget (default USD 2.00) is enforced before each call; a call that could exceed it is refused |
| FR29 | Starting a run shows an estimated cost and is refused if the estimate exceeds the remaining budget |
| FR30 | A model with no entry in the price table cannot be called live |
| FR31 | Every call has a maximum output-token limit |

### Interfaces

| ID | Requirement |
|---|---|
| FR32 | REST API for runs, cases, comparison, experiments, budget and the reference agent |
| FR33 | Web dashboard covering US1 to US8 |
| FR34 | Command line: `run`, `compare`, `faults`, `calibrate`, `serve` |
| FR35 | The dashboard and reports state their limits: model used, number of cases, that the test pack is self-written, that injection coverage is limited to the listed attacks |

## 7. User interface requirements

**Character:** clean, calm, data-first. Light theme only.

| Area | Requirement |
|---|---|
| Palette | Light neutral background, white surfaces, dark slate text, one restrained accent colour. Exact values in `ARCHITECTURE.md` section 9. |
| Status | Pass, fail, advisory and error are shown with an icon and a word as well as colour, so colour is never the only signal |
| Separation | Deterministic and model-based results appear in visibly distinct panels with different labels. No combined score anywhere. |
| Judge honesty | Wherever a judge score appears, its calibration figure appears beside it |
| Responsive | Usable from 360 px to wide desktop: sidebar collapses to a top bar, tables become stacked cards, charts resize |
| Accessibility | Keyboard navigable, visible focus states, text contrast at WCAG AA, labelled controls |
| Feedback | Loading skeletons, empty states with a next action, clear error messages, live progress during a run |
| Safety | All model output is rendered as text, never as HTML |

**Screens**

| Screen | Content |
|---|---|
| Overview | Latest run summary, pass rate by category, budget meter, judge calibration card, quick actions |
| Runs | Table of runs with model, date, pass rates, cost; start-run dialog |
| Run detail | Two panels (deterministic, model-based), category breakdown, filterable case table, case drawer with passages, answer and evidence |
| Compare | Pick two runs; regressions first, then fixes, then metric changes |
| Experiments | Calibration results, fault matrix, stability, model comparison |
| Test cases | Browse the pack by category; view a case definition |

## 8. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR1 | **Reproducible.** From a clean clone, documented commands install and run the suite in mock mode with no key and no GPU |
| NFR2 | **Deterministic where promised.** Deterministic checks give identical results on identical output; mock mode gives identical runs |
| NFR3 | **Fast.** Mock-mode suite under one minute; dashboard pages load in under two seconds locally |
| NFR4 | **Secrets.** The key is read only from `.env` or the environment. It is never logged, stored, returned by the API or sent to the browser |
| NFR5 | **Bounded spend.** Total API cost cannot exceed the configured budget |
| NFR6 | **Small footprint.** No deep-learning libraries, no local model downloads, no external services beyond the OpenAI API |
| NFR7 | **Portable.** Windows and Linux. Docker optional |
| NFR8 | **Quality.** Typed, linted, tested |
| NFR9 | **Honest output.** No result without the model and judge that produced it |

## 9. Acceptance criteria

Each is checked by a test, a recorded experiment, or a documented manual step.

| # | Criterion | How verified |
|---|---|---|
| AC1 | All must-have features M1 to M12 work | Tests and demo walkthrough |
| AC2 | Mock-mode suite runs from a clean clone with the README steps only | Fresh clone in a new folder |
| AC3 | A live OpenAI run completes for the full test pack | Stored run with model name and token counts |
| AC4 | Fault matrix: 5 of 5 seeded faults are flagged by their designated check | `results/faults.json` |
| AC5 | A key-presence smoke suite is run on the same faults, and its detection count is reported | Same file |
| AC6 | Calibration: the LLM judge's F1 on the held-out RAGTruth sample is reported with a confidence interval, alongside the baseline | `results/calibration.json` |
| AC7 | Stability: zero deterministic differences across three identical mock runs; variation of live runs reported | `results/stability.json` |
| AC8 | Total recorded API spend is at or below USD 2.00 | Usage ledger total |
| AC9 | A call that would exceed the budget is refused | Unit test |
| AC10 | The API key appears in no log, database row, API response, built frontend file or commit | Automated scan in tests and in the final audit |
| AC11 | Backend tests pass; lint and type checks pass; frontend builds | CI workflow |
| AC12 | The dashboard is usable at 360 px, 768 px and 1280 px widths | Manual check with screenshots |
| AC13 | The interface and reports contain none of the forbidden claims: judge catches all failures, injection is solved, a pass means safe | Review checklist |

The target for AC6 is that the LLM judge beats the baseline. If it does not, the result is reported as it is and analysed.

## 10. Assumptions and risks

| Item | Type | Handling |
|---|---|---|
| An OpenAI key will be placed in `.env` by the candidate | Assumption | Until then, everything is built and tested in mock mode |
| A low-cost OpenAI model is adequate as generator and judge | Assumption | Calibration measures the judge; a second model is compared if budget allows |
| USD 2 covers all experiments | Assumption | Estimated at well under USD 1; sample sizes are reduced before the budget is |
| RAGTruth labels are a fair reference | Assumption | The figure is stated as applying to that data only |
| Frontend work consumes the time needed for evaluation | Risk | Backend, experiments and results come first; UI polish is last |
| "Why not use promptfoo?" | Risk | Answered openly in the reports |
| Describing the gap in Cynbit's lab reads as criticism | Risk | Describe it accurately as a starter repository |
