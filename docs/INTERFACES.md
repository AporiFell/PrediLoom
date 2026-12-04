# PrediLoom 接口清单与模块分层

本清单按“**核心算法 / 实验脚本 / 领域适配器与离线测量 / 历史冻结产物**”四层整理 PrediLoom 的全部可调用接口。基点为 `09860d6ee29a8f5f6dc4f756525ac0362fdf1829`（PL-01–PL-03 冻结于 `cade577f58047c4f9cd93b3f98828c6638b46af0`；PL-04 新增 `retrieval`、`weights`、`disclosure`）。

---

## 一、仓库分层总览

| 层级 | 模块与路径 | 职责与依赖 |
|---|---|---|
| **1. 核心算法层（独立可复用）** | `prediloom/`：<br>• 单目标二元定位：`model.py`, `search.py`, `uncertainty.py`<br>• 多解需求检索与渐进披露：`retrieval.py`, `weights.py`, `disclosure.py`（均由 `prediloom/__init__.py` 导出）<br>`pl02/` 算法原语（`__init__.py` 导出的 `guarded_design`, `Meter`, `compatible_mask`, `feasible`, `posterior_worlds`, `plan`, `signature`, `forecast`, `execute`） | 有限二元矩阵建模、单/复合谓词生成、贪心/联合/穷举优化、多轮决策、未知属性与规则传播、查询成本评价；以及多解结构化需求检索、外部动态权重接入与渐进披露。<br>**仅依赖 Python 3.12+ 标准库**，不依赖视觉运行时。 |
| **2. 实验脚本与合成数据** | `prediloom/data.py`, `prediloom/experiment.py`, `prediloom/summarize.py`<br>`pl02/reproduce.py`, `pl02/{joint,cost,constraints,budget}.py` 的 `run()` / CLI<br>`scripts/reproduce_pl01.sh`, `scripts/reproduce_pl02.sh` | 合成面板生成、批量实验运行、指标汇总与预算曲线绘图。<br>`prediloom.summarize` 绘图依赖 `requirements/plot.txt`（Matplotlib）。 |
| **3. 领域适配器与离线视觉测量** | `prediloom/domain.py`（PL-01 VisuReach 能力表敏感性）<br>`pl02/domain.py`（直接能力过滤 `filter_capabilities`）<br>`pl02/vision.py`, `pl02/register.mjs`<br>`pl03/{protocol,planning,measurement,run}.py`, `pl03/routes.mjs`, `scripts/reproduce_pl03.sh` | 能力矩阵直接检索、VisuReach / EvidenWeft Stage 18 冻结代码适配、覆盖规划与受控视频离线测量。<br>离线视觉部分额外依赖 `requirements/pl02-vision.txt`、Node.js、FFmpeg/FFprobe 与 Git。 |
| **4. 历史研究结果与评价锁** | `config/PL02_EVALUATION_LOCK.json`, `config/PL03_EVALUATION_LOCK.json`<br>`data/pl01/`, `data/pl02/`, `results/pl01/`, `results/pl02/`, `results/pl03/`<br>`docs/pl01/`, `docs/pl02/`, `docs/pl03/` | 冻结基线配置、SHA-256 校验锁、历史 JSON/CSV/PNG 实验产物与专题报告（只读存档，不可改写）。 |

---

## 二、可独立使用的核心算法接口清单

以下接口均可在不接入 VisuReach、不依赖视觉库、不运行历史实验脚本的情况下独立导入使用。快速示例见 [minimal_identification.py](../examples/minimal_identification.py)。

### 1. 候选属性矩阵

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `Matrix(names, rows, ids=None, prior=None)` | `prediloom.model`（已导出至 `prediloom`） | 构造有限二元属性矩阵；校验非空、列名唯一、`0/1` 矩形、非负有限先验并归一化；内部将各列预编码为整数位掩码 `columns` 与全集掩码 `all`。 |
| `Matrix.read(path)` | `prediloom.model` | 从 JSON 文件读取 `names`、`rows` 及可选 `ids`、`prior` 构建 `Matrix`。 |
| `indices(mask)` | `prediloom.model`（已导出至 `prediloom`） | 将整数位掩码解码为升序的 0-based 候选索引迭代器。 |

### 2. 基础及复合谓词生成

保留单谓词（`width=1`）与正向析取复合谓词（`width=2` 或 `3`）的统一构造入口：

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `Question(terms, yes)` | `prediloom.model`（已导出至 `prediloom`） | 不可变谓词表示：`terms` 为升序去重的基础属性列索引元组（长度 1–3），`yes` 为满足析取 $\bigvee_{j\in\text{terms}} B_{xj}$ 的候选位掩码。 |
| `Matrix.question(terms)` | `prediloom.model` | 根据 1 至 3 个列索引构造规范化 `Question`（正向 OR）。 |
| `Matrix.questions(width, active=None, *, collapse_patterns=True)` | `prediloom.model` | 生成当前候选子集 `active` 上宽度不超过 `width`（`1`、`2` 或 `3`）的候选问题池。跳过恒假/恒真分裂；`collapse_patterns=True` 时按当前真值模式去重并保留最短/字典序优先代表，设为 `False` 时保留不同表达式用于短路或求值成本对照。 |

