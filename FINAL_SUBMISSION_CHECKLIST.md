# Final submission checklist

## Prepared

- [x] SmartDocs README headings and setup instructions match the project template. [README](README.md)
- [x] Questions remain explicitly unanswered where no customer response was supplied. [Questions & Assumptions](docs/QUESTIONS_AND_ASSUMPTIONS.md)
- [x] OpenRouter and the exact free NVIDIA model are documented. Gemini remains configurable. [AI usage](docs/AI_USAGE.md)
- [x] T10 approval and reclassification regression coverage includes stale checks on an older record. T03 extraction looks for a separate printed balance without inferring a missing value.
- [x] Original live evidence and retest evidence are preserved under `docs/verification/`. [Verification log](docs/VERIFICATION_LOG.md)
- [x] Backend, frontend, browser and production build checks ran. The browser test used its explicit test provider.
- [x] Project-scoped Git ignore behavior excludes environment files, databases, uploaded data, dependencies and local benchmark output. The reports under `docs/verification/` are intended for the submission repository.
- [x] Exact demo startup commands and sample filenames are ready. [Demo script](docs/DEMO_SCRIPT.md)

## Candidate actions before submission

- [ ] Use a dedicated InvoiceGuard GitHub checkout. This workspace resolves to a parent Git repository. Review the project files and the staged diff in the dedicated checkout before committing or pushing. Verify that the synthetic fixtures and `docs/verification/` are included and that no secrets, uploads or databases are staged.
- [ ] Record the narrated 3–5 minute demo with live OpenRouter extraction and the synthetic files listed in the [demo script](docs/DEMO_SCRIPT.md). The spec permits a screen recording in place of a deployment. The existing test-provider recording is labeled as such.
- [ ] Fill in the real repository link, narrated recording link and actual time spent. Add a hosted URL only if a credential-gated deployment was verified. [Submission summary](docs/SUBMISSION_SUMMARY.md)
- [ ] Review the questions, assumptions, implementation and benchmark discrepancies, and submit through the assessment channel.
