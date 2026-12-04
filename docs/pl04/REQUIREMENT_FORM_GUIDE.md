# 结构化需求表使用说明

本文档说明如何使用 `prediloom.retrieval` 与 `prediloom.disclosure` 进行多解能力需求检索与渐进披露。完整可运行代码见 [examples/requirement_retrieval.py](../../examples/requirement_retrieval.py)。

## 1. 定义能力目录（`CapabilityCatalog`）

```python
from prediloom import CapabilityCatalog, CapabilityProfile

catalog = CapabilityCatalog.from_profiles(
    ("schema_check", "ocr_text", "table_parse", "batch_mode", "async_queue"),
    (
        CapabilityProfile("csv_tool", frozenset({"schema_check", "table_parse", "batch_mode"})),
        CapabilityProfile("ocr_tool", frozenset({"ocr_text", "table_parse", "async_queue"})),
        CapabilityProfile(
            "legacy_ocr",
            frozenset({"ocr_text"}),
            unknown_attributes=frozenset({"table_parse"}),  # 理论上尚未确认的属性
        ),
    ),
)
```

也可直接用 `CapabilityCatalog.from_matrix(matrix)` 包装现有的 `prediloom.Matrix`。

## 2. 填写结构化需求表（`RequirementForm`）

每个 `RequirementClause` 支持：
- `terms`：1 至 3 个不重复的基础属性名（复合 OR 最多两个 OR）。
- `operator`：`"any"`（析取 OR，默认）或 `"all"`（合取 AND）。
- `answer`：
  - `"yes"`：肯定需求（要求子句为真）。
  - `"no"`：**需求否定**（要求子句为假；如 `("A", "B"), "any", "no"` 表示两者均不可具备）。
  - `"unknown"`：**未知**（不施加过滤约束，计入 `unknown_answers`）。
  - `"not_needed"`：**不需要**（不施加过滤约束，计入 `not_needed_answers`）。

`RequirementForm` 还可设置：
- `excluded`：**能力排除**列表（全局要求具备任一被排除属性的候选退出匹配）。
- `weights_for`：请求附加实测权重的属性键（支持基础属性或外部提供的联合复合键）。
- `priorities`：可选需求效用权重映射（键必须出现在 `weights_for` 中）。

支持 JSON 格式输入（兼容 CR-06 `example-requirements.json`）：

```python
form = RequirementForm.from_dict(
    {
        "questions": [
            {"terms": ["ocr_text", "schema_check"], "operator": "any", "answer": "yes"},
            {"terms": ["table_parse"], "answer": "unknown"},
            {"terms": ["batch_mode"], "answer": "no"},
        ],
        "excluded": ["async_queue"],
        "weights_for": ["schema_check"],
        "priorities": {"schema_check": 2.0},
    },
    valid_attributes=catalog.names,
)
```

## 3. 执行检索与问题建议

```python
from prediloom import direct_filter_requirements, retrieve_candidates, suggest_requirement_questions

# 可选：在候选较多时先生成 1–2 个区分问题辅助表达需求（不要求唯一定位）
questions = suggest_requirement_questions(catalog, form, width=3, budget=2)

# 位掩码约束检索 vs 直接过滤模式（两者语义完全等价）
res = retrieve_candidates(catalog, form, sort_by_priority=True)
direct = direct_filter_requirements(catalog, form, sort_by_priority=True)
assert res.matches == direct.matches
```

返回值 `RetrievalResult` 将确定兼容的 `matches` 与含理论未知属性的 `possible_with_unknown` 分开返回，并附带 `condition_summary`。对于含未知属性的候选，系统通过约束传播与 `prediloom.uncertainty.worlds` 联合核验可满足性（例如同一未知属性同时被要求 `yes` 与 `no`/`excluded` 时不会保留空解候选）。

## 4. 渐进披露与完整输出切换

```python
from prediloom import ProgressiveRequirementView, ScopeBinding

view = ProgressiveRequirementView(
    catalog,
    ScopeBinding(scope_id="session-01", data_version="v1"),
    external_weights=external_weights,
    reference_catalog=reference_catalog,
    evidence_resolver=evidence_resolver,
)

# 渐进模式：先拿摘要和作用域句柄
compact, session = view.open_session(form)
detail = session.expand(compact["compatible"][0]["details"])
with_audit = session.expand(compact["compatible"][0]["details"], include_evidence=True)

# 完整模式：一次获取全量结果（detail 与 full["options"][0] 完全相等）
full = view.query(form, mode="full")
```

句柄自动绑定 `scope_id`、`data_version` 与当前查询的兼容候选集合；跨作用域、跨版本或已被排除候选的句柄会立即抛出 `ValueError`。
