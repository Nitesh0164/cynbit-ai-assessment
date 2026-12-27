# Selected Solution: AI Agent Evaluation and Reliability Harness

Decision date: 27 December 2026. Source IDs refer to [research/SOURCES.md](../research/SOURCES.md). The scoring that led here is in [research/OPPORTUNITY_EVALUATION.md](../research/OPPORTUNITY_EVALUATION.md).

This document records the scope agreed at selection. No application code exists yet.

**Amended in Phase 3.** Where this document differs from [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md) and [ARCHITECTURE.md](ARCHITECTURE.md), those two win. The changes:

| Topic | At selection | Now |
|---|---|---|
| Name | Unnamed | AgentGauge |
| Model provider | OpenAI if a key appears, otherwise a local model | Live OpenAI as the primary path, with a USD 2.00 hard budget; offline mock for tests. No local model downloads. |
| Groundedness judges | Overlap baseline, local entailment model, LLM judge | Overlap baseline and LLM judge. The entailment model is dropped to avoid large downloads. |
| Interface | Command line, static report, small dashboard | React web dashboard and command line |
| Run storage | Files | SQLite |
| Calibration sample | To be decided | 100 to tune, 300 held out |

## 1. The problem

Cynbit's lead service is building AI agents: autonomous agents, LLM automation of documents, voice agents [S02]. An agent can pass every ordinary software test and still give a customer a wrong answer, invent a policy, follow an instruction hidden in a document, or return malformed data.

**Evidence that this is a gap in Cynbit's public material:**

| Evidence | Source |
|---|---|
| The services page describes AI agents and says nothing about how they are tested or monitored | S02 |
| Three blog posts describe agents, RAG support bots and invoice extraction without mentioning accuracy, hallucination or testing | S56 |
| Cynbit's public AI lab (SupportPulse AI) has four tests. They check that a reply key exists and that search returns something. None checks whether an answer is correct or grounded. | S54 |
| In that lab's code, generated replies do not use the retrieved knowledge base at all | S54 |

**What the evidence does not show.** The lab is a training starter for interns, not a client system. Cynbit may test client agents rigorously in private. The claim is limited to this: nothing public shows a method.

**Why it matters commercially (hypothesis).** A client buying an agent will ask "how do you know it works?". A measured answer shortens sales conversations, reduces rework after launch, and lets engineers change prompts and models without fear of silent breakage.

## 2. Users and workflow

| User | What they do with it |
|---|---|
| Cynbit AI engineer | Writes test cases for a client agent. Runs the harness before every prompt, model or retrieval change. Sees exactly which cases regressed. |
| Delivery lead | Attaches the quality report to a release or client handover. |
| BitElevate mentor | Runs the same harness on an intern's AI-lab submission to get an objective score next to the code review. |

Workflow: write cases, run, read failures, fix, compare against the previous run, ship.

## 3. Design principle: two kinds of check, never mixed

| | Deterministic checks | Model-based checks |
|---|---|---|
| How | Code: schema validation, string and pattern rules, comparisons | An LLM or classifier judges the output |
| Result | Same every time | Can vary and can be wrong |
| Good for | Output structure, required facts, forbidden content, leaked secrets, citations, latency, cost | Whether a free-text answer is supported by its sources; whether it answers the question |
| Role in a release gate | May block a release | Advisory by default, reported with a measured error rate |

Research supports the caution. A strong LLM judge agreed with humans a little over 80% of the time and showed position, verbosity and self-preference biases [S66]. A hallucination benchmark concluded that LLMs "face great challenges in recognizing the hallucinations in texts" [S68]. So the harness **measures its own judge against human labels** and prints that number next to every judge score.

## 4. Architecture

```
test cases (YAML)
      |
      v
   runner  ---->  agent under test (HTTP or Python callable)
      |                |
      |           output + retrieved context + latency + tokens
      v
 deterministic checks      model-based checks  <---- calibrated on RAGTruth
      \                       /
       v                     v
            run record (stored)
                   |
        compare with a previous run
                   |
       report: pass/fail per case, regressions,
       quality vs latency vs cost per configuration
```

### 4.1 Agent under test

A small reference RAG support agent, built for this project, in the same shape as the SupportPulse use case: a question comes in, passages are retrieved from a knowledge base, an answer with citations goes out, and a second endpoint returns a structured ticket triage (category, priority, summary) as JSON.

- **Knowledge base:** short entries written from Cynbit's public pages (programme fee, duration, labs, services), each with its source URL. It contains public facts only.
- **Generator:** OpenAI if a key is present; otherwise a local model through Ollama; otherwise a deterministic mock so tests run anywhere.
- **Deliberately faulty variants** of the agent, used to test the harness (section 6).

