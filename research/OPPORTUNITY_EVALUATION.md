# Opportunity Evaluation

Evaluation date: 27 December 2026. Opportunity numbers refer to [AI_OPPORTUNITIES.md](AI_OPPORTUNITIES.md). Source IDs refer to [SOURCES.md](SOURCES.md). Verification details are in [RESEARCH_VALIDATION.md](RESEARCH_VALIDATION.md).

## 1. Result

**Selected: opportunity 6, an evaluation and reliability harness for AI agents (score 4.30 out of 5).**

Second: intern disengagement early-warning (3.90). Third, tied: document extraction pipeline and mentor PR review copilot (3.75).

The selected solution is specified in [docs/SELECTED_SOLUTION.md](../docs/SELECTED_SOLUTION.md).

## 2. Rubric

| Criterion | Weight | What a 5 means | What a 1 means |
|---|---|---|---|
| Relevance to Cynbit's verified business | 25% | Addresses something Cynbit demonstrably sells or runs, with direct public evidence of the gap | Speculative link |
| Potential business impact | 20% | Affects revenue, cost or risk in a core line | Marginal convenience |
| Technical feasibility before the deadline | 20% | Buildable and testable in under 10 hours with the detected hardware and no paid API | Needs data, access or compute that is not available |
| AI/ML engineering depth | 15% | Several non-trivial AI components with real design decisions | Rules or a single off-the-shelf call |
| Measurable evaluation and data availability | 10% | Licensed public data with human labels and a clear metric | Only self-written synthetic data |
| Competitive differentiation | 10% | No candidate has built it and existing tools leave a real gap | Built several times already or fully solved by existing tools |

Scores are integers from 1 to 5 and are my judgement. The reasoning for every score on the four shortlisted options is in section 4.

## 3. All twelve opportunities

| # | Opportunity | Relevance 25% | Impact 20% | Feasibility 20% | Depth 15% | Evaluation 10% | Differentiation 10% | **Total** |
|---|---|---|---|---|---|---|---|---|
| **6** | **Agent evaluation and reliability harness** | 5 | 4 | 4 | 5 | 4 | 3 | **4.30** |
| 2 | Intern disengagement early-warning | 3 | 4 | 5 | 3 | 5 | 4 | 3.90 |
| 5 | Document extraction pipeline | 5 | 3 | 3 | 4 | 4 | 3 | 3.75 |
| 1 | Mentor PR review copilot | 5 | 5 | 3 | 4 | 2 | 1 | 3.75 |
| 4 | Skill tracing and adaptive sequencing | 4 | 3 | 3 | 4 | 3 | 3 | 3.40 |
| 7 | Aspect-level review intelligence (Revio) | 4 | 3 | 4 | 3 | 3 | 1 | 3.25 |
| 3 | Submission integrity | 3 | 3 | 4 | 3 | 4 | 2 | 3.20 |
| 12 | Content consistency and site QA agent | 3 | 2 | 4 | 3 | 3 | 4 | 3.10 |
| 9 | Inbound enquiry triage | 4 | 2 | 5 | 2 | 2 | 1 | 3.00 |
| 10 | Project scoping assistant | 4 | 3 | 3 | 3 | 1 | 1 | 2.85 |
| 8 | Late-payment risk (TenantEase) | 3 | 3 | 3 | 2 | 1 | 4 | 2.75 |
| 11 | Hiring first-pass review | 3 | 2 | 3 | 3 | 1 | 4 | 2.70 |

Brief reasons for the eight not shortlisted:

- **4 Skill tracing:** the product claim exists [S10] but public datasets are school mathematics, and no skill-tagged task bank is available.
- **7 Revio:** three candidates have built review analysis, one with LLM aspect classification [S29, S31, S34]. Revio's status is unknown.
- **3 Integrity:** copy detection is already inside two candidate submissions [S25, S26], and detecting AI-written code is unreliable.
- **12 Site QA:** real and observable, but low business impact and awkward to present.
- **9 Enquiry triage:** the most common candidate idea (six repositories) and close to a generic chatbot.
- **10 Scoping:** two candidates built it [S59]; no data exists to evaluate estimates.
- **8 Late payment:** no public rent-payment data; scoring tenants raises fairness problems.
- **11 Hiring review:** fairness risk, and no ethical test data.

## 4. Shortlist

### A. AI agent evaluation and reliability harness (opportunity 6)

**Business problem and evidence.** Cynbit's core service is building autonomous agents, LLM automation and voice agents [S02]. Such systems fail in ways ordinary tests miss. Public evidence of a gap:

