# Crypto AI Agent Interview Preparation

基于代码库整理：`/Users/kevinlee/Desktop/Crypto_AI_Agent/crypto_ai_agent`

使用方式：
- 先看“中文总览”或“English Overview”，快速建立完整讲述框架
- 再看中文或英文问答区，按面试问题练回答
- 所有内容都基于当前真实代码；涉及未来扩展时会明确说明是“基于代码推断”

---

# 中文总览

## 一眼看懂的项目完整分层介绍

### 1. 项目一句话

这是一个用 FastAPI 搭建的钱包风险分析后端项目。它先把交易数据转换成结构化特征，再通过 rule-based 或 LLM 生成风险分析；同时还提供一个基于 LangChain tools 的 Agent 接口，用来处理自然语言提问。

### 2. 系统分层

#### API 层

- 文件：`app/api/routes.py`
- 作用：接收请求、参数校验、组织调用、返回统一 JSON

#### Schema 层

- 文件：`app/models/schemas.py`、`app/models/agent_schemas.py`
- 作用：定义请求和响应结构，保证接口契约稳定

#### Data / Input Preparation 层

- 文件：`app/services/mock_data.py`、`app/services/wallet_resolve.py`
- 作用：准备交易数据，并确定分析的主体钱包地址

#### Feature Extraction 层

- 文件：`app/services/feature_extraction.py`
- 作用：把原始交易转换成结构化特征，比如净流量、大额交易数、高频标记、独立对手方数量

#### Analysis 层

- 文件：`app/services/ai_analysis.py`
- 作用：基于特征输出统一结构的风险分析
- 特点：无 key 时走 rule-based；有 key 时可走 OpenAI；失败时回退 rule-based

#### Agent Orchestration 层

- 文件：`app/services/agent_tools.py`、`app/services/agent_runner.py`
- 作用：把已有分析能力包装成 tools，让模型根据用户问题决定调用哪些工具

#### Agent Formatting 层

- 文件：`app/services/agent_formatting.py`
- 作用：把 Agent 不稳定的原始输出转成稳定的产品输出，包括自然语言答案、结构化风险对象和工具轨迹

### 3. 两条主链路

#### 固定 pipeline

- 接口：`POST /analyze-wallet`
- 本质：deterministic pipeline
- 作用：稳定、低成本、可测试的 baseline 分析链路

流程：

1. 接收 `wallet_address` 或 `mock_transactions`
2. 规范化输入并确定主体钱包
3. 提取结构化特征
4. 进入分析层
5. 无 key 时走 rule-based，有 key 时可走 LLM，失败再回退规则
6. 返回统一 JSON

#### Agent 链路

- 接口：`POST /agent/analyze-wallet`
- 本质：LLM-driven orchestration
- 作用：根据用户自然语言问题动态调用工具

流程：

1. 接收 `wallet_address` 和 `question`
2. LangChain Agent 选择是否调用工具
3. Tools 复用已有 service：取交易、提特征、做风险评估
4. 后处理层整理出 `agent_answer`、`risk_assessment`、`tool_trace`
5. 返回适合前端和调试的响应结构

### 4. 你可以怎么给面试官讲

你可以直接这样说：

> 我的项目底层是一个 deterministic wallet analysis pipeline。它先把交易转换成结构化特征，再通过 rule-based 或可选的 LLM 输出统一的风险分析结果。在这个基础上，我又加了一层 Agent orchestration，把已有分析能力包装成 tools，让模型能根据用户问题动态决定调用顺序。所以这个项目不是单纯的 LLM demo，而是一个以 feature extraction 和稳定输出契约为核心的后端 MVP。

### 5. 最关键的一句话

> rule-based 是底座，LLM 是增强层，Agent 是编排层。

---

# 中文问答区

## Q1

**问题**

> 为什么这个项目要同时保留 `/analyze-wallet` 和 `/agent/analyze-wallet` 两个接口？

**回答**

我保留这两个接口，不是因为历史包袱，而是因为它们服务的是两类不同需求。

