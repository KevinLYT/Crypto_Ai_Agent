# Tracewell · Wallet activity analysis

A FastAPI application for reviewing wallet activity and asking questions about specific transfers. Python computes the figures and assigns review priority. An optional agent selects read-only tools, then cites evidence from the same report.

**[中文项目讲解与面试准备](interview%20preparation/project_interview_prep.md)** · [Measurement notes](docs/validation.md) · [Mobile view](docs/mobile.png)

![Tracewell dashboard showing ETH inflows and outflows, two review signals and the underlying transfers](docs/dashboard.png)

## Run locally

Use Python 3.11 or 3.12. Run these commands from the repository root. The dashboard and the synthetic ledger work without an API key or a JavaScript build step.

<details>
<summary>Windows 中文启动指南</summary>

1. 安装 Python 3.11 或 3.12，确保 PowerShell 能运行 `python --version`。如果项目已经下载，直接打开包含 `README.md` 的文件夹。
2. 双击 `start.cmd`。首次运行会在项目目录创建 `.venv` 并联网安装运行依赖。看到 `Uvicorn running on http://127.0.0.1:8000` 后，打开 [本地首页](http://127.0.0.1:8000/)。使用期间请保留启动窗口，结束时在窗口中按 Ctrl+C。
3. 首页默认显示 62 笔模拟转账。点击 **View 7 transfers** 可以查看触发密集转账规则的交易。要查询真实以太坊数据，点击 **Analyze wallet → Ethereum → Use public example → Run analysis**。这里只查询公开地址的第一页记录。
4. 可选的 **Ask agent** 需要 OpenAI API Key。如果还没有 `.env`，在项目目录运行 `Copy-Item .env.example .env`，用文本编辑器填写 `.env` 里的 `OPENAI_API_KEY` 并重启服务。请勿将密钥放进 `.env.example` 或提交到 GitHub。模型调用可能产生费用。

如果提示端口 8000 已占用，先打开 [健康检查](http://127.0.0.1:8000/health) 看服务是否已经运行。需要换端口时，在项目目录用 PowerShell 执行 `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001`，然后访问 [备用地址](http://127.0.0.1:8001/)。

</details>

**Windows PowerShell**

Double-click `start.cmd` or run `.\start.cmd` in PowerShell. It creates a local virtual environment and installs runtime dependencies on first use. Keep the window open while using [Tracewell](http://127.0.0.1:8000/). Press Ctrl+C in that window to stop the service.

For development and testing, use the full setup below.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**macOS / Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/) or [Swagger UI](http://127.0.0.1:8000/docs). For runtime dependencies alone, install `requirements.txt`.

1. In **Asset flows**, switch between ETH and USDC. The sample has a net inflow of 13.78 ETH and a net outflow of 929 USDC.
2. Select **View 7 transfers** to inspect a burst. Clear the filter and open **Large ETH transfer** to find the 8.65 ETH receipt.
3. Choose **Analyze wallet** to try a public Ethereum address or paste [a custom request](data/analyze_wallet_request.example.json). **Export JSON** saves the full report, independent of table filters.
4. Open **Ask agent**. Without a key the dialog displays the local rule summary. With a key it accepts questions such as “Which transfers should I review first, and why?”

## Data boundaries

| Source | Request | Scope |
| --- | --- | --- |
| `demo` | `{"wallet_address":"0xabc"}` | Synthetic, deterministic sample with 62 transfers across two assets. An address alone defaults to demo mode. |
| `custom` | `{"mock_transactions":[…]}` | 1–5,000 rows. An explicit wallet takes precedence. Otherwise the most frequent participant wins, with ties broken by first appearance. |
| `ethereum` | `{"source":"ethereum","wallet_address":"0xd8da6bf26964af9d7eed9e03e53415d37aa96045"}` | First page of [Blockscout address transactions](https://docs.blockscout.com/api-reference/get-address-transactions) for Ethereum mainnet. Only successful external ETH value movements. |

The Ethereum adapter deduplicates transaction hashes and skips failed or pending transactions and contract creation. It excludes gas, internal transfers and ERC-20 logs. A per-worker cache holds 128 addresses for up to 60 seconds. Concurrent requests for the same address share one fetch. Selected 5xx errors get one retry. Upstream failures return an error and never substitute demo data.

Each report records `source`, `scope`, `has_more`, received and excluded counts, and a SHA-256 snapshot ID. A snapshot identifies the analyzed sample and derived evidence. It does not establish chain finality or prove data authenticity.

## Architecture

```mermaid
flowchart LR
    A[Demo / JSON / Blockscout] --> B[Normalize and filter]
    B --> C[UTC windows and per-asset flows]
    C --> D[Rule report + evidence IDs]
    D --> E[Dashboard and JSON]
    D --> F[Read-only tools]
    F <--> G[Responses API]
    G --> H[Validate citations]
    H --> E
```

- [Normalization and feature extraction](app/services/feature_extraction.py) keep positive transfers involving exactly one side of the target wallet. Naive timestamps are interpreted as UTC. Amounts are grouped by uppercased symbol. Use quoted decimals for custom input to preserve up to 18 fractional digits. Symbols alone cannot distinguish contracts sharing the same ticker.
- [Review rules](app/services/ai_analysis.py) count distinct families. Frequency triggers at six transfers within an inclusive hour or eight transfers per active UTC day on average. Size triggers at three times the mean for that asset. Concentration triggers when one recipient takes at least 80% of outgoing value over at least four outgoing transfers of that asset. Thresholds live in [the environment template](.env.example).
- Zero, one, or at least two rule families yield low, medium, or high review priority. Empty samples return `insufficient_data`. Each signal links to one-based `tx_ids` in the chronological `transactions` array. These heuristics guide manual review. They cannot establish identity, intent or fraud.
- [Agent orchestration](app/services/agent_runner.py) permits one call per tool, three tool calls total, up to four model requests and a 60-second overall model deadline. Tools accept no arguments. The model can select an evidence view but cannot submit a replacement wallet, ledger or risk score.
- [Citation validation](app/services/agent_formatting.py) rejects references absent from the tool outputs observed during that request. The server supplies the cited text. Review the prose separately because a valid reference alone cannot prove a claim.

## HTTP contracts

| Endpoint | Behavior |
| --- | --- |
| `GET /health` | Reports local status and whether a key is configured. No provider call. |
| `POST /analyze-wallet` | Always computes the deterministic report. Add `"explain":true` for an optional model summary. Check `explanation_status` for disabled, unconfigured, completed or fallback. |
| `POST /agent/analyze-wallet` | Same input sources plus `question`. Returns `agent_answer`, `citations`, `tool_trace`, model usage, deterministic features and priority. Pass `expected_snapshot_id` to reject changed data with HTTP 409. |

Invalid requests return 422. The agent returns 503 without credentials and 502 for provider or evidence validation failures. Blockscout throttling maps to 503 and timeouts to 504. Responses include `X-Request-ID` and `Server-Timing`.

**Changes since the MVP.** The root serves HTML. The two POST paths remain. Use `extracted_features.by_asset` for exact decimal strings. Legacy aggregate amount fields are approximate for a single asset and null for mixed units. The `ai_analysis` and `risk_assessment` fields contain rule output. Model commentary is opt-in and separate. The agent now calls the Responses API directly, replacing the old LangChain executor.

## Optional model configuration

Copy `.env.example` to `.env`, set `OPENAI_API_KEY` on the server and restart. The example uses [`gpt-6.3-astra`](https://developers.openai.com/api/docs/models). Change `OPENAI_MODEL` to a model your account can access. A custom `OPENAI_BASE_URL` must support the Responses API, [function calling](https://developers.openai.com/api/docs/guides/function-calling) and [strict structured output](https://developers.openai.com/api/docs/guides/structured-outputs).

Questions and selected evidence go to the configured provider with `store: false`. The tools omit wallet and counterparty addresses. Do not include secrets in questions. Ethereum mode sends the public address to Blockscout. Keep the server local until authentication, rate limits and spending controls are in place.

## Verification

Use the virtual environment's Python interpreter.

```sh
python -m pytest -q --cov=app --cov=utils --cov-fail-under=90
python -m ruff check app tests scripts utils
python -m ruff format --check app tests scripts utils
python -m scripts.evaluate_agent
python -m scripts.benchmark
```

[GitHub Actions](.github/workflows/checks.yml) defines Python 3.11 and 3.12 checks. The default tests and fixture checks require no external services. For the optional browser test, install Chrome and `python -m pip install playwright==1.66.0`, then run `python -m scripts.check_dashboard`. See [validation notes](docs/validation.md) for benchmark scope and the separate paid model evaluation.
