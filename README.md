# PrediLoom

在有限题数和交互轮次内，使用真假回答定位有限闭集候选中的未知目标；同时提供独立的多解结构化需求检索、外部动态属性权重与渐进披露接口。给定候选属性矩阵，每题可问一个基础谓词或至多三个谓词的正向 OR（最多两个 OR）；同时独立提供未知属性补全与规则传播、回答噪声后验推断、查询成本评价，以及面向能力筛选与实测覆盖的领域适配器。

阶段研究汇总、适用边界与冻结状态见 [RESEARCH_STATUS.md](RESEARCH_STATUS.md)，完整分层接口清单见 [接口清单](docs/INTERFACES.md)。

## 两种独立核心模式

1. **有限预算二元反向定位（PL-01 / PL-02）**：在有限闭集候选矩阵中通过最少题数/轮次缩小并定位未知单目标（`Matrix`、`design`、`guarded_design`、`adaptive`、`remaining`）。
2. **结构化需求检索、动态权重与渐进披露（PL-04）**：在候选能力数量较多时，通过基础或复合谓词问题（支持肯定、否定、未知、不需要、显式排除与可选优先级）帮助 Agent 表达需求，保留并返回**全部兼容候选**，按需附带外部实测权重并支持作用域句柄渐进展开（`CapabilityCatalog`、`RequirementForm`、`retrieve_candidates`、`ProgressiveRequirementView`）。该模式**不要求唯一定位，不替 Agent 作最终决策**。

## 仓库分层与目录结构

- **核心算法（纯标准库，可独立复用）**：`prediloom/`（单目标二元定位 `model` / `search` / `uncertainty`，以及 PL-04 多解需求检索 `retrieval` / `weights` / `disclosure`）及 `pl02/` 导出的算法原语（保底联合搜索、成本计价器、规则传播规划、自适应预算执行）。
- **实验脚本与合成数据**：`prediloom/{data,experiment,summarize}.py`、`pl02/reproduce.py`、`scripts/reproduce_pl01.sh`、`scripts/reproduce_pl02.sh`。
- **领域适配器与离线视觉测量**：`prediloom/domain.py`、`pl02/{domain,vision}.py`、`pl02/register.mjs`、`pl03/{protocol,planning,measurement,run}.py`、`pl03/routes.mjs`、`scripts/reproduce_pl03.sh`，以及独立纯标准库适配器示例 `examples/cr06_cr07_adapter.py`。
- **历史冻结产物与评价锁**：`config/`、`data/`、`results/`、`docs/pl01..03/`（含 SHA-256 校验，禁止修改历史分数）。

```text
PrediLoom/
├── prediloom/                  # 核心二元定位（model、search、uncertainty）与 PL-04 检索/权重/披露（retrieval、weights、disclosure）
├── pl02/                       # PL-02 扩展算法原语（joint、cost、constraints、budget、domain）与离线视觉测量
├── pl03/                       # PL-03 Stage 18 领域适配器、覆盖规划（planning、protocol）与实测脚本
├── examples/                   # 最小可运行示例（minimal_identification.py、requirement_retrieval.py、cr06_cr07_adapter.py）
├── tests/                      # 单元测试（test_prediloom.py、test_pl02.py、test_pl03.py、test_api_and_example.py、test_pl04_*.py）
├── scripts/                    # 复现脚本（reproduce_pl01.sh、reproduce_pl02.sh、reproduce_pl03.sh）
├── requirements/               # 可选绘图（plot.txt）与离线视觉测量依赖（pl02-vision.txt）
├── config/                     # 评价锁与冻结基线校验（PL02_EVALUATION_LOCK.json、PL03_EVALUATION_LOCK.json）
├── data/                       # 冻结领域能力标注（pl01/visureach_capabilities.json、pl02/visureach_stage18_pl02.json）
├── results/                    # 历史冻结实验产物与台账（pl01/、pl02/、pl03/）
├── docs/                       # 数学模型、接口清单、领域适用性与 PL-01/02/03/04 专题报告
└── RESEARCH_STATUS.md          # PL-01–PL-04 研究状态、适用边界与一致性核对
```