`/analyze-wallet` 是固定 pipeline，它稳定、低成本、容易测试，而且没有 OpenAI key 也能通过 rule-based analysis 正常返回结果，所以它更像系统的 baseline 分析链路。

`/agent/analyze-wallet` 是自然语言交互层。它把已有能力包装成 tools，让模型根据用户问题决定调用哪些工具、按什么顺序调用，所以更灵活，更适合问答式场景和展示 Agent 能力。

一句话总结：一个偏 stable baseline，一个偏 AI interaction。

## Q2

**问题**

> 这个项目真正的核心模块是什么？为什么？

**回答**

我认为这个项目真正的核心不是 OpenAI，也不是 LangChain，而是固定分析 pipeline，尤其是 feature extraction 这一层。

因为这层定义了整个系统真正依赖的数据抽象。原始交易不会直接交给模型，而是先转换成结构化特征，比如总交易数、净流量、大额交易数、独立对手方数量和高频标记。后面的规则分析、LLM 分析、Agent tools，本质上都在复用这层产出的结果。

如果去掉 OpenAI，这个项目还能跑；如果去掉 Agent，这个项目也还成立；但如果没有 feature extraction，这个项目就只剩一个很薄的 LLM demo。

## Q3

**问题**

> 为什么不让大模型直接读原始交易，而要先做 feature extraction？

**回答**

因为我想先做降噪、结构化和可控。

原始交易对 LLM 来说噪声大、token 成本高，而且输出不够稳定。先做 feature extraction，相当于把原始行为压缩成更精炼、更可解释的输入空间。这样既降低成本，也提高输入一致性，还能让规则引擎和 LLM 共用同一套输入契约。

所以这不只是“省钱”，而是让整个系统更稳定、可替换、可测试。

## Q4

**问题**

> 固定 pipeline 从收到请求到返回结果，是怎么走的？

**回答**

这条链路是一个明确顺序的 deterministic flow。

第一步，请求进入 FastAPI 路由层，通过 Pydantic 做参数校验。

第二步，系统决定数据来源。如果传了 `mock_transactions`，就直接使用；如果没有，就根据 `wallet_address` 生成 deterministic mock transactions。

第三步，系统确定分析主体钱包。显式传了 `wallet_address` 就优先使用；否则就从交易里做一个 MVP 级启发式推断。

第四步，交易进入 feature extraction，被转换成结构化特征。

第五步，特征进入分析层。没有 OpenAI key 时直接走 `rule_based_analysis`；有 key 时优先走 OpenAI；如果模型失败或 JSON 解析失败，就回退规则分析。

第六步，系统返回统一结构的响应，包括 `wallet_address`、`extracted_features`、`ai_analysis`。

一句话压缩版：输入规范化 -> 数据准备 -> 主体钱包确定 -> 特征提取 -> 风险分析 -> 统一结构返回。

## Q5

**问题**

> 为什么 `AIAnalysis` 要设计成统一 schema？

**回答**

核心原因是让分析来源可替换，但系统接口不变。

这个项目里有规则分析和 LLM 分析两种来源。如果它们返回不同格式，那上层 API、前端、测试、Agent tools 都得分别适配两套结构，复杂度会明显上升。

统一 schema 的好处有三个：

- 上层调用简单
- 回退和容错简单
- 测试和维护更轻

从架构角度说，这就是在做稳定输出契约。

## Q6

**问题**

> 为什么 `agent_formatting` 这一层是必要的？

**回答**

因为 Agent 的原始输出天然不稳定，不适合直接给前端或上层业务。

如果没有这一层，会有三个问题：

- 最终自然语言输出不稳定，不适合前端绑定和自动化测试
- 风险等级、风险原因、建议、特征和工具调用过程这些结构化信息容易丢失
- 可观测性会变差，不利于调试和演示

所以 `agent_formatting` 的本质不是美化输出，而是把不稳定的 Agent 推理结果转成稳定的产品输出：自然语言答案、结构化风险对象、工具轨迹各自服务不同场景。

## Q7

**问题**

> `wallet_resolve` 为什么不是一个很高级的设计，但仍然值得保留？

**回答**

