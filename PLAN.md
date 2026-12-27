# Plan

**Deadline: 28 December 2026, 08:58 AM IST.** Target submission is at least one hour earlier.

## Phase 1: Research (complete)

- [x] Read Cynbit's official site, careers pages and GitHub organisation
- [x] Check external company profiles
- [x] Survey competitors and comparable AI solutions
- [x] Review publicly visible work by other candidates on the same brief
- [x] Document twelve AI opportunities with a comparison table
- [x] Record sources, access dates and limitations
- [x] Commit research files

## Phase 2: Selection and design

- [ ] Resolve the open questions below
- [ ] Score the shortlisted opportunities against agreed criteria and choose one
- [ ] Confirm that a suitable public dataset exists, is downloadable, and has a usable licence
- [ ] Define the PoC scope: input, output, model, baseline, metric, demo

Exit condition: one opportunity chosen, dataset in hand, success metric written down.

## Phase 3: Proof of concept

- [ ] Project skeleton, pinned dependencies, `.gitignore`, `.env.example`
- [ ] Data loading and preparation
- [ ] Baseline, then the main approach
- [ ] Evaluation on held-out data, with failure cases
- [ ] Minimal demo (command line or small web app)
- [ ] Tests for the core logic
- [ ] Run from a clean clone to confirm the README steps work

Exit condition: a reviewer can clone, install and run the demo and reproduce the reported numbers.

## Phase 4: Reports

- [ ] Open and verify every external source that will be quoted (see `research/SOURCES.md` section D)
- [ ] AI Opportunity Report, built from the research files
- [ ] Technical Approach Report: problem, data, method, evaluation, limits, next steps
- [ ] Update `README.md` with setup, usage and results

## Phase 5: Final review and submission

- [ ] Proofread both reports; check every link
- [ ] Check for secrets and personal data
- [ ] Review Git history
- [ ] Publish the repository and confirm it is public
- [ ] Submit before the deadline

## Time budget

Proportions of the remaining time, to be converted to clock times at the start of Phase 2.

| Phase | Share |
|---|---|
| 2 Selection and design | 10% |
| 3 Proof of concept | 50% |
| 4 Reports | 30% |
| 5 Review and submission | 10% |

If time runs short, cut PoC features before cutting evaluation or report quality.

## Open questions before Phase 2

1. Is the original assignment email available, and does it state evaluation criteria or a report format?
2. Is an LLM API key available (which provider), or must the PoC run fully offline?
3. What is the candidate's strongest area: classical ML, NLP and LLMs, or document processing? The PoC should play to it.
4. What hardware is available (GPU or CPU only)?
5. Should the PoC avoid ideas other candidates have already published, or take a common idea and execute it better?
6. Which Git author name and email, and which GitHub account, should the public repository use?