## 快速开始与最小可运行示例

使用 Python 3.12+（已在 Python 3.14.5 验证）。全部核心算法、结构化需求检索、动态权重、渐进披露、合成实验、最小示例与单元测试**仅使用 Python 标准库**，不导入任何视觉或模型依赖。

1. 运行原始有限对象反向定位最小示例：

```sh
python examples/minimal_identification.py
```

2. 运行新增非视觉结构化需求检索、动态权重与渐进披露示例：

```sh
python examples/requirement_retrieval.py
```

3. 运行 CR-06 十二项需求与 CR-07 渐进披露独立适配复核示例：

```sh
python examples/cr06_cr07_adapter.py
```

在已知矩阵上直接调用单目标反向定位，或调用多解需求检索的最简代码片段：

```python
from prediloom import (
    CapabilityCatalog,
    Matrix,
    RequirementClause,
    RequirementForm,
    design,
    indices,
    remaining,
    retrieve_candidates,
)

# 1) 单目标二元反向定位
matrix = Matrix(["A", "B"], [[0, 0], [1, 0], [0, 1]], ids=["obj0", "obj1", "obj2"])
batch = design(matrix, matrix.questions(3), 1, method="beam")
candidates = [matrix.ids[i] for i in indices(remaining(matrix.all, batch.questions, [1]))]

# 2) 多解结构化需求检索（保留全部兼容候选）
catalog = CapabilityCatalog.from_profiles(["A", "B", "C"], {"tool1": ["A"], "tool2": ["A", "B"], "tool3": ["C"]})
form = RequirementForm(questions=(RequirementClause(("A", "B"), "any", "yes"),), excluded=("C",))
matches = retrieve_candidates(catalog, form).matches  # ("tool1", "tool2")
```

运行全部单元测试（37 项）：

```sh
python -m unittest discover -s tests -v
```

## 依赖与复现入口

- **仅核心算法与标准库实验 / 测试**：Python 3.12+ 标准库即可。
- **PL-01 预算曲线绘图（`prediloom.summarize`）**：需安装 `requirements/plot.txt`（`matplotlib==3.10.8`），例如 `python -m pip install -r requirements/plot.txt`。
- **PL-02 `--vision` 与 PL-03 离线视觉测量**：需 `requirements/pl02-vision.txt`（`numpy`、`opencv-python-headless`、`pillow`）、Node.js、FFmpeg/FFprobe 与 Git（脚本通过 `PL02_PYTHON` / `PL03_PYTHON` 指定解释器）。

| 阶段 | 复现命令（写入临时目录以免污染仓库） | 说明 |
|---|---|---|
| **PL-01** | `./scripts/reproduce_pl01.sh /tmp/pl01-reproduction` | 不传目录时写入 `results/pl01/`；完整运行含绘图需 Matplotlib。若仅核对敏感性/精确/不确定性，可直接调用 `python -m prediloom.domain --output ...` 等模块。 |
| **PL-02（标准库）** | `./scripts/reproduce_pl02.sh /tmp/pl02-check` | 核验 `PL02_EVALUATION_LOCK.json` 并运行 `joint`、`cost`、`constraints`、`budget` 与 `filtering`（也可直接运行 `python -m pl02.reproduce /tmp/pl02-check`）。 |
| **PL-02（离线视觉）** | `PL02_PYTHON=/path/to/python ./scripts/reproduce_pl02.sh /tmp/pl02-vision --vision` | 按锁导出冻结 Stage 18 仓库快照并执行受控视频测量与工具注册校验。 |
| **PL-03（离线实测）** | `PL03_PYTHON=/path/to/python ./scripts/reproduce_pl03.sh /tmp/pl03-check` | 核验 `PL03_EVALUATION_LOCK.json` 并运行 CR-01 受控视频证据覆盖与保存路由回读基准。 |