因为它本质上只是一个 MVP 级启发式。没有显式 `wallet_address` 时，它只是统计哪个地址出现次数最多，就把它当成分析主体，这当然不够严谨，真实链上环境里可能会误判中转地址、多签或合约地址。

但它仍然值得保留，因为它解决了一个很实际的问题：在“只传交易列表、不传主体地址”的场景下，系统至少还能继续工作。

所以我会把它定义成兼容性补丁，而不是高级智能能力。它的价值在于降低输入门槛、支持 demo 场景、给系统提供默认行为。

## Q8

**问题**

> 你这个项目最像 production 的地方是什么，最不像 production 的地方又是什么？

**回答**

最像 production 的地方，不是用了 OpenAI 或 LangChain，而是分层和输出契约设计。

比如：

- route、service、schema 分层清楚
- 固定 pipeline 和 Agent 共用同一套底层能力
- 输出统一为结构化 schema
- LLM 调用失败时有规则回退

最不像 production 的地方，是数据真实性和业务深度还不够。当前还是 mock data，没有真实链上接入、地址标签、缓存、持久化和更完整的可观测性体系。

所以更准确地说，它是一个结构清楚的 backend MVP，而不是完整的 production risk platform。

## Q9

**问题**

> 你说 Agent 是 orchestration layer，不是业务层。两者边界怎么定义？

**回答**

我会把边界定义成一句话：业务层负责能力本身，orchestration layer 负责什么时候、按什么顺序调用这些能力。

在这个项目里，业务层包括 mock data、wallet resolve、feature extraction 和 risk analysis。这些模块即使没有 Agent 也能单独运行。

Agent 不负责重新实现这些逻辑，它只是把这些能力包装成 tools，然后根据用户问题决定要不要调用、先调用哪个、最后怎么组织回答。

所以业务层回答的是“怎么做”，Agent 层回答的是“什么时候调、按什么顺序调、最后怎么表达”。

## Q10

**问题**

> 这个项目是不是有一个 baseline pipeline？它的流程是什么？

**回答**

有，而且这个 baseline 很明确，就是 `POST /analyze-wallet` 对应的固定分析链路。

它不是一个纯 LLM 流程，而是一个以 deterministic feature extraction 和 rule-based analysis 为底座的后端 pipeline。流程本质上是：

- 输入规范化
- 主体钱包确定
- feature extraction
- risk analysis
- 统一结构返回

更关键的是，在 `analyze_wallet_ai` 里：

- 没有 key 时直接走 `rule_based_analysis`
- 有 key 时才尝试 OpenAI
- 如果模型失败，也会回退规则

所以从工程角度讲，这个项目的 baseline 不依赖 LLM 才能成立。

## Q11

**问题**

> 既然已经有 baseline 的 rule-based pipeline，为什么还要加 LLM？

**回答**

加 LLM 不是为了替代 baseline，而是为了增强 baseline。

rule-based 的优势是稳定、便宜、可控、可测试，但它更适合覆盖固定、明确、可枚举的风险信号，比如高频交易、大额交易、显著净流出。真实用户提问不会总是按这些固定规则来问，用户更可能直接问“这个钱包可不可疑”“你帮我总结这个地址的风险重点”。

这时候就需要 LLM 把多个结构化特征组合起来，生成更自然、更灵活、更贴近问题语境的解释。

所以在我的设计里：

- rule-based 是底座
- LLM 是解释增强层
- Agent 是编排和交互层

如果以后要加 RAG，那也是后续增强方向。更适合在接入真实链上标签、地址画像和知识库之后，用来补充事实检索能力，而不是当前版本的核心。

---

# English Overview

## One-Glance Full Project Breakdown

### 1. One-line Description

This is a FastAPI backend for wallet risk analysis. It first converts transaction data into structured features, then generates risk analysis through rule-based logic or optional LLM reasoning. On top of that, it provides a LangChain tool-calling Agent endpoint for natural-language questions.

### 2. System Layers

#### API Layer

- File: `app/api/routes.py`
- Role: receives requests, validates input, orchestrates services, returns typed JSON