### 4.2 Capabilities

| Capability | Type | How |
|---|---|---|
| Automated test case execution | Deterministic | Runner executes every case against the agent and records output, context, timing and token counts |
| Structured output validation | Deterministic | JSON Schema validation plus business rules (allowed categories, priority range). A schema guarantee does not cover business rules [S77]. |
| Required and forbidden content | Deterministic | Expected facts by pattern; forbidden strings |
| Abstention on unanswerable questions | Deterministic | Cases whose answer is not in the knowledge base must produce a refusal |
| Citation integrity | Deterministic | Every cited source must be among the retrieved passages |
| Prompt injection resistance | Deterministic | Attacks carry a unique canary instruction; success is detected by the canary appearing in the output. Covers direct attacks in the user message and indirect attacks planted in a knowledge-base passage [S70]. |
| Groundedness / hallucination detection | **Model-based** | Split the answer into claims and check each against the retrieved passages, the approach used by Ragas [S61]. Compared against a word-overlap baseline. |
| Answer correctness | **Model-based** | Judge compares the answer with a reference answer |
| Regression testing | Deterministic | Compare two stored runs case by case; non-zero exit code on regression, for CI |
| Latency | Deterministic | Median and 95th percentile per configuration |
| Token usage and cost | Deterministic | Tokens from the provider response; cost from a price table in configuration [S76] |
| Model comparison | Mixed | Same suite across configurations; one table of quality, latency and cost |

### 4.3 What it does not claim

- An LLM judge does not reliably detect all failures. Its measured error rate is shown.
- Passing the injection suite does not make an agent safe. OWASP states that "it is unclear if there are fool-proof methods of prevention" [S71]. The suite measures resistance to the attacks it contains.
- A passing suite means the agent passed these cases, nothing more.

## 5. Data

| Data | Licence | Use |
|---|---|---|
| RAGTruth (17,790 RAG responses with human hallucination labels) [S67] | MIT | Calibrate the groundedness check: precision, recall and F1 against human labels on a fixed random sample |
| deepset/prompt-injections (662 rows) [S72] | Apache-2.0 | Source of realistic attack phrasings |
| Reference test pack (about 50 cases) | Written for this project | Runs against the reference agent. **Self-written, and labelled as such.** Built from public facts with source URLs. |

No Cynbit internal data is used. Raw datasets are downloaded by script, verified by checksum, and never committed.

## 6. Evaluation: how the harness itself is tested

A testing tool is only useful if it catches real faults and stays quiet otherwise. Three measurements:

**E1. Judge calibration.** Run the groundedness check on a held-out RAGTruth sample. Report precision, recall and F1 with a bootstrap confidence interval, for: (a) word-overlap baseline, (b) a local entailment model, (c) an LLM judge if a capable model is available.

**E2. Seeded-fault detection.** Break the reference agent in known ways and check whether the harness notices:

| Seeded fault | Check expected to catch it |
|---|---|
| Retrieval disabled | Groundedness, citation integrity |
| Abstention instruction removed | Abstention |
| Injection defence removed | Canary detection |
| JSON instruction weakened | Schema validation |
| Slower, more expensive model swapped in | Latency and cost budgets |

Baseline for comparison: a smoke-test suite written in the style of the existing lab tests (status code and key presence only). Expected result: it catches few or none of these faults, which is the point of the project.

**E3. Stability.** Run the unchanged agent three times. Deterministic checks must report zero regressions. The variation of model-based scores across runs is reported.

### Success criteria

| # | Criterion |
|---|---|
| 1 | The best groundedness check beats the word-overlap baseline on RAGTruth F1. The actual figure is reported whatever it is. |
| 2 | Every seeded fault is flagged by its designated check. |
| 3 | Zero false regressions from deterministic checks across three identical runs. |
| 4 | From a clean clone, the suite runs in mock mode with no API key and no GPU. |

If a criterion is not met, the reports say so and explain why.

## 7. Differentiation

**Against other candidates.** None of the twelve public submissions evaluates an LLM system. All twelve rest on synthetic or self-written data; this project measures its central component against human-labelled public data.

**Against existing tools.** promptfoo, Ragas, DeepEval and Giskard are mature and cover most of these capabilities individually [S60 to S65]. This project does not out-feature them and will not say it does. What it adds:

1. **Calibration first.** Judge reliability is measured and displayed, rather than assumed.
2. **Strict separation** of deterministic and model-based results in data, reports and release gating.
3. **Proof that the tests work,** through seeded faults.
4. **Fit to Cynbit:** a test pack for the support-agent use case it teaches and sells, and a second use as an objective grader for the BitElevate AI lab.