- The services page says nothing about how AI agents are tested or monitored [S02].
- Three blog posts describe agents, RAG and invoice extraction without mentioning accuracy, hallucination or testing [S56].
- Cynbit's public AI lab, SupportPulse AI, has four tests, none of which checks answer quality, grounding, injection or structure [S54].

Limit of the evidence: the lab is a training starter, and Cynbit's internal practice for client work is unknown.

**Users and workflow.** A Cynbit AI engineer writes test cases for a client agent, runs the harness on every prompt or model change, and reads which cases regressed. A delivery lead attaches the report to a release. A BitElevate mentor runs the same harness to score intern work in the AI lab objectively.

**Architecture.** Test cases in files; a runner that calls any agent over HTTP; a layer of deterministic checks; a separate layer of model-based checks; a calibration step that measures the model-based checks against human labels; a comparison step between runs; a report. Detail in `docs/SELECTED_SOLUTION.md`.

**Data and evaluation.** RAGTruth (MIT, human word-level hallucination labels) to measure the grounding checker; deepset/prompt-injections (Apache-2.0) for attack text; a small hand-written test pack built from Cynbit's public FAQ facts [S60 to S75 as listed in the validation file].

**Baseline and success criteria.** The grounding checker must beat a word-overlap baseline on RAGTruth. The harness must detect every deliberately seeded fault in a reference agent and raise no false regression when nothing changed.

**Differentiation.** No candidate has built it. Mature tools exist (promptfoo, Ragas, DeepEval, Giskard), so the claim is not new features. The difference is in method: deterministic checks kept separate from model judgements, judge reliability measured and reported, and test packs shaped to what Cynbit sells.

**MVP before the deadline.** Yes, about 9 hours. It matches the candidate's strongest area.

**Production roadmap.** CI integration, per-client test packs, trace logging from live agents, human review queue for judge disagreements, voice-agent support.

**Risks.** "Why not use promptfoo?" is a fair challenge. No OpenAI key was detected, so the demo depends on a local model unless a key is supplied. Judge scores can mislead if presented without their error rate.

**Score reasoning.**
- Relevance 5: targets the first-listed service line, with direct evidence in Cynbit's own repository.
- Impact 4: reduces delivery risk and supports sales; not 5 because the number of live deployments is unknown.
- Feasibility 4: well within the candidate's skills; not 5 because no API key was found and local models are slower.
- Depth 5: retrieval, grounding verification, injection testing, structured output validation, judge calibration.
- Evaluation 4: human-labelled public data exists for the judge; the agent test pack itself is small and self-written.
- Differentiation 3: unique among candidates, crowded among tools.

### B. Intelligent document extraction pipeline (opportunity 5)

**Business problem and evidence.** Cynbit sells "LLM automation" of data entry and document handling [S02]. Its blog describes invoice extraction of "vendor, amount, tax, and category" [S56]. The role lists "develop document extraction and processing pipelines" [S07]. No case study shows a delivered document project [S11, S58].

**Users and workflow.** A client's accounts clerk uploads invoices; fields are extracted; low-confidence fields go to a review screen; approved data goes to the accounting system.

**Architecture.** OCR or layout text, schema-constrained extraction (LLM or fine-tuned token classifier), validation rules (totals add up, dates parse), confidence per field, review queue.

**Data and evaluation.** CORD v2: CC BY 4.0, 1,000 receipts with OCR boxes, 800/100/100 split [S78]. Field-level F1 on the test split. SROIE's licence is unclear, FUNSD is non-commercial, DocILE is gated [S79 to S81].

**Baseline and success criteria.** Regular-expression baseline; target is higher field F1 and a calibrated confidence score that sends most errors to review.

**Differentiation.** No candidate has built it. Cloud services are strong and cheap, around USD 0.01 per page for receipts on AWS [S82]. The defensible part is the validation and review layer.

**MVP before the deadline.** Feasible but tight: the dataset is 2.31 GB, and without an API key the extractor would be a local model or a trained classifier.

**Production roadmap.** Indian invoice formats, GST validation, multilingual OCR, accounting integrations.

**Risks.** CORD receipts are Indonesian, so the result says little about Indian documents. LLM extraction can invent values.

**Score reasoning.** Relevance 5 (stated service and role duty). Impact 3 (commodity capability). Feasibility 3 (data size, no key). Depth 4. Evaluation 4 (licensed labelled data, domain mismatch). Differentiation 3.

### C. Intern disengagement early-warning (opportunity 2)

