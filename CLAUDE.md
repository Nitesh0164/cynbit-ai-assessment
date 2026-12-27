# CLAUDE.md

Standing instructions for every phase of this project. Read this before doing any work.

## What this project is

Nitesh Sharma's submission for the **AI/ML Engineer Intern** assessment at **Cynbit Technologies** (Jaipur, India).

**Deadline: 28 December 2026, 08:58 AM IST.** This is fixed. Scope is cut before the deadline is missed.

## Assessment requirements (from the assignment email, as supplied by the candidate)

**Challenge:** Analyze Cynbit's website, services, and publicly available information. Identify opportunities where AI/ML could improve its business, internal processes, customer experience, or future products. Choose one opportunity and demonstrate your approach.

**Required deliverables:**

1. **AI Opportunity Report:** industry analysis detailing high-value AI/ML opportunities for Cynbit.
2. **AI/ML Proof of Concept:** functional demo or code prototype.
3. **Technical Approach Report:** model choices, data pipeline, prompt engineering/architecture, and execution plan.

**Submission requirements:**

- Clean code with Git history.
- Public GitHub repository or live demo.
- Repository URL and technical setup notes.

The email gives no further evaluation criteria and no mandatory report template.

## Candidate context

- Strongest in LLM application engineering, RAG, AI agents, NLP and full-stack development.
- Experience: Python, FastAPI, React, PostgreSQL, Redis, Docker, OpenAI APIs, automated testing.
- Prefers OpenAI integration when credentials are available.
- Prefers an original opportunity, but business relevance and execution quality matter more than novelty.

## Phases

| Phase | Scope | Status |
|---|---|---|
| 1 | Company, competitor and opportunity research | Complete |
| 2 | Research verification and opportunity selection | Complete |
| 3 | Build and evaluate the PoC | Not started |
| 4 | Write the two reports | Not started |
| 5 | Final review, publish repository, submit | Not started |

Work on one phase at a time. Do not start a later phase until the candidate asks for it. See `PLAN.md`.

## Selected project

**AI Agent Evaluation and Reliability Harness.** A tool that tests LLM agents for correctness, grounding, prompt-injection resistance, output structure, latency and cost, and compares runs to catch regressions.

- Why it was chosen: `research/OPPORTUNITY_EVALUATION.md`
- Binding scope: `docs/SELECTED_SOLUTION.md`. Follow it. Change it only by editing that document first, with the reason.

Rules specific to this project:

- **Keep deterministic and model-based checks separate** in code, stored results and reports.
- **Never claim that an LLM judge reliably detects all failures.** Every judge score is shown with its measured agreement against human labels.
- **Never claim that prompt injection is solved** or that a passing suite makes an agent safe.
- Do not claim to out-feature promptfoo, Ragas, DeepEval or Giskard. State what is different in method.
- Describe Cynbit's `bitelevate-ai-lab` accurately: a training starter, not a product. No claims about Cynbit's private client work.
- The reference test pack is self-written. Label it. Quantitative claims rest on RAGTruth calibration and seeded-fault results.
- Results always state which model produced them.
- Do not copy Cynbit's lab code into this repository. Do not copy other candidates' code or text.

## Non-negotiable quality standards

### Research integrity

- Never fabricate company information, statistics, quotations or citations.
- Every factual claim cites a source ID from `research/SOURCES.md`, with URL and access date.
- Keep three categories visibly separate: **verified facts**, **hypotheses**, **unknowns**.
- A claim on Cynbit's website is verified as "Cynbit states this", not as true. Say "company-stated".
- If a source could not be opened, record that. Do not present a search-engine summary as a page that was read.
- Never assume access to Cynbit's internal or confidential data. Never imply that the PoC used it.
- No invented impact numbers. State which metric should improve and what baseline is needed.
- Statements marked "unverified" in the research files must not appear in the final reports unless verified first.

### Proof of concept

- It must run from a clean clone using only the steps in `README.md`.
- It must run in mock mode with no API key and no GPU.
- Use real public data where possible. Label synthetic or self-written data everywhere it appears.
- Report an honest evaluation: a baseline, held-out data, the metric, and the failure cases.
- Do not overstate results. A modest result reported accurately beats an impressive one that is not reproducible.
- Keep dependencies minimal and pinned. Add a dependency only when it is needed.

### Secrets and environment

- **Never hardcode, print, log or commit an API key.** Keys live only in `.env`, which is git-ignored. Provide `.env.example` with empty values.
- Check for a key by testing whether the variable is set. Never echo its value.
- Detect hardware and tools; do not assume them. Detected on 27 Dec 2026: GTX 1080 Ti (11 GB), i9-7900X (10 cores), 15.7 GB RAM, Python 3.12 through `uv`, Node 26, Ollama installed, Docker not installed, no `OPENAI_API_KEY`.
- Use Python 3.12 through `uv`. Do not use the system Python 3.15.
- Raw datasets go in `data/raw/` (ignored), fetched by script and verified by checksum.

### Writing

- Reports are written for a technical reviewer at Cynbit who is short on time: conclusion first, evidence after.
- Plain, specific language. No marketing tone. No unexplained jargon.
- Observations about weaknesses in Cynbit's public material are stated neutrally and constructively.
- Independent work: state clearly that this is not an official Cynbit product.

### Git

- Author identity is set locally for this repository only: Nitesh Sharma, GitHub noreply address. Do not change global Git configuration.
- Small, logical commits with clear messages in the imperative mood.
- Before each commit, scan staged changes for credentials and private information.
- Never rewrite published history. Never commit generated artefacts, virtual environments or data dumps.

## Repository layout

```
CLAUDE.md                       This file
README.md                       Project overview and status
PLAN.md                         Phase plan and time budget
docs/
  SELECTED_SOLUTION.md          Binding scope of the proof of concept
research/
  COMPANY_RESEARCH.md           Facts, hypotheses, unknowns about Cynbit
  COMPETITOR_ANALYSIS.md        Competitors and comparable solutions
  AI_OPPORTUNITIES.md           Twelve candidate opportunities
  OPPORTUNITY_EVALUATION.md     Weighted scoring and selection
  RESEARCH_VALIDATION.md        Source verification and corrections
  SOURCES.md                    All sources with access method and limits
```

Planned for later phases: `reports/`, `src/`, `tests/`, `data/`.

## Decisions still open

- Whether an OpenAI API key will be supplied. Without one, results come from a local model.
- Repository name for publishing, and the candidate's go-ahead to push. Nothing is pushed without it.
