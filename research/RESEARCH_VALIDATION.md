# Research Validation

Validation date: 27 December 2026. Source IDs refer to [SOURCES.md](SOURCES.md).

Phase 1 relied on search summaries for all industry and competitor material. This file records what happened when the primary sources were opened, what was corrected, and what remains unverified.

## 1. Result in brief

- **About 55 primary pages opened** across papers, tool documentation, dataset pages and vendor pricing pages, plus 21 further Cynbit pages and 10 candidate repositories.
- **5 Phase 1 statements were wrong or unsupported** and have been corrected or removed (section 3).
- **7 items could not be verified** and are removed or marked as such (section 4).
- **One finding changed the picture:** Cynbit's own public AI lab repository contains no evaluation of AI answer quality (section 2.1).

## 2. Gaps resolved

### 2.1 Cynbit material not read in Phase 1

| Item | Finding | Source |
|---|---|---|
| `bitelevate-ai-lab` repository | It is "SupportPulse AI Platform", a FastAPI customer-support API: ticket ingestion, category classification, suggested replies, and similarity search over a knowledge base. Provider is LiteLLM with an offline mock as default. | S54 |
| How SupportPulse works (code read at commit `4b8769f`) | Categorisation is keyword matching. The "embedding" is a 16-number character-count vector labelled `mock_text_embedding`. The reply generator does not use retrieved knowledge-base content. With an API key it sends the ticket to an LLM with a one-line system prompt. | S54 |
| Tests in SupportPulse | One file, four tests. They check a health endpoint, one category label, that a `suggested_reply` key exists, and that search returns at least one result. Nothing tests answer correctness, grounding, injection or output structure. | S54 |
| Context for the above | The repository is a training starter for interns, with 2 commits. It is not presented as a product. The absence of evaluation is a fact about the lab, not proof about Cynbit's client work. | S54 |
| Services page | No statement about testing, evaluation, monitoring, guardrails or accuracy of AI agents. The only reliability figure is "99.9% uptime", under backend systems. | S02 |
| Blog: automation tools (20 May 2026) | Cynbit says it uses Make for most internal automations and "Claude 3.5 Sonnet / GPT-4o" as "primary reasoning engines" for "document summarization, draft generation, and code reviews". Describes Slack bots over internal documentation and multi-agent orchestration. | S56 |
| Blog: small business automation (3 Jan 2026) | Describes an agent that reads contact forms and WhatsApp messages, and invoice extraction: "The AI extracts the vendor, amount, tax, and category". | S56 |
| Blog: customer support (26 Feb 2026) | Recommends "Invest in RAG" so the AI is "grounded in your proprietary, up-to-date documentation". | S56 |
| All three blog posts | None mentions accuracy, hallucination, testing, evaluation or guardrails. | S56 |
| Remaining 8 case studies | Only one names an AI component (Marketing Addict, "AI-driven analytics engine"). None names an LLM, chatbot or document-processing project. Read pages share identical performance badges. | S58 |
| Privacy policy | Names Resend and Prisma as processors. No AI provider named. No retention period. | S57 |

### 2.2 Candidate submissions

All 12 known public repositories have now been read at README level (S25, S26, S29 to S35, S59). No code or text was copied.

| Theme | Count | Notes |
|---|---|---|
| Inbound lead or enquiry handling, including scoping | 6 | Mostly rules or TF-IDF with logistic regression |
| Revio review analysis | 3 | One uses an LLM for aspect classification |
| BitElevate submission or PR review | 2 | Rules plus copy detection; LLM only for wording |
| Learner coaching with a "struggling" classifier | 1 | Decision tree on synthetic data |
| **Evaluation of LLM agents or RAG systems** | **0** | |
| **Document extraction** | **0** | |
| **Dropout prediction on real data** | **0** | |

Shared pattern: all 12 use synthetic or self-written data; none uses a public dataset for its headline result. Two report quantitative evaluation of any kind. Streamlit is the usual demo.

Correction to Phase 1: opportunity 10 (scoping assistant) was marked "partly" covered. Two repositories address it directly.

### 2.3 Local environment (detected, not assumed)

