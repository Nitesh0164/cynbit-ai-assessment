# CLAUDE.md

Standing instructions for every phase of this project. Read this before doing any work.

## What this project is

Nitesh Sharma's submission for the **AI/ML Engineer Intern** assessment at **Cynbit Technologies** (Jaipur, India).

**Deadline: 28 December 2026, 08:58 AM IST.** This is fixed. Scope is cut before the deadline is missed.

## Required deliverables

1. **AI Opportunity Report**: analysis of Cynbit and where AI/ML can create value.
2. **Functional AI/ML proof of concept**: working code for one chosen opportunity.
3. **Technical Approach Report**: how the PoC works, why, how it was evaluated, and its limits.
4. **Public GitHub repository** with a clean Git history.

The original assignment email has not been added to this repository. These requirements are as described by the candidate. If the email is provided, check it against this list and update this file.

## Phases

| Phase | Scope | Status |
|---|---|---|
| 1 | Company, competitor and opportunity research | Complete |
| 2 | Select one opportunity; design the PoC | Not started |
| 3 | Build and evaluate the PoC | Not started |
| 4 | Write the two reports | Not started |
| 5 | Final review, publish repository, submit | Not started |

Work on one phase at a time. Do not start a later phase until the candidate asks for it. See `PLAN.md`.

## Non-negotiable quality standards

### Research integrity

- Never fabricate company information, statistics, quotations or citations.
- Every factual claim cites a source ID from `research/SOURCES.md`, with URL and access date.
- Keep three categories visibly separate: **verified facts**, **hypotheses**, **unknowns**.
- A claim on Cynbit's website is verified as "Cynbit states this", not as true. Say "company-stated".
- If a source could not be opened, record that. Do not present a search-engine summary as a page that was read.
- Never assume access to Cynbit's internal or confidential data. Never imply that the PoC used it.
- No invented impact numbers. State which metric should improve and what baseline is needed.
- Before any figure from `SOURCES.md` section D goes into a final report, open the source and confirm it.

### Proof of concept

- It must run from a clean clone using only the steps in `README.md`.
- Use real public data where possible. If synthetic data is used, label it clearly everywhere it appears.
- Report an honest evaluation: a baseline, a held-out test set, the metric, and the failure cases.
- Do not overstate results. A modest result reported accurately beats an impressive one that is not reproducible.
- Keep dependencies minimal and pinned. Add a dependency only when it is needed.
- No secrets, API keys or personal data in the repository. Use `.env` (ignored) with a `.env.example`.
- If an LLM API is used, the PoC must still demonstrate something without a paid key, or the limitation must be stated.

### Writing

- Reports are written for a technical reviewer at Cynbit who is short on time: conclusion first, evidence after.
- Plain, specific language. No marketing tone. No unexplained jargon.
- Observations about weaknesses in Cynbit's public material are stated neutrally and constructively.
- Independent work: state clearly that this is not an official Cynbit product.

### Git

- Small, logical commits with clear messages in the imperative mood.
- Never rewrite published history. Never commit generated artefacts, virtual environments or data dumps.
- Other candidates' public repositories may be cited for awareness. Their code and text are never copied.

## Repository layout

```
CLAUDE.md                       This file
README.md                       Project overview and status
PLAN.md                         Phase plan and time budget
research/
  COMPANY_RESEARCH.md           Facts, hypotheses, unknowns about Cynbit
  COMPETITOR_ANALYSIS.md        Competitors and comparable solutions
  AI_OPPORTUNITIES.md           Twelve candidate opportunities
  SOURCES.md                    All sources with access method and limits
```

Planned for later phases: `reports/`, `src/`, `data/`, `tests/`.

## Decisions still open

- Whether an LLM API key is available, and which provider.
- Which opportunity becomes the PoC (Phase 2). Phase 1 deliberately made no selection.
- Report format expected by Cynbit (Markdown in the repository, PDF, or both).