### 3. 问题组优化（保留贪心、联合束搜索、精确枚举与保底策略）

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `Design(questions, parts, evaluated)` | `prediloom.search`（已导出至 `prediloom`） | 优化结果数据类，记录所选问题元组、终止分区及候选扩展计数。 |
| `OBJECTIVES` | `prediloom.search`（已导出至 `prediloom`） | 支持的分区目标元组：`("pairs", "entropy", "unique", "worst", "signatures")`（`objective_score` 另支持 `"prior_entropy"`）。 |
| `design(matrix, pool, budget, *, active=None, method="beam", objective="pairs", beam_width=4, seed=0, eval_cap=None)` | `prediloom.search`（已导出至 `prediloom`） | 在回答前优化单批固定问题组。`method="greedy"` 为单步贪心，`method="beam"` 为宽度 `beam_width` 的联合束搜索，`method="random"` 为固定种子随机抽样。支持 `eval_cap` 硬限制任意目标上的缓存基础求值数。 |
| `guarded_design(matrix, pool, budget, *, active=None, objective="pairs", eval_cap=None)` | `pl02.joint`（已导出至 `pl02`） | PL-02 保底联合优化：同目标、同题池、同预算（及同 `eval_cap`）下同时运行 `method="greedy"` 与 `method="beam"`，返回 `(greedy, beam, chosen)`，防止固定束宽在浅层平局时劣于贪心。 |
| `exact(matrix, pool, budgets)` | `prediloom.search`（已导出至 `prediloom`） | 针对小规模矩阵穷举所有不超过 `max(budgets)` 的题组，返回各预算下每个 `OBJECTIVES` 的精确最优解与 Pareto 非支配前沿及总枚举子集数。 |
| `dominates(left, right)` | `prediloom.search`（已导出至 `prediloom`） | 向量 Pareto 支配比较（各维不劣且不全等）。 |

### 4. 可区分性分析

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `refine(parts, question)` | `prediloom.model`（已导出至 `prediloom`） | 用单道 `Question` 将当前候选分区 `parts` 细分为非空假/真子集。 |
| `partition(active, questions)` | `prediloom.model`（已导出至 `prediloom`） | 按顺序应用 `questions`，返回联合回答签名诱导的候选分区。 |
| `measure(matrix, parts)` | `prediloom.model`（已导出至 `prediloom`） | 计算分区区分指标：`signatures`、`unique_fraction`、`worst_remaining`、`expected_remaining`、`prior_expected_remaining`、`entropy_bits`、`prior_entropy_bits`、`pair_separation`、`attribute_determined`。 |
| `bounds(matrix, questions, budget, active=None)` | `prediloom.model`（已导出至 `prediloom`） | 计算等价基础行类 `identical_base_classes`、全题池签名上限 `full_pool_signatures`、可唯一定位率上限 `full_pool_unique_fraction`、信息容量 `bit_capacity` 与 `signature_upper_bound`。 |
| `partition_scores(parts)` / `objective_score(parts, objective, prior)` | `prediloom.search`（已导出至 `prediloom`） | 计算或提取优化目标标量值。 |

### 5. 答案约束及候选更新

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `remaining(active, questions, answers)` | `prediloom.model`（已导出至 `prediloom`） | 确定性二元核心更新：按 `answers`（严格取 `0` 或 `1`）将 `active` 掩码与 `question.yes` 或 `~question.yes` 求交；矛盾时返回 `0`。 |
| `compatible_mask(matrix, group, observations)` | `pl02.cost`（已导出至 `pl02`） | 允许观测中包含 `None`（未知/失败）；仅对非 `None` 回答施加掩码约束，未知项跳过。 |
| `posterior(matrix, questions, answers, *, common_flip, false_yes, false_no)` | `prediloom.uncertainty`（已导出至 `prediloom`） | 在候选先验与共享信道翻转 + 非对称假阳性/假阴性噪声模型下计算归一化后验分布；缺失回答（`None`）自动边缘化；总概率为 0 时返回 `None` 表示矛盾。 |
| `credible_set(weights, mass=0.95)` | `prediloom.uncertainty`（已导出至 `prediloom`） | 按后验权重从高到低构造累计质量达到 `mass` 的可信候选索引集合。 |

