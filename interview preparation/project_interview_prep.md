# Tracewell  |  AI 应用与后端面试指南

[项目首页](../README.md) · [测试与性能记录](../docs/validation.md) · [原版 MVP 讲解](https://github.com/KevinLYT/Crypto_Ai_Agent/blob/b4bd00f11250dff3eb2d32aa965c4c5f2ebd6058/interview%20preparation/project_interview_prep.md)

## 简历可用版本

**Tracewell · 可追溯的钱包行为分析 Agent**

Python · FastAPI · Pydantic · HTTPX · OpenAI Responses API · pytest

投 AI 应用岗优先选前两条，投后端岗优先选后两条。

- 基于 OpenAI Responses API 实现 3 个只读工具的问答 Agent，通过服务端交易快照、结构化输出和引用校验约束回答，单次问答最多调用模型 4 次。
- 为 FastAPI 分析服务编写 60 项自动化测试，覆盖工具越界、无效引用、模型超时与上游故障等场景，后端语句覆盖率达 99.16%。另设计 8 组问题与预期证据，支持离线校验和可选的在线评测。
- 接入 Blockscout 以太坊交易接口，实现交易哈希去重、分币种十进制统计、TTL 缓存及并发请求合并。在模拟上游测试中，20 个同地址并发读取只触发 1 次上游请求。
- 将密集交易检测的最坏时间复杂度从 O(n²) 降至含排序的 O(n log n)，以 200 组随机时间序列交叉验证结果。在 1,000 条稀疏时间戳的本地微基准中，检测耗时中位数由 248.56 ms 降至 0.29 ms。

## English résumé

**Tracewell | Wallet Activity Analysis Agent**

Python, FastAPI, Pydantic, HTTPX, OpenAI Responses API, pytest

- Built a tool-calling agent with three read-only tools, server-side wallet snapshots and citation checks, limiting each question to four model requests.
- Developed 60 automated tests covering provider failures, invalid tool calls and unobserved citations, reaching 99.16% backend statement coverage. Created eight evaluation cases for tool selection and evidence retrieval.
- Integrated Blockscout’s Ethereum API with per-asset decimal accounting, transaction deduplication and a TTL cache. Coalesced 20 concurrent reads for one address into a single upstream request in a mocked concurrency test.
- Replaced a quadratic burst detector with a sliding window and validated it against brute force on 200 randomized timelines. Reduced median detection time from 248.56 ms to 0.29 ms on a local benchmark of 1,000 sparsely spaced timestamps.

## 45 秒项目介绍

我做这个项目时遇到一个问题。如果让大模型自己复制一整份交易记录，再把计算结果传给下一个工具，一次抄错就会影响后面的所有判断。我把数据处理和金额计算留在服务端，按币种分别统计，给每条规则命中的交易编号。模型可以根据问题选择查看最近交易、资产流量或者规则证据。它必须引用本次实际看过的证据，后端会验证引用。这样用户从一条结论就能查回具体交易。为了让这个过程可复现，我加入了模拟上游和模型响应的测试，也实测了公开以太坊地址的数据读取。

## English pitch

I built Tracewell to answer a practical question. When an agent flags unusual wallet activity, can a reviewer find the exact transactions behind that explanation? The backend normalizes transfers, computes per-asset flows and attaches transaction IDs to each rule. The agent chooses among three read-only views. The server checks its citations against the evidence returned during that run. I tested provider and model failures using recorded response shapes, verified an Ethereum lookup against Blockscout and compared the sliding-window detector with a brute-force implementation.

## 两分钟演示

1. 打开首页，指出 **Demo data**。样本包含 62 笔转账。切换 ETH 和 USDC，可以看到净流量分别为 +13.78 ETH 和 −929 USDC。说明为什么没有把两种单位相加。
2. 点击 **View 7 transfers**，查看 60 分钟窗口内的 7 笔转账。再点击 **View 1 transfer**，可以定位到 8.65 ETH 的入账。导出 JSON 后用 `signals[].tx_ids` 对照按时间正序排列的 `transactions`。编号从 1 开始。
3. 打开 **Analyze wallet → Ethereum → Use public example**，展示读到的记录数、排除数、交易哈希链接与快照 ID。接口只取第一页。上游不可用时可以手动切回 Demo 继续演示。
4. 打开 **Ask agent**。有 Key 时问“哪个信号最值得先看？请给出交易证据。”核对引用、工具顺序和模型请求次数。没有 Key 时页面显示本地规则摘要，可以展示 `tests/test_agent_api.py` 中的多轮协议回放。
5. 最后运行 `python -m scripts.benchmark`，解释为什么采用稀疏时间序列，以及为什么该结果不能代表端到端延迟。

## 面试追问

**为什么替换 LangChain 的 AgentExecutor？**

旧版缺少依赖上限。我用旧清单干净安装后，LangChain 1.6.0 无法导入原来的 AgentExecutor，导致整个 FastAPI 应用不能启动。项目只有三个无参数的只读工具，显式循环可以直接检查剩余工具、超时、请求次数和证据集合。代价是要自己维护供应商的消息格式与错误映射。如果业务需要跨会话状态或人工审批，可以重新评估编排框架。

**怎么证明 Agent 真的在做决策？**

第一个模型请求要求选择一个工具，后续请求让模型决定继续查询或给出回答。工具执行和规则计算由服务端控制。每个工具最多执行一次，三次工具调用后仅允许最终输出。问题、工具摘要、模型请求次数和 token 用量可以在响应中核对。

**引用合法就能保证回答正确吗？**

不能。后端能拒绝模型从未看过的引用，也能防止模型替换原始金额和结构化等级。模型仍可能把净流入说成净流出。在线评测分别记录预期工具和证据编号是否命中，金额、方向、单位和措辞还需核对。没有真实模型评测结果时，简历只写评测设计。

**同一问题为什么可能返回 409？**

用户看到报表后，新交易可能进入上游第一页。页面传回 `expected_snapshot_id`，后端重新生成快照并比较摘要。若不一致，提示刷新报表，在调用模型前结束请求。摘要用于一致性检查，不能证明数据来自最终确认的区块。

**为什么做单进程缓存和请求合并？**

TTL 缓存解决短时间内重复读取。多个请求同时遇到缓存未命中时，按地址共享一个异步任务。缓存和并发任务仅在单个 worker 内共享。多实例部署需要重新设计缓存一致性、限流和故障恢复。

**风险等级能否用作欺诈判定？**

当前等级反映频率、金额和收款集中度三个规则族的命中数量。批量结算也可能触发这些规则。系统没有标注数据集，也没有证明欺诈检出能力。下一步可以收集带时间戳的已核验标签，按时间切分验证集，记录误报、漏报和不同业务类型的误差。

**哪些结论还没有实测？**

本地验证覆盖了 Windows Python 3.11、Chrome、公开地址读取和模拟的模型调用流程。[GitHub Actions 的首次远程检查](https://github.com/KevinLYT/Crypto_Ai_Agent/actions/runs/48931676173)已在 Ubuntu 上通过 Python 3.11 和 3.12 两组测试。尚未使用付费密钥验证 GPT-6.3 在线回答，也未执行线上压测或多实例部署。
