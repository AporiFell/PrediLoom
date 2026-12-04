# 动态属性权重数据协议

本文档定义外部系统向 `prediloom.weights`、`prediloom.retrieval` 与 `prediloom.disclosure` 提供实测属性数据的标准协议。

## 1. 职责边界

- **PrediLoom 不计算领域指标**：具体领域内的样本抽样、去重、条件判定与联合测量由外部系统完成。
- **不改写理论二元真值**：理论属性支持（`theory` / `CapabilityProfile.attributes`）与实测权重（`AttributeWeight`）各自独立保存。
- **空结果不默认零权重**：当某作用域内实际分母 `n == 0` 时，`weight` 与 `interval` 必须保持 `None`，禁止用 `0.0` 替代未测状态。
- **复合属性优先使用实际联合数据**：对诸如 `A_AND_B`、`A_OR_B` 的复合权重，只有外部提供了对应复合键的联合实测记录时才予返回，**绝不**假设属性彼此独立并用边缘权重相乘估算。

## 2. 单条权重记录字段

外部传入字典（可传给 `make_weight` / `coerce_weight` 或作为 `external_weights[ref][attr]`）支持以下字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `pass`（或 `passed`） | `int`（≥ 0） | 是 | 已确认通过的去重样本数 |
| `fail`（或 `failed`） | `int`（≥ 0） | 与 `n` 至少提供其一 | 明确未通过的样本数；若省略则按 `n - pass - unknown` 推算 |
| `unknown` | `int`（≥ 0，默认 0） | 否 | 未知/无法判定的样本数 |
| `n` | `int`（≥ 0） | 与 `fail` 至少提供其一 | 实际去重分母，须满足 `pass + fail + unknown == n` |
| `weight` | `float \| None` | 否（自动校验或计算） | 已确认通过率 `pass / n`；`n == 0` 时必须为 `None` |
| `interval` | `[float, float] \| None` | 否（自动校验或计算） | 可行权重区间 `[pass / n, (pass + unknown) / n]`；`n == 0` 时必须为 `None` |
| `theory` | `bool \| None` | 否 | 理论二元支持标记（不参与实测计数修改） |
| `scope` | `str \| dict \| None` | 否 | 外部作用域描述（如租户、分片、时间窗口或来源标识） |
| `source` | `str \| None` | 否 | 数据来源或台账版本标识 |
| `refs`（或 `context_roots`） | `list[str]` | 否 | 外部依据引用 ID，供 `expand(..., include_evidence=True)` 按需追查 |

## 3. 原始观测汇总与三值逻辑

若外部系统持有原始逐样本三值结果（`True`、`False`、`None`），可直接调用：

- `weight_from_observations(item_ids, values, ...)`: 按 `item_ids` 首次出现顺序去重后统计 `pass`/`fail`/`unknown`/`n` 并计算 `weight` 与 `interval`。
- `compose_three_valued(left, right, operator="and")`: 按强 Kleene 三值逻辑合并两项观测（`False AND None -> False`、`True OR None -> True`、其余含 `None` 为 `None`），用于在外部构造联合样本观察后再汇总 `AttributeWeight`。

## 4. 渐进摘要与完整输出中的权重形态

- **渐进摘要（`mode="progressive"`）**：仅暴露简短权重字段 `{"pass", "fail", "unknown", "n", "weight"}`，省略 `interval`、`scope`、`source` 与 `refs`。
- **完整输出 / 展开（`mode="full"` 或 `expand`）**：包含 `n`、`pass`、`fail`、`unknown`、`weight`、`interval`，以及可选的 `theory`、`scope`、`source`、`refs`。