### 6. 多轮查询与预算控制

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `adaptive(matrix, budget, batch_size, width, *, method="beam")` | `prediloom.search`（已导出至 `prediloom`） | 构造分批或逐题（`batch_size=1`）自适应决策树，节点内按剩余候选 `active` 重新选批，无有效区分题或已唯一定位时停止，返回 `(leaves, paths, evaluated)`。 |
| `forecast(matrix, pool, budgets, *, active=None)` | `pl02.budget`（已导出至 `pl02`） | 沿预算网格使用 `guarded_design` 单调保底预测各预算下的 `expected_remaining` 与边际改善。 |
| `execute(matrix, width, cap, rounds, *, goal=None, marginal=0.0)` | `pl02.budget`（已导出至 `pl02`） | 受总题数上限 `cap` 与最大交互轮数 `rounds` 约束的多轮策略执行器；可选期望剩余目标 `goal` 与最低平均边际收益门槛 `marginal` 实现提前停止。 |

### 7. 未知属性和规则传播

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `worlds(row, rule=None)` | `prediloom.uncertainty`（已导出至 `prediloom`） | 枚举含未知属性（`None`）部分行的一切二元补全，并按硬约束 `rule(world)` 过滤。 |
| `matches(world, questions, answers)` | `prediloom.uncertainty`（已导出至 `prediloom`） | 检验完整二元世界 `world` 是否与含可选 `None` 的回答序列相容。 |
| `compatible(rows, questions, answers, rule=None)` | `prediloom.uncertainty`（已导出至 `prediloom`） | 返回至少存在一个满足 `rule` 且与 `answers` 相容的二元补全的候选行索引。 |
| `feasible(rows, rule=None)` | `pl02.constraints`（已导出至 `pl02`） | 预先为每个含未知属性的候选行枚举全部满足 `rule` 的可能世界元组。 |
| `posterior_worlds(completions, group, answers)` | `pl02.constraints`（已导出至 `pl02`） | 在已展开的可能世界集合上施加题目与回答（允许 `None` 跳过）过滤，同时更新剩余候选与已确定属性列。 |
| `plan(completions, width, budget, *, greedy)` | `pl02.constraints`（已导出至 `pl02`） | 面向部分已知矩阵的最小期望剩余风险规划器；独立保留 `greedy=True`（贪心）与 `greedy=False`（全组合联合枚举）两条路径。 |

### 8. 查询成本评价

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `evaluate_path(matrix, target, questions, batches)` | `prediloom.model`（已导出至 `prediloom`） | 统计单目标沿给定问题组与轮数的逻辑题数、项出现次数、不同项数、跨题缓存且列序短路的 `base_evals`、无缓存短路 `uncached_evals`、轮数与肯定答次数。 |
| `path_costs(matrix, paths)` | `prediloom.model`（已导出至 `prediloom`） | 对所有目标路径聚合均值、`max_base_evals`、`max_questions`、`max_rounds` 与 `yes_rate`。 |
| `Meter(row, roots, failed, model, prices, *, cache="session", short=True)` | `pl02.cost`（已导出至 `pl02`） | 细粒度成本计价器：区分 `"external"`（外部二元接口）、`"independent"`（独立基础求值）、`"shared"`（共享根 + 派生）；支持 `"session"` / `"batch"` / `"none"` 三种缓存作用域、OR 短路开关与失败尝试计费（`None` 既不免费也不当作否）。 |
| `evaluate(matrix, batches, roots, failed, model, prices, *, cache="session", short=True)` | `pl02.cost` | 使用 `Meter` 跨全候选行评估多轮批次组 `batches` 的期望/最坏剩余、唯一率、总成本与计算成本均值/最大值。 |

### 9. 结构化需求检索（PL-04 多解模式，独立于单目标定位）

适用于“候选能力较多，需帮助 Agent 用基础或复合谓词表达需求并返回全部兼容候选”的场景，详细指南见 [结构化需求表使用说明](pl04/REQUIREMENT_FORM_GUIDE.md) 与 [requirement_retrieval.py](../examples/requirement_retrieval.py)：

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `CapabilityProfile` / `CapabilityCatalog` | `prediloom.retrieval`（已导出至 `prediloom`） | 声明能力目录及每个候选的二元属性支持、可选理论未知属性 `unknown_attributes`、可用方法 `methods` 与外部引用标识 `weight_ref`/`reference_id`；支持 `from_profiles` 与 `from_matrix`。 |
| `RequirementClause(terms, operator="any", answer="yes")` | `prediloom.retrieval`（已导出至 `prediloom`） | 单条需求子句：1–3 个去重基础属性、`operator`（`"any"` 最多 2 个 OR 或 `"all"` AND）、`answer`（`"yes"` / `"no"` 需求否定 / `"unknown"` 未知 / `"not_needed"` 不需要）。 |
| `RequirementForm(questions, excluded, weights_for, priorities)` | `prediloom.retrieval`（已导出至 `prediloom`） | 完整需求表，严格校验显式能力排除 `excluded` 与需求效用优先级 `priorities`（须出现在 `weights_for` 中）；支持 `from_dict`。 |
| `retrieve_candidates(catalog, form, *, external_weights=None, valid_weight_keys=None, sort_by_priority=False)` | `prediloom.retrieval`（已导出至 `prediloom`） | 基于 `Matrix`、`Question`、`remaining` 执行位掩码约束检索，分离返回 `matches` 与 `possible_with_unknown`，附带外部权重与 `condition_summary`。 |
| `direct_filter_requirements(catalog, form, ...)` | `prediloom.retrieval`（已导出至 `prediloom`） | 逐行直接条件过滤模式（与 `retrieve_candidates` 严格等价，适合无需位掩码检索的直接校验）。 |
| `suggest_requirement_questions(catalog, form=None, *, width=3, budget=1, method="beam", objective="pairs")` | `prediloom.retrieval`（已导出至 `prediloom`） | 在当前兼容子集上推荐最多 `budget` 道区分性基础或复合 OR 问句，辅助 Agent 表达需求，不强制唯一定位。 |