**Business problem and evidence.** BitElevate is the flagship programme [S05] and markets outcomes [S03]. Attrition is assumed from online-course research [S39]; Cynbit publishes no completion figure. There is no direct evidence that dropout is a problem at BitElevate.

**Users and workflow.** A mentor opens a daily list of interns ranked by risk, with reasons, and contacts the top few.

**Architecture.** Features from activity logs up to a checkpoint day; gradient-boosted trees; reason codes; ranked list.

**Data and evaluation.** OULAD: CC BY 4.0, 32,593 enrolments, already downloaded and inspected [S49, S50, S52]. Train on 2013 cohorts, test on 2014. Precision in the top 10%, PR-AUC.

**Baseline and success criteria.** Beat a "days since last activity" rule at day 28.

**Differentiation.** One candidate built a related classifier on synthetic data [S32]. None used real data.

**MVP before the deadline.** Yes, the fastest of the four.

**Production roadmap.** Event export from the intern portal, pilot on one cohort, controlled test of interventions.

**Risks.** University data is not a 60-day PR-based internship; only the method transfers. A prediction does not itself improve completion. Classical ML does not show the candidate's main strengths.

**Score reasoning.** Relevance 3 (real product, unverified problem). Impact 4. Feasibility 5. Depth 3. Evaluation 5. Differentiation 4.

### D. Mentor PR review copilot (opportunity 1)

**Business problem and evidence.** BitElevate promises daily line-by-line senior review [S03] with a stated team of about 15 [S09]. This is the best-evidenced cost problem. Cynbit's blog says it already uses LLMs for code reviews [S56], so some AI assistance may exist.

**Users and workflow.** A mentor opens a PR, sees automated checks and a draft review tied to the task rubric, edits and posts it.

**Architecture.** Static checks; retrieval of the task specification and rubric; LLM draft that explains without giving the fix [S36]; mentor approval.

**Data and evaluation.** CodeReviewer: CC BY 4.0, 4.8 GB; its authors say "dataset quality still varies" [S83]. Judging the quality of a review comment automatically is difficult (my assessment), so evaluation would depend on human rating. No public set of intern PRs graded against a rubric was found.

**Baseline and success criteria.** Hard to define without human rating of comments.

**Differentiation.** Two candidates built it [S25, S26]. CodeRabbit reviews public repositories free [S84], and Copilot code review is widely available [S85].

**MVP before the deadline.** Feasible only with an LLM, and the evaluation would rest on a handful of hand-judged examples.

**Production roadmap.** GitHub App, per-lab rubrics, mentor feedback loop.

**Risks.** Weakest evaluation of the four; most duplicated; may already exist inside Cynbit.

**Score reasoning.** Relevance 5. Impact 5. Feasibility 3. Depth 4. Evaluation 2. Differentiation 1.

## 5. Sensitivity

| Change | Effect |
|---|---|
| A's impact lowered from 4 to 3 | A = 4.10, still first |
| A's feasibility lowered from 4 to 3 | A = 4.10, still first |
| A's feasibility lowered to 2 | A = 3.90, tied with C |
| A's differentiation lowered from 3 to 2 | A = 4.20, still first |
| C's relevance raised from 3 to 4 | C = 4.15, still second |
| D's differentiation raised from 1 to 3 | D = 3.95, still below A |

The selection is stable unless the build proves much harder than expected. That risk is managed by scope cuts listed in the solution document.

## 6. Why the earlier choice was not kept

Before this rubric was supplied, a provisional selection favoured the early-warning model, mainly on data quality. Three things changed:

1. The rubric weights relevance to verified business at 25%. The early-warning problem is assumed; the evaluation gap is visible in Cynbit's own repository.
2. Reading `bitelevate-ai-lab` produced direct evidence that did not exist in Phase 1.
3. The candidate's stated strengths are LLM applications, RAG, agents and automated testing, which the harness uses and the tabular model does not.

The earlier design was never committed. The OULAD file remains in the ignored `data/raw/` folder and is not needed.

## 7. Not selected because it sounds impressive

Checks applied to the winning option:

- **Is the problem evidenced?** Partly. The gap in public material is verified. Cynbit's internal practice is unknown, and the reports must say so.
- **Does it already exist?** Yes, as general tools. The submission must be open about that and must not claim to out-feature them.
- **Can its claims be measured?** Yes, and that is the centre of the design: the harness's own judge is tested against human labels.
- **What it will not claim:** that an LLM judge detects all failures, that passing the suite makes an agent safe, or that prompt injection can be fully prevented [S66, S70, S71].