| Item | Detected |
|---|---|
| GPU | NVIDIA GeForce GTX 1080 Ti, 11,264 MiB memory |
| CPU | Intel Core i9-7900X, 10 cores, 20 threads |
| RAM | 15.7 GB total, about 6.6 GB free at time of check |
| Python | 3.15.0 (system), 3.12.15 (through `uv` 0.13.0) |
| Node.js | v26.15.1 |
| Docker | Not installed |
| Ollama | 0.40.25, one model present (`qwen3.5:2b`, 2.7 GB) |
| `OPENAI_API_KEY` | **Not set** in the shell, user or machine environment. No `.env` file in the repository. |

## 3. Corrections made to Phase 1 files

| # | Phase 1 statement | What the primary source shows | Action |
|---|---|---|---|
| 1 | GitHub Copilot code review is "GitHub only" | The documentation lists many surfaces, including IDEs and Azure DevOps | Corrected in `COMPETITOR_ANALYSIS.md` |
| 2 | AI reviewers carry a per-seat price that is "large relative to a ₹3,999 programme fee" | CodeRabbit offers free reviews on public repositories; paid use is now mainly per review (USD 1 per credit) | Hypothesis rewritten |
| 3 | A survey "notes that turning predictions into interventions is the less-solved part" | That wording is not in the abstract. The abstract identifies a methodological gap about data unavailable in real use | Reworded in `AI_OPPORTUNITIES.md` |
| 4 | Bug-detection rates of 44% to 82% for AI review tools | Single blog post, never corroborated | Removed |
| 5 | "The other seven [candidate repositories] are known from search summaries only" | Now read | Section rewritten |

## 4. Statements that could not be verified and are no longer relied on

| Item | Why | Action |
|---|---|---|
| India Skills Report 2026 figures (56.35% employability and others) | The PDF exceeded the fetch size limit; the news article returned HTTP 403 | Figures removed |
| Indian edtech market-size estimates | Not opened; vendor reports with differing definitions | Removed |
| Listed prices for ReputationStacker, GatherUp and TrackMyPG | Aggregator listings, not opened | Removed |
| Leiden thesis on AI feedback being "too generic" | Not opened | Removed |
| Masai and Pesto income-share models | Third-party blog, not opened | Kept, marked unverified |
| OULAD paper in Scientific Data | HTTP 503 twice | Not needed: licence confirmed on two other pages, counts computed from the data |
| Cynbit incorporation date and CIN | Registry aggregators returned HTTP 403 | Still marked second-hand |

## 5. Claims confirmed against primary sources

