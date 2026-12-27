# Plan

**Deadline: 28 December 2026, 08:58 AM IST.** Target submission is several hours earlier.

## Phase 1: Research (complete)

- [x] Read Cynbit's official site, careers pages and GitHub organisation
- [x] Check external company profiles
- [x] Survey competitors and comparable AI solutions
- [x] Review publicly visible work by other candidates on the same brief
- [x] Document twelve AI opportunities with a comparison table
- [x] Record sources, access dates and limitations
- [x] Commit research files

## Phase 2: Verification and selection (complete)

- [x] Open primary sources and correct or remove unsupported statements: [research/RESEARCH_VALIDATION.md](research/RESEARCH_VALIDATION.md)
- [x] Read all twelve candidate submissions to establish differentiation
- [x] Read Cynbit's public AI lab repository
- [x] Verify dataset availability and licences
- [x] Detect local hardware, tools and credentials
- [x] Score all twelve opportunities with the weighted rubric: [research/OPPORTUNITY_EVALUATION.md](research/OPPORTUNITY_EVALUATION.md)
- [x] Specify the selected solution: [docs/SELECTED_SOLUTION.md](docs/SELECTED_SOLUTION.md)

**Selected: AI Agent Evaluation and Reliability Harness** (4.30 out of 5; runner-up 3.90).

## Phase 3: Proof of concept

Order of work, with estimated hours. Scope is defined in `docs/SELECTED_SOLUTION.md`.

- [ ] Skeleton: `uv` project, pinned dependencies, `.env.example`, provider layer with mock, Ollama and OpenAI (1.0)
- [ ] Reference RAG agent, knowledge base from public facts, faulty variants (1.5)
- [ ] Test-case format, about 50 cases, runner, deterministic checks (2.0)
- [ ] Groundedness check; download RAGTruth; calibration against human labels (2.0)
- [ ] Run storage, comparison, seeded-fault runs, model comparison (1.5)
- [ ] Static report and small dashboard (1.0)
- [ ] Unit tests, CI workflow in mock mode, clean-clone check (1.0)

Exit condition: the four success criteria in `docs/SELECTED_SOLUTION.md` section 6 are measured and recorded, whether met or not.

## Phase 4: Reports

- [ ] AI Opportunity Report, built from the research files (verified statements only)
- [ ] Technical Approach Report: model choices, data pipeline, prompt engineering and architecture, evaluation, execution plan
- [ ] `README.md`: setup notes, usage, results

## Phase 5: Final review and submission

- [ ] Proofread both reports; check every link
- [ ] Scan for secrets and personal data
- [ ] Review Git history
- [ ] Publish the repository and confirm it is public
- [ ] Submit the repository URL before the deadline

## Time budget

| Phase | Estimate | Finish by (IST) |
|---|---|---|
| 3 Proof of concept | 10 hours | 27 Dec, 22:00 |
| 4 Reports | 3.5 hours | 28 Dec, 01:30 |
| 5 Review, publish, submit | 1 hour | 28 Dec, 02:30 |
| Buffer | 6.5 hours | 28 Dec, 08:58 |

If time runs short, cut in this order: dashboard, third judge variant, model comparison beyond two configurations. Calibration, seeded-fault testing and report quality are not cut.

## Blockers and open items

1. **No OpenAI API key on this machine.** The PoC will run on a local model and a mock unless a key is added to `.env`.
2. **Publishing.** The GitHub CLI is signed in on this machine. A repository name and the candidate's go-ahead are still needed before anything is pushed.
3. **Local model choice.** Only a 2.7 GB model is installed in Ollama. A stronger judge may need a larger download.
