# Project Updates

## 2026-12-11 · Tracewell 0.2

- Added a browser dashboard, an explicit Ethereum data source, custom JSON import and report export.
- Separated flows by asset and linked review rules to the underlying transfers. Replaced the nested burst scan with a sliding window.
- Moved question answering to a bounded Responses API loop with server-owned tools, snapshot checks and validated evidence IDs.
- Added provider and model replay tests, a GitHub Actions workflow, browser checks and [reproducible measurement notes](docs/validation.md).
- The entries below describe earlier revisions. See the [README](README.md) for current behavior and API changes.

## 2026-04-09

- Project was in the early backend-demo stage, centered on a deterministic wallet analysis pipeline.
- Main capability was accepting a wallet-style input, deriving structured behavioral features, and returning typed JSON results through FastAPI.
- At this point, the project had not integrated LLM or agent capabilities yet.
- The system looked more like a baseline backend analysis demo or pipeline prototype than an AI-driven backend service.

## 2026-04-11

- The project was upgraded from a pure deterministic pipeline into an MVP that could also use LLM-backed analysis.
- Structured wallet features remained the core input contract, but the analysis layer could now call OpenAI for JSON-shaped risk reasoning.
- The codebase also introduced an agent-oriented path that wrapped existing capabilities as tools, enabling question-driven wallet analysis through a LangChain tool-calling flow.
- This significantly improved the project's AI story and interaction model, but it still remained an MVP rather than a full production blockchain risk platform.

## 2026-04-16

- Completed a backend engineering audit focused on preserving the existing pipeline and agent architecture while improving project maturity.
- Improved structure in the API layer by extracting fixed-pipeline input normalization into a small helper, making route responsibilities clearer without changing behavior.
- Added clearer startup logging configuration through environment-driven log setup, giving the app a more production-style operational baseline while keeping it lightweight.
- Expanded `.env.example` and README configuration notes so runtime knobs for logging and feature thresholds are easier to discover and maintain.
- Added a regression test for the transaction-only analysis path to better protect current API behavior.
- Overall result: same core logic and same API flow, but clearer separation of concerns, cleaner configuration, and slightly stronger MVP engineering quality.

## 2026-04-19

- Improved the generated API demo UI by refining the FastAPI/OpenAPI presentation rather than introducing a separate frontend framework.
- Added clearer endpoint grouping, summaries, and descriptions for the fixed pipeline, agent, and system routes so the docs page is easier to read during demos.
- Expanded request and response schema metadata with field descriptions and example payloads, making the docs-based frontend more self-explanatory.
- Kept the existing backend logic and API behavior unchanged while making the demo experience cleaner and more presentation-friendly.
- Updated the interview preparation document structure so project explanation, system layering, and Q&A are easier to scan in both Chinese and English.
- Flattened the repository layout by moving the project contents from the nested `crypto_ai_agent/` directory to the Git root, so the GitHub view opens directly into the actual app files.