#### Schema Layer

- Files: `app/models/schemas.py`, `app/models/agent_schemas.py`
- Role: defines stable request/response contracts

#### Data / Input Preparation Layer

- Files: `app/services/mock_data.py`, `app/services/wallet_resolve.py`
- Role: prepares transactions and determines the subject wallet

#### Feature Extraction Layer

- File: `app/services/feature_extraction.py`
- Role: transforms raw transactions into structured features such as net flow, large transaction count, high-frequency flags, and unique counterparties

#### Analysis Layer

- File: `app/services/ai_analysis.py`
- Role: generates unified risk analysis from extracted features
- Behavior: uses rule-based analysis without a key, optional OpenAI with a key, and falls back to rules on failure

#### Agent Orchestration Layer

- Files: `app/services/agent_tools.py`, `app/services/agent_runner.py`
- Role: wraps existing capabilities as tools and lets the model decide how to call them

#### Agent Formatting Layer

- File: `app/services/agent_formatting.py`
- Role: converts unstable raw agent output into stable product output such as `agent_answer`, `risk_assessment`, and `tool_trace`

### 3. Two Main Flows

#### Fixed Pipeline

- Endpoint: `POST /analyze-wallet`
- Nature: deterministic pipeline
- Role: stable, low-cost, testable baseline analysis path

Flow:

1. Receive `wallet_address` or `mock_transactions`
2. Normalize input and resolve the target wallet
3. Extract structured features
4. Enter the analysis layer
5. Use rules by default, optionally use OpenAI, and fall back to rules on failure
6. Return unified JSON

#### Agent Flow

- Endpoint: `POST /agent/analyze-wallet`
- Nature: LLM-driven orchestration
- Role: answers natural-language questions by dynamically using tools

Flow:

1. Receive `wallet_address` and `question`
2. LangChain Agent decides whether and how to call tools
3. Tools reuse existing services: transaction loading, feature extraction, risk assessment
4. Formatting layer produces `agent_answer`, `risk_assessment`, and `tool_trace`
5. Return a frontend-friendly and debug-friendly response

### 4. What to Tell an Interviewer

You can say:

> The foundation of my project is a deterministic wallet analysis pipeline. It first converts transactions into structured features, then produces unified risk analysis through rule-based logic or optional LLM reasoning. On top of that, I added an Agent orchestration layer that wraps those same capabilities as tools, so the model can dynamically decide how to answer natural-language questions. So this is not just an LLM demo. It is a backend MVP centered on feature extraction, stable output contracts, and layered orchestration.

### 5. Most Important Sentence

> Rule-based logic is the foundation, the LLM is the enhancement layer, and the Agent is the orchestration layer.

---

# English Q&A

## Q1

**Question**

> Why keep both `/analyze-wallet` and `/agent/analyze-wallet`?

**Answer**

Because they serve different goals.

`/analyze-wallet` is the deterministic baseline pipeline. It is stable, lower-cost, testable, and still works without an OpenAI key because it can fall back to rules.

`/agent/analyze-wallet` is the natural-language interaction path. It wraps existing capabilities as tools and lets the model decide how to use them based on the user's question.

In short: one is the stable baseline, and the other is the AI interaction layer.

## Q2

**Question**

> What is the real core of the project?

**Answer**

The real core is not OpenAI and not LangChain. It is the fixed analysis pipeline, especially the feature extraction layer.

That layer defines the structured data abstraction used by everything else. The rule engine, the LLM analysis path, and even the agent tools all reuse the same extracted feature set.

Without OpenAI, the project still works. Without the agent, it still works. But without feature extraction, it becomes just a thin LLM demo.

## Q3

**Question**

> Why not let the LLM read raw transactions directly?

**Answer**

Because I wanted denoising, structure, and control.

Raw transactions are noisy, token-expensive, and less stable for model output. Feature extraction compresses them into a cleaner, more explainable input space. That reduces cost, improves consistency, and lets rules and the LLM share the same input contract.

So this is not only about saving money. It is about making the system more stable and testable.

## Q4

**Question**

> How does the fixed pipeline work end to end?

