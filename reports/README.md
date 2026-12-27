# Reports

| File | Contents |
|---|---|
| [AI_Opportunity_Report.pdf](AI_Opportunity_Report.pdf) | Analysis of Cynbit's public material, twelve AI/ML opportunities, weighted scoring, and the selected opportunity |
| [Technical_Approach_Report.pdf](Technical_Approach_Report.pdf) | Model choices, data pipeline, prompt design, architecture, experiment results, security, limitations and execution plan |

The PDFs are printed from the HTML sources in `src/` with a Chromium-based browser (Microsoft Edge was used):

```
msedge --headless=new --no-pdf-header-footer --print-to-pdf=AI_Opportunity_Report.pdf src/AI_Opportunity_Report.html
```

Screenshots in `img/` were captured from a fresh clone with no API key, so they show the recorded live results as a reviewer sees them. Every figure in the reports comes from the files in `results/`; nothing was edited by hand.
