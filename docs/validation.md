# Validation notes

Recorded on Windows with Python 3.11.9 on 2026-12-11. All measurements below are local.

## Regression suite

In a new virtual environment, install `requirements-dev.txt` and run the following from the repository root.

```sh
python -m pip check
python -m pytest -q --cov=app --cov=utils --cov-report=term-missing --cov-fail-under=90
python -m scripts.evaluate_agent
```

The reference run passed **60 tests**, covering **593 of 598 executable statements** in `app` and `utils` (99.16%). This measures statement coverage. No claim about fraud detection accuracy follows from this result.

- [Wallet tests](../tests/test_review.py) exercise mixed units, tiny decimal amounts, UTC normalization, inclusive windows, concentration, evidence row IDs and invalid input. A seeded test compares 200 random timelines with a brute-force implementation.
- [Provider tests](../tests/test_ethereum.py) replay valid and malformed payloads, a transient 5xx, timeouts and rate limits. With an in-memory HTTP transport, 20 concurrent readers of one address triggered one fetch.
- [Agent tests](../tests/test_agent_api.py) replay HTTP responses to exercise the tool loop, token accounting, invalid tool arguments, repeated tools, stale snapshots, missing evidence, partial output and fallback behavior.
- [Browser smoke test](../scripts/check_dashboard.py) uses headless Chrome. It checks asset changes, evidence drill-down, filtering, pagination, offline mode, JSON download and import. Screenshots are produced at 1,440 and 390 CSS pixels wide.
- A separate live smoke check used the public address in the README. The adapter received 50 rows, included 44 and excluded 6. A second request returned the same snapshot from cache. A first attempt encountered a transient upstream 500. Results will vary with chain activity and service availability.

## Burst detection microbenchmark

Run `python -m scripts.benchmark`. The script compares the scan in [the original detector](https://github.com/KevinLYT/Crypto_Ai_Agent/blob/b4bd00f11250dff3eb2d32aa965c4c5f2ebd6058/app/services/feature_extraction.py) with the sliding window. Both include sorting and use the same reverse-ordered hourly timestamps, inclusive 3,600-second window and six-transfer threshold. This sparse case prevents the legacy scan from returning early.

| Transfers | Legacy scan | Sliding window |
| ---: | ---: | ---: |
| 250 | 14.762 ms | 0.091 ms |
| 500 | 60.596 ms | 0.138 ms |
| 1,000 | 248.562 ms | 0.286 ms |

Values are medians of three batches. The old detector runs once per batch. The new one runs 100 times per batch, normalized per run. Wall times vary by machine and workload. The old loop also repeatedly converts timestamps. The new loop advances each pointer at most once per row, giving O(n) after sorting and O(n log n) worst-case including sorting. These timings exclude ingestion, HTTP, model calls and serialization.

## Model evaluation

The [eight cases](../scripts/evaluate_agent.py) each define a question, an expected tool, a reference ID and a known evidence substring. The offline command verifies that the evidence exists for the deterministic sample. **No paid model run was performed for these results.**

The optional command `python -m scripts.evaluate_agent --live` uses the server-side key and sends eight synthetic questions to the configured model. This may incur charges for up to 32 requests. The report records tool and citation hits, answers, latency and token usage where available. Counts include provider failures as misses. A route hit checks whether the expected tool was called. A citation hit checks whether the exact expected ID was returned.

Read each answer against its evidence to check quantity, unit, direction, scope and unsupported claims. A model can select the right tool and still misinterpret the result. These eight questions are a regression set for comparing prompt or model changes. They do not form a labeled financial crime dataset.