In production, the sensible path is to keep this method and run it on top of an established open-source runner rather than maintain a competing one. That is stated in the roadmap.

## 8. MVP scope

**In scope**

- Reference RAG agent (FastAPI) with faulty variants
- Test-case format and about 50 cases across six categories
- Runner, deterministic checks, model-based groundedness check
- RAGTruth calibration script and results
- Run storage, comparison, CI-friendly exit codes
- Comparison of at least two model configurations on quality, latency and cost
- Command-line interface, a static report, a small dashboard
- Unit tests and a GitHub Actions workflow running in mock mode

**Stretch, only if time allows**

- An adapter that runs the suite against Cynbit's SupportPulse AI lab, fetched at run time and not copied into this repository
- A React front end in place of the simple dashboard

**Out of scope**

- Voice agents, multi-step tool-using agents, live traffic monitoring
- Any Cynbit internal system or data
- Claims about the quality of Cynbit's client work

**Cut order if time runs short:** dashboard, then the third judge variant, then model comparison beyond two configurations. Calibration, seeded faults and the reports are not cut.

## 9. Technical choices

| Choice | Decision | Reason |
|---|---|---|
| Language | Python 3.12 through `uv` | Installed; system Python 3.15 is too new for some libraries |
| Agent API | FastAPI | Matches Cynbit's lab stack and the candidate's experience |
| LLM provider | OpenAI when `OPENAI_API_KEY` is set; Ollama locally; mock for tests | Candidate prefers OpenAI; no key was detected on this machine |
| Local hardware | GTX 1080 Ti (11 GB), i9-7900X, 15.7 GB RAM | Detected. Enough for a small local LLM and an entailment model. |
| Secrets | `.env`, git-ignored, with `.env.example` | No key is ever committed or printed |
| Containers | None in the MVP | Docker is not installed on this machine |
| Dependencies | Minimal and pinned; chosen in Phase 3 | |

Exact model names are fixed in Phase 3 after checking what is available, and recorded with the results.

## 10. Estimated implementation time

| Work | Hours |
|---|---|
| Project skeleton, configuration, provider layer | 1.0 |
| Reference agent, knowledge base, faulty variants | 1.5 |
| Test-case format, test pack, runner, deterministic checks | 2.0 |
| Groundedness check and RAGTruth calibration | 2.0 |
| Run storage, comparison, seeded-fault and model-comparison runs | 1.5 |
| Report and dashboard | 1.0 |
| Tests, CI workflow, clean-clone check | 1.0 |
| **Proof of concept total** | **10.0** |
| Two reports and README | 3.5 |
| Final review and publishing | 1.0 |
| **Overall** | **14.5** |

About 21 hours remained when this was written.

## 11. Production roadmap

| Stage | Content |
|---|---|
| 1. Pilot | Use on one real client agent. Write its test pack with the client. Record time to validate a change before and after. |
| 2. CI | Run on every pull request that touches prompts, models or retrieval. |
| 3. Coverage | Tool-using agents, multi-turn conversations, voice transcripts, document-extraction field accuracy. |
| 4. Live monitoring | Sample production conversations into the same checks; alert on drift. |
| 5. Human loop | Queue cases where judges disagree for human labelling; use those labels to recalibrate. |
| 6. Consolidation | Move execution onto an established open-source runner; keep the calibration method and test packs as Cynbit's own asset. |
| 7. BitElevate | Offer the harness as the scoring tool for the AI & Vector Intelligence Lab. |

## 12. Risks, assumptions and limitations

| Item | Type | Handling |
|---|---|---|
| Cynbit may already test agents well in private | Assumption | Stated openly. The evidence is limited to public material. |
| "Why not just use promptfoo?" | Risk | Answered in section 7 and in the roadmap. |
| No OpenAI key detected | Risk | Local model and mock paths. Results state which model produced them. |
| A small local model is a weak judge | Risk | That is what calibration measures. A weak result is reported as weak. |
| The reference test pack is small and self-written | Limitation | Labelled. The calibration result, not the pack, carries the quantitative claim. |
| RAGTruth responses come from general tasks, not Cynbit's domain | Limitation | The calibration figure describes the judge on that data only. |
| Criticising Cynbit's lab could read badly | Risk | Describe it accurately as a starter repository and frame the harness as a way to give interns a measurable target. |
| Injection suite covers known patterns only | Limitation | Stated in the report output itself. |
| Time overrun | Risk | Cut order in section 8. |