### 10. 外部动态属性权重（PL-04）

详细数据协议见 [动态属性权重数据协议](pl04/WEIGHT_PROTOCOL.md)：

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `AttributeWeight` / `make_weight(passed, failed, unknown=0, *, theory=None, scope=None, source=None, refs=())` | `prediloom.weights`（已导出至 `prediloom`） | 记录实际分母 `n`、已确认通过 `passed`、明确未通过 `failed`、`unknown`、权重 `weight` 与可行区间 `interval`；`n == 0` 时严格保持 `weight=None` 与 `interval=None`。 |
| `weight_from_observations(item_ids, values, ...)` | `prediloom.weights`（已导出至 `prediloom`） | 对外部逐样本观测（`True`/`False`/`None`）按 `item_ids` 去重后构造 `AttributeWeight`。 |
| `compose_three_valued(left, right, operator="and")` | `prediloom.weights`（已导出至 `prediloom`） | 强 Kleene 三值逻辑合并（`"and"` / `"or"`），用于在外部统计联合三值结果。 |
| `resolve_attribute_weights(external_weights, targets, ...)` | `prediloom.weights`（已导出至 `prediloom`） | 解析外部单属性与联合复合属性权重；复合属性仅读取外部真实联合记录，不假设独立性。 |
| `score_candidate(weights, targets, *, priorities=None)` | `prediloom.weights`（已导出至 `prediloom`） | 基于已知权重与人工需求优先级计算排序键，不将 `weight=None` 混同为 `0.0`，不改写理论二元真值。 |

### 11. 渐进披露与作用域句柄（PL-04）

| 接口 | 定义位置 | 说明与参数 |
|---|---|---|
| `ScopeBinding(scope_id, data_version="", metadata=...)` | `prediloom.disclosure`（已导出至 `prediloom`） | 绑定外部会话、来源或数据版本作用域，生成并校验句柄前缀。 |
| `ProgressiveRequirementView` / `DisclosureSession` | `prediloom.disclosure`（已导出至 `prediloom`） | 提供 `query(form, mode="progressive" \| "full")`、`open_session(form)` 与 `expand(handle, ..., include_evidence=False)`；确保渐进展开选项与完整输出逐字段一致，按需查询外部依据与目录说明，拒绝跨作用域/跨版本及被排除候选的句柄。 |

---

## 三、领域适配器与非二元定位接口（与核心算法显式分离）

当任务不属于“闭集已知矩阵下的单目标反向定位”时，应直接调用以下专职接口，而非强行套用 `prediloom.search`：

- **已知任务条件下的完整能力检索**：`pl02.domain.filter_capabilities(rows, required, excluded)`（及 `pl03.planning.direct_filter(catalog)`）。返回全部确定匹配 `matches` 与含未知属性 `possible_with_unknown`，不消耗问题预算，不丢弃多解。
- **有执行成本的实测覆盖规划（PL-03 C）**：`pl03.planning.select(actions, goals, budget, weights, *, method, paid=())`、`coverage_plan(...)`、`coverage(...)`。用于组合多类测量以覆盖公开证据目标，支持 `independent` / `greedy` / `joint` / `adaptive` 比较，未获证据（`None`）不作为物理排他依据。
- **PL-03 有限三帧签名适配器（PL-03 B）**：`pl03.planning.identify(budget, width, method, read)`，将 `prediloom.model.Matrix` 与 `pl02.joint.guarded_design` 应用于 3 帧像素相等划分的 5 类签名。
- **PL-01 能力敏感性审计**：`prediloom.domain.sensitivity(path)`，对 `data/pl01/visureach_capabilities.json` 执行条件支持敏感性分析，保留未解析行于数值统计之外。
