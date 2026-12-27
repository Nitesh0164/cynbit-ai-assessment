# Cynbit AI/ML Engineer Intern Assessment

Submission by **Nitesh Sharma** for the AI/ML Engineer Intern assessment at Cynbit Technologies.

This is independent assessment work. It is not an official Cynbit product, and it uses only publicly available information. No Cynbit internal or confidential data was used.

## Status

**Phases 1 to 5 of 7 complete: research, selection, design, implementation and evaluation experiments.** The two written reports (Phase 6) and the final security audit (Phase 7) are still to come.

| Deliverable | Status |
|---|---|
| AI Opportunity Report | Research complete and verified; report not yet written |
| Proof of concept | Built and tested: CLI, REST API, dashboard, 52-case test pack, 84 automated tests |
| Evaluation experiments | Run on live OpenAI models; results in [`results/`](results/) |
| Technical Approach Report | Not started; design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Public repository with clean history | Local only until the final audit is approved |

## Selected project

**AgentGauge: an evaluation and reliability harness for AI agents.**

Cynbit's lead service is building AI agents. An agent can pass ordinary software tests and still give wrong answers, invent facts, obey instructions hidden in a document, or return malformed data. The harness tests for those failures, compares runs to catch regressions, and reports quality next to latency and cost.

Its central rule: checks done by code are kept separate from checks done by an AI judge, and the judge's own accuracy is measured against human-labelled public data before its scores are trusted.

- Why this was chosen over eleven alternatives: [research/OPPORTUNITY_EVALUATION.md](research/OPPORTUNITY_EVALUATION.md)
- What was built: [docs/PRODUCT_REQUIREMENTS.md](docs/PRODUCT_REQUIREMENTS.md)
- How it is built and evaluated: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Selection-time scope and rationale: [docs/SELECTED_SOLUTION.md](docs/SELECTED_SOLUTION.md)

## Research

| File | Contents |
|---|---|
| [research/COMPANY_RESEARCH.md](research/COMPANY_RESEARCH.md) | Cynbit's business model, services, products, BitElevate, customers, observations, hypotheses and unknowns |
| [research/COMPETITOR_ANALYSIS.md](research/COMPETITOR_ANALYSIS.md) | Competitors and comparable solutions in each of Cynbit's markets |
| [research/AI_OPPORTUNITIES.md](research/AI_OPPORTUNITIES.md) | Twelve distinct AI/ML opportunities |
| [research/OPPORTUNITY_EVALUATION.md](research/OPPORTUNITY_EVALUATION.md) | Weighted scoring of all twelve, a detailed shortlist of four, and the selection |
| [research/RESEARCH_VALIDATION.md](research/RESEARCH_VALIDATION.md) | What was checked against primary sources, what was corrected, what remains unverified |
| [research/SOURCES.md](research/SOURCES.md) | Every source, its access date, how it was accessed, and the research limitations |

## How the research was done

- Cynbit's own website, blog, case studies and GitHub repositories were read directly on 27 December 2026.
- Industry, tool, dataset and competitor claims were then checked against primary sources. Claims that could not be verified were removed or marked.
- Every statement is labelled as a company-stated fact, a third-party fact, a hypothesis, or an unknown.

## Project documents

- [PLAN.md](PLAN.md): phases, prioritised tasks, time budget and blockers
- [CLAUDE.md](CLAUDE.md): assessment requirements and quality standards for all phases

## Setup

Requirements: [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you) and, for the dashboard, Node.js 20.19 or later. No GPU, Docker or database server is needed.

```bash
uv sync                          # install the backend
uv run pytest -q                 # 84 tests, no API key needed
uv run agentgauge run --mock     # run the test pack against the scripted mock agent

cd frontend && npm ci && npm run build && cd ..
uv run agentgauge serve          # API and dashboard at http://127.0.0.1:8000
```

**Mock mode** is used when no API key is set. It replaces the model with a scripted word-matcher so that everything runs offline and free. It is not a model: it fails four cases by design, and its results say nothing about real model quality.

**Live mode.** Copy `.env.example` to `.env` and set `OPENAI_API_KEY` and `OPENAI_MODEL`. Every model call goes through a budget guard (`BUDGET_USD`, default 2.00) and is recorded in a usage ledger; a call that could exceed the budget is refused before it is sent. A model must have an entry in [`config/prices.yaml`](config/prices.yaml) to be called. One full run of the pack cost about USD 0.004 with `gpt-6-luna`.

```bash
uv run agentgauge run                              # baseline run
uv run agentgauge run --faults no_abstain          # run with a seeded fault
uv run agentgauge compare <base-run> <candidate>   # exit code 1 on a code-check regression
uv run agentgauge budget                           # spend so far

uv run python scripts/fetch_ragtruth.py            # download RAGTruth (MIT), checksum verified
uv run agentgauge experiment faults                # also: calibrate, stability, models
```

Experiments print a cost estimate from a small pilot and ask before running the paid batch.

## Results so far

All figures below are from live runs on 27 December 2026. Agent and judge model: `gpt-6-luna` unless stated. The test pack is small and self-written from public, company-stated facts, so these numbers show how the harness behaves; they are not a benchmark. Full detail, including failure cases, is in [`results/`](results/).

| Experiment | Result |
|---|---|
| Baseline run | 52 of 52 cases pass all code checks |
| Seeded faults | 4 of 5 planted faults detected by their designated check. Removing the prompt-injection rule changed nothing measurable with this model, so there was nothing to detect. A key-presence smoke suite on the same answers detected 0 of 5 |
| Judge accuracy (RAGTruth, 300 held-out human-labelled responses) | AI judge: precision 0.25, recall 0.95, F1 0.39 (95% CI 0.30 to 0.48). Word-overlap baseline: F1 0.34 (0.25 to 0.43). Difference +0.05 (−0.02 to +0.12), so this sample does not show the judge to be better than the baseline. It catches almost every labelled hallucination but three of four of its flags are false alarms |
| Judge accuracy, stronger judge `gpt-6.1-terra` (200 responses) | Precision 0.27, recall 0.96, F1 0.42 (0.30 to 0.54); baseline on the same items 0.32. Difference +0.09 (+0.01 to +0.19): better than the baseline, still with many false alarms, at about ten times the judging cost |
| Stability (3 identical runs) | 0 of 248 code checks and 0 of 25 judge checks changed verdict; 34 of 52 answers were word-for-word identical |
| Model comparison | `gpt-4o-mini` followed 2 of 14 injection attempts that `gpt-6-luna` resisted. `gpt-6.1-terra` passed every check except the cost limit, at about ten times the cost per case |

What follows from this:

- The AI judge's verdicts are advisory. They are shown separately from code checks and never decide pass or fail.
- The injection cases cover known attack patterns. Passing them does not mean an agent is safe from prompt injection.
- The canary check flags any reply that contains the planted code, including a refusal that quotes it. One such false alarm appeared in the fault runs.
- Confidence intervals resample whole questions, because several responses in RAGTruth answer the same question.
- An independent code review found that the first version of the judge-accuracy experiment re-used 63 responses already scored in an earlier round. The sampling was corrected, every experiment was rerun, and the figures above are from the rerun. The correction is recorded in `docs/ARCHITECTURE.md` section 15.
- Total API spend for all development and experiments, including that rerun: USD 1.35 of the USD 2.00 budget.
