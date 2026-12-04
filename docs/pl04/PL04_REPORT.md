# PL-04 结构化需求检索、动态属性权重与渐进披露

本阶段在 PrediLoom 冻结基点 `09860d6ee29a8f5f6dc4f756525ac0362fdf1829` 上完成工程迁移与接口整理，研究来源为 EvidenWeft CR-06（`234b4a41b5d0e747ccb75aad2208a19b52e47cc0`）与 CR-07（`c92da96facd76a4f8a5f84da3b3780960e2957f2`），不新增视觉算法研究，不引入外部视觉运行时依赖。

---

## 一、定位更新：两种独立使用模式

PL-04 将 PrediLoom 明确划分为两条互不混淆的纯标准库能力路径：

| 维度 | 原始模式：有限二元反向定位（PL-01 / PL-02） | 新增模式：结构化需求检索（PL-04） |
|---|---|---|
| **目标** | 在有限闭集候选矩阵中通过最少题数/轮次缩小并定位未知单目标 | 在候选能力较多时，通过基础或复合谓词帮助 Agent 表达需求并返回**全部兼容候选** |
| **核心接口** | `Matrix`, `design`, `guarded_design`, `adaptive`, `remaining`, `exact` | `CapabilityCatalog`, `RequirementForm`, `retrieve_candidates`, `direct_filter_requirements`, `suggest_requirement_questions`, `ProgressiveRequirementView` |
| **是否要求唯一定位** | 以提升签名数、降低期望剩余或唯一定位为评价目标 | **不要求唯一定位**，保留全部兼容能力并由 Agent 自主决策 |
| **未知与未测处理** | 严格回答用 `0/1`，部分属性用 `worlds`/`feasible`，噪声用 `posterior` | 需求子句原生区分 `yes` / `no` / `unknown` / `not_needed` 与 `excluded`；外部权重以 `n=0 -> weight=None` 区分未测 |

---

## 二、复用与迁移的三个核心模块

1. **[prediloom/weights.py](../../prediloom/weights.py)**（迁移自 CR-06 `analysis.py` 计数与强 Kleene 逻辑 + CR-07 外部权重应用边界）：
   - 接受外部系统提供的实测计数（`pass` / `fail` / `unknown` / `n`）、权重与可行区间、理论二元真值 `theory`、作用域 `scope`、来源 `source` 与引用 `refs`。
   - **空分母不置零**：`n == 0` 时 `weight` 与 `interval` 严格为 `None`。
   - **复合属性重实测**：复合键（如 `A_AND_B`、`A_OR_B`）仅采纳外部提供的实际联合数据，不以边缘权重乘积代替联合测量。
   - **理论与实测分离**：权重仅用于摘要描述和 `score_candidate` 排序参考，不改写理论属性真假。
2. **[prediloom/retrieval.py](../../prediloom/retrieval.py)**（迁移自 CR-06 `requirement.py` 与 `form_cli.py`）：
   - 支持基础二元属性、最多两个 OR（1–3 项 `"any"`）及 `"all"` 复合条款、`yes` / `no` / `unknown` / `not_needed`、显式能力排除 `excluded` 与可选需求优先级 `priorities`。
   - 明确区分**需求否定**（子句 `answer="no"`）、**能力排除**（全局 `excluded`）、**未知**（`unknown`）与**不需要**（`not_needed`）。
   - 同时保留基于 `Matrix` / `Question` / `remaining` 的位掩码约束检索（`retrieve_candidates`）、逐行直接过滤（`direct_filter_requirements`）以及交互式候选问题建议（`suggest_requirement_questions`）；含理论未知属性时复用 `prediloom.uncertainty.worlds` 与约束单位传播执行联合可满足性校验，避免保留不存在任何合法二元补全的候选。
3. **[prediloom/disclosure.py](../../prediloom/disclosure.py)**（迁移自 CR-07 `disclosure.py` `RequirementView`）：
   - 提供 `progressive`（兼容候选摘要 + 简短权重 + 作用域句柄）与 `full`（完整选项）双模式，不强制所有调用走渐进披露。
   - 句柄格式由 `ScopeBinding`（`scope_id` 与可选 `data_version`）和候选 ID 共同约束；`expand(handle)` 严格拒绝畸形、跨作用域/跨版本及当前被排除的候选句柄。
   - `expand(..., include_evidence=False)` 与 `query(..., mode="full")["options"]` 逐字段一致；`include_evidence=True` 按需解析外部依据与目录说明。

---

## 三、验收与复核结果

### 1. CR-06 十二项固定需求对照复现
在独立适配器示例 [examples/cr06_cr07_adapter.py](../../examples/cr06_cr07_adapter.py) 与自动化测试 [tests/test_pl04_cr06_cr07_parity.py](../../tests/test_pl04_cr06_cr07_parity.py) 中复现 CR-06 的 12 个固定任务与 12 个动作配置：
- 12 项任务累计保留 **62** 次合格能力，逐任务与 CR-06 原收据完全一致。
- 位掩码检索 `retrieve_candidates`、逐行直接过滤 `direct_filter_requirements` 及单属性任务下的 PL-02 `filter_capabilities` 三者结果一致。
- 复合条款（如 `two_attributes` 的 `all` 与 `avoid_view_change` 的 `any`/`no`）拆解为等效单项约束时结果完全一致。
- `gap_uncertain`（`unknown`）、`irrelevant_gap`（`not_needed`）、`exclude_sparse`（`excluded`）与 `conflicting`（`[]`）行为均按语义准确分离。

### 2. CR-07 渐进披露复核
- 全部 62 次兼容候选均可通过会话句柄展开，且 `expand(..., include_evidence=False)` 与 `full["options"]` 完全相等。
- 12 项任务汇总（采用示例外部权重）：渐进初始摘要总计 **22,965** 字节，低于完整输出 **49,151** 字节，可按需只对关注候选触发详单与外部依据查询（参考 CR-07 原视频对照中亦观测到初始摘要 20,733 字节 vs 完整 32,586 字节）。
- 错误来源句柄（`"0"*64 + "@cr07/..."`）、版本不匹配句柄及已被排除候选句柄均抛出 `ValueError`。

### 3. 非视觉领域独立性验证
- 新增非视觉示例 [examples/requirement_retrieval.py](../../examples/requirement_retrieval.py)（文档与表格处理工具目录，无任何视频/图像术语或模块导入），并与 [tests/test_pl04_retrieval.py](../../tests/test_pl04_retrieval.py) 一并通过验证。
- 核心全部依赖 Python 3.12+ 标准库，不导入 EvidenWeft、VisuReach、OpenCV、NumPy 或 Pillow。

---

## 四、使用边界与限制

- **PrediLoom 不负责领域测量**：实测计数、分母去重与联合复合统计须由外部调用方提供；若外部未提供复合属性联合数据，PrediLoom 不会假设独立性并自行相乘。
- **空权重与优先级排序**：`n=0` 保持 `weight=None`；`priorities` 仅作为人工需求效用倍率用于可选排序，不代表概率，且不会隐藏未测项。
- **研究原型阶段定位**：本阶段仅迁移验证协议与纯标准库核心接口，未开展真实 Agent 对话质量或新视觉实验评测。