| Claim | Status | Source |
|---|---|---|
| ICSE-SEET 2026 report: LLM reviewer as a GitHub Action in a Master's course; "more than 100 students"; designed to critique "without offering ready-to-use code solutions" | Confirmed. Full text gives 358 enrolled over two years. | S36 |
| MOOC stopout prediction: "AUCs of 0.7" from one week of data | Confirmed (Taylor, Veeramachaneni, O'Reilly, 2014) | S39 |
| Gardner and Brooks is a survey of student success prediction | Confirmed (2017) | S40 |
| OULAD licence is CC BY 4.0 | Confirmed on the UCI page and on the Open University page | S49, S52 |
| OULAD has 32,593 enrolments, 10,156 withdrawn | Computed directly from the downloaded file | S50 |
| CodeRabbit plans and free tier for public repositories | Confirmed | S84 |
| Birdeye does not publish prices | Confirmed. The AI review-reply feature is not named on the pricing page. | S86 |
| RentOk "15000+ property owners" | Confirmed as the vendor's own claim | S87 |
| Crio: "Work-experience based learning programs". Internshala Trainings: self-paced certificate courses of 4 to 8 weeks. | Confirmed. No prices found for either. | S88 |
| Forage offers free job simulations, "100% free, open access, and self-paced" | Confirmed. Fills a Phase 1 gap. | S89 |

## 6. New verified research for the shortlist

### 6.1 LLM evaluation tools

Read from each project's own pages (S60 to S65). "Not shown" means the pages read did not state it, not that the tool lacks it.

| Tool | Licence | Deterministic checks | Model-graded | RAG grounding | Injection or red-team | Regression comparison | Latency and cost |
|---|---|---|---|---|---|---|---|
| promptfoo | MIT | Yes | Yes | Yes | Yes | Yes | Yes |
| Ragas | Apache-2.0 | Not shown | Yes | Yes | Not shown | Not shown | Not shown |
| DeepEval | Apache-2.0 | Partial (JSON) | Yes | Yes | Roadmap | Partial | Not shown |
| Giskard | Apache-2.0 | Yes | Yes | Yes | Yes | Yes | Not shown |
| LangSmith | Not stated | Code rules | Yes | Not shown | Not shown | Yes | Not shown |
| OpenAI Evals | MIT | Not shown | Yes | Not shown | Not shown | Not shown | Not shown |

Two facts that matter for differentiation:

- promptfoo's README says "Promptfoo is now part of OpenAI" and remains MIT licensed [S60].
- OpenAI's guide says "The OpenAI Evals API and dashboard shut down on November 30, 2026" [S63].

So mature open-source tools already cover most individual capabilities. A new harness cannot claim novelty on features.

### 6.2 How reliable model-based evaluation is

| Finding | Source |
|---|---|
| A strong LLM judge reached "over 80% agreement" with humans, "the same level of agreement between humans". Named weaknesses: "position, verbosity, and self-enhancement biases, as well as limited reasoning ability". | S66 |
| Ragas faithfulness is computed by an LLM: extract claims from the answer, check each against the retrieved context, score = supported claims divided by total claims. | S61 |
| The Ragas paper's abstract makes no numeric claim of agreement with human judgement. | S69 |
| HaluEval: "existing LLMs face great challenges in recognizing the hallucinations in texts". | S68 |
| RAGTruth: about 18,000 RAG responses with word-level human hallucination labels; a fine-tuned small model can be competitive with prompt-based GPT-4 detection. | S67 |
| Indirect prompt injection: "effective mitigations of these emerging threats are currently lacking". | S70 |
| OWASP lists prompt injection first in its LLM Top 10 and says "it is unclear if there are fool-proof methods of prevention". | S71 |
| OpenAI structured outputs constrain output to a JSON Schema, but the application must still "validate any business rules that the schema does not express". | S77 |

Conclusion: model-based judges are useful and imperfect. Any harness must report how well its judge agrees with human labels, and must not present judge scores as ground truth.

### 6.3 Datasets

| Dataset | Licence (as stated) | Size | Use | Verdict |
|---|---|---|---|---|
| RAGTruth | MIT | 17,790 responses, 7,664 with hallucinations | Measure a grounding checker against human labels | Usable |
| HaluEval | MIT | 35,000 samples | Same, alternative | Usable |
| deepset/prompt-injections | Apache-2.0 | 662 rows | Injection examples | Usable; small |
| SQuAD v2 | CC BY-SA 4.0 | about 142,000 rows | Answerable and unanswerable questions | Usable; share-alike applies to redistributed data |
| neural-bridge/rag-dataset-12000 | Apache-2.0, plus Falcon RefinedWeb terms | 12,000 rows | Context, question, answer triples | Usable with care |
| Bitext customer support | CDLA-Sharing-1.0 | about 26,900 rows | Support intents and responses | Usable |
| CORD v2 | CC BY 4.0 | 1,000 receipts, 2.31 GB | Receipt extraction with OCR boxes | Usable; receipts are Indonesian |
| SROIE | CC BY 4.0 on one mirror only; official terms page unreachable (TLS error) | 1,000 receipts | Receipt extraction | Unclear |
| FUNSD | "solely for non-commercial, research and educational purposes" | 199 forms | Form understanding | Restricted |
| DocILE | Gated access "for research purposes" | 6,680 annotated | Invoice extraction | Not usable in the time available |
| CodeReviewer | CC BY 4.0 | 4.8 GB | Code review comments | Usable; authors state "dataset quality still varies" |
| OULAD | CC BY 4.0 | 32,593 enrolments | Dropout prediction | Usable; already downloaded |

### 6.4 Document extraction services

| Service | Price as shown | Source |
|---|---|---|
| AWS Textract, Analyze Expense | USD 0.01 per page (first million, Oregon) | S82 |
| AWS Textract, forms | USD 0.05 per page | S82 |
| Google Document AI, invoice and expense parsers | USD 0.10 per document of up to 10 pages | S82 |
| Azure AI Document Intelligence | Prices did not render on the page read | S82 |

Whether these services return per-field confidence scores was not stated on the pricing pages read.

## 7. Still open

1. Whether Cynbit has live client AI agents, and how it tests them today. Public evidence shows what Cynbit sells and that its public lab has no evaluation; it does not show internal practice.
2. BitElevate's actual completion rate and review workload.
3. Product status and usage of Cynbit Studio, Revio and TenantEase.
4. Registry facts (incorporation date) from a primary source.
5. Independent intern or employee accounts of BitElevate.
6. Sub-folders and report files of candidate repositories were not opened; only READMEs.