> 说明：Windows 环境下，若 `git fetch` 遇到 `schannel: SEC_E_UNTRUSTED_ROOT`，可使用 `git -c http.sslBackend=openssl`；输入 JSON 格式支持 `names`、`rows` 及可选 `ids`、`prior`（见 `Matrix.read`），列号从 0 开始。

## 适用边界摘要

- **适用**：闭集有限候选、属性与谓词定义明确、需要控制题数或交互轮次的二元定位；或属性部分未知但存在严格成立领域规则的场景。
- **不适用**：任务条件已知的多解能力检索（应直接调用 `prediloom.retrieval.retrieve_candidates` / `direct_filter_requirements` 或单属性旧接口 `pl02.domain.filter_capabilities`）、已缓存同作用域结果查询（直接回读 `evidence_routes`）、开放集或物理对象身份认证、高密度饱和矩阵与不可区分重复行。详情见 [RESEARCH_STATUS.md](RESEARCH_STATUS.md) 与 [适用边界报告](docs/pl03/APPLICABILITY_BOUNDARY_REPORT.md)。

## 文档与历史结果

完整文档索引见 [文档目录](docs/README.md) 与 [接口清单](docs/INTERFACES.md)。

- **总览与基础**：[研究冻结状态](RESEARCH_STATUS.md) · [接口清单](docs/INTERFACES.md) · [数学模型](docs/overview/FORMULATION.md) · [相关研究](docs/overview/RELATED_WORK.md) · [领域适用性](docs/overview/DOMAIN_APPLICABILITY_REPORT.md)
- **PL-01 有限二元识别**：[综合结论](docs/pl01/PL01_REPORT.md) · [谓词表达](docs/pl01/PREDICATE_DESIGN_REPORT.md) · [联合优化](docs/pl01/JOINT_OPTIMIZATION_REPORT.md) · [查询预算](docs/pl01/QUERY_BUDGET_REPORT.md) · [分批交互](docs/pl01/ADAPTIVITY_REPORT.md) · [不确定性](docs/pl01/UNCERTAINTY_REPORT.md)（产物：`results/pl01/`）
- **PL-02 查询成本与约束消歧**：[PL-02 综合报告](docs/pl02/PL02_REPORT.md) · [联合优化复核](docs/pl02/JOINT_OPTIMIZATION_REVIEW.md) · [查询成本](docs/pl02/QUERY_COST_REPORT.md) · [共享计算](docs/pl02/SHARED_COMPUTATION_REPORT.md) · [约束传播](docs/pl02/CONSTRAINT_PROPAGATION_REPORT.md) · [自适应预算](docs/pl02/ADAPTIVE_BUDGET_REPORT.md)（评价锁：[PL02_EVALUATION_LOCK.json](config/PL02_EVALUATION_LOCK.json)，产物：`results/pl02/`）
- **PL-03 实际证据查询组合**：[PL-03 综合报告](docs/pl03/PL03_REPORT.md) · [实际证据查询形式化](docs/pl03/REAL_QUERY_FORMULATION.md) · [能力与成本](docs/pl03/CAPABILITY_AND_COST_REPORT.md) · [查询组合对照](docs/pl03/QUERY_COMBINATION_REPORT.md) · [适用边界](docs/pl03/APPLICABILITY_BOUNDARY_REPORT.md)（评价锁：[PL03_EVALUATION_LOCK.json](config/PL03_EVALUATION_LOCK.json)，产物：`results/pl03/`）
- **PL-04 结构化需求检索、动态权重与渐进披露**：[PL-04 综合报告](docs/pl04/PL04_REPORT.md) · [结构化需求表使用说明](docs/pl04/REQUIREMENT_FORM_GUIDE.md) · [动态属性权重数据协议](docs/pl04/WEIGHT_PROTOCOL.md)

## 许可协议

本项目采用 [MIT License](LICENSE)。