**Answer**

It is a deterministic sequence.

The request enters the FastAPI route layer and passes Pydantic validation. Then the system decides where transactions come from: user-provided transactions or deterministic mock data generated from the wallet address.

Next, it resolves the subject wallet. Then it sends the transactions into feature extraction, which turns them into structured metrics.

After that, those features go into the analysis layer. Without an OpenAI key, the system uses rule-based analysis. With a key, it can call OpenAI, but if the model fails or returns invalid JSON, it falls back to rules.

Finally, it returns a unified response containing `wallet_address`, `extracted_features`, and `ai_analysis`.

## Q5

**Question**

> Why unify `AIAnalysis` into one schema?

**Answer**

Because I wanted the analysis source to be replaceable while keeping the external contract stable.

If rules and the LLM returned different formats, the API layer, frontend, tests, and agent tools would all need separate adaptation logic. A unified schema keeps integration simpler, fallback cleaner, and testing easier.

This is really about enforcing a stable output contract.

## Q6

**Question**

> Why is `agent_formatting` necessary?

**Answer**

Because raw agent output is too unstable to expose directly.

Without `agent_formatting`, the final answer would vary too much for frontend binding and automated tests, structured risk data could be lost, and debugging would be much harder.

So this layer is not just presentation polish. It converts unstable reasoning output into stable product output: natural-language answer, structured risk object, and tool trace.

## Q7

**Question**

> Why is `wallet_resolve` not sophisticated, but still worth keeping?

**Answer**

Because it is just an MVP-level heuristic. When there is no explicit `wallet_address`, it counts address frequency in the transactions and picks the most common one. That is lightweight, but not rigorous enough for complex real-world chain data.

It is still worth keeping because it lets the system continue working in a transactions-only scenario instead of failing immediately.

So I treat it as a compatibility helper, not as a core intelligence feature.

## Q8

**Question**

> What feels most production-like and least production-like in this project?

**Answer**

The most production-like part is the layering and output contract design:

- clear route, service, and schema boundaries
- shared lower-level logic between the fixed pipeline and the agent path
- unified structured outputs
- rule fallback when LLM calls fail

The least production-like part is the limited data realism and domain depth. It still relies on mock data and lacks real on-chain ingestion, labeling, persistent storage, and stronger observability.

So it is best described as a well-structured backend MVP, not a full production risk platform.

## Q9

**Question**

> If the Agent is the orchestration layer, what is its boundary with business logic?

**Answer**

The business layer owns the capabilities themselves. The orchestration layer decides when and in what order to use them.

In this project, mock data generation, wallet resolution, feature extraction, and risk analysis are business capabilities. They can run without the agent.

The agent does not re-implement those capabilities. It just wraps them as tools and decides which ones to call, in what order, and how to present the result.

## Q10

**Question**

> Does this project have a baseline pipeline? What is it?

**Answer**

Yes. The baseline is clearly the fixed path behind `POST /analyze-wallet`.

It is not a pure LLM workflow. It is a backend pipeline built on deterministic feature extraction and rule-based analysis. The core sequence is:

- input normalization
- wallet resolution
- feature extraction
- risk analysis
- unified response

Most importantly, it does not depend on the LLM to exist. Without a key, it still runs through rules.

## Q11

**Question**

> If the rule-based baseline already exists, why add an LLM?

**Answer**

Because the LLM is there to enhance the baseline, not replace it.

Rule-based logic is stable, cheap, controllable, and testable, but it is better at fixed and enumerable signals such as high-frequency behavior, large transactions, and strong net outflow.

Real users do not always ask questions in those fixed dimensions. They ask things like "Does this wallet look suspicious?" or "Can you summarize the risk of this address?" That is where the LLM becomes useful. It combines multiple structured signals and turns them into more natural, more flexible, question-aware explanations.

So in my design:

- rule-based logic is the foundation
- the LLM is the interpretation enhancement layer
- the agent is the orchestration and interaction layer

If I add RAG in the future, that would be a later enhancement for factual retrieval after integrating real labels and knowledge sources, not the core of the current version.
