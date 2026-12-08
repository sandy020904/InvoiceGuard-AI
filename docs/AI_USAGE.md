# AI usage

The supplied project specification was prepared with ChatGPT assistance. Codex used the specification to implement the FastAPI and React application, design the SQLite workflow, generate synthetic fixtures and tests, debug failures, review source and draft documentation. Test activity and fixes are recorded in the verification log.

InvoiceGuard sends page images and available embedded text to OpenRouter. The primary extractor is the free NVIDIA model `nvidia/nemotron-3.5-super-vl:free`. Gemini remains a configurable alternative. The provider returns structured fields and reported evidence. Python checks the supported document classification, arithmetic, dates, currency and duplicate candidates. A clerk compares the extraction with the source and explicitly confirms any approval. The mocked provider is used for automated tests and the existing local recording.

The original live OpenRouter benchmark and subsequent retests used the fictional fixtures. The [verification log](VERIFICATION_LOG.md) reports extraction mistakes and separates live API results from tests with a mock. Synthetic results describe this dataset only. The candidate's remaining tasks are to review the implementation and evidence, record the narrated demo and submit the approved materials.

