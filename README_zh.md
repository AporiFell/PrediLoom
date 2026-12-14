# PrediLoom

<img align="right" src="assets/brand/logo.svg" width="104" alt="PrediLoom 标识" />

**在有限查询预算下定位目标。**

[![许可证](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12%2B-3776AB)](#快速开始与最小可运行示例)

[English](README.md) · [快速开始](#快速开始与最小可运行示例) · [研究状态](RESEARCH_STATUS.md) · [接口清单](docs/INTERFACES.md)

【建立这个仓库的目的只是放用在VisuReach上的算法，这种算法在很早之前就被玩烂了（SAT求解器、贪心算法）】

在有限题数和交互轮次内，使用真假回答定位有限闭集候选中的未知目标。给定候选属性矩阵，每题可问一个基础谓词或至多三个谓词的正向 OR；同时独立提供未知属性补全与规则传播、回答噪声后验推断、查询成本评价，以及面向能力筛选与实测覆盖的领域适配器。

阶段研究汇总、适用边界与冻结状态见 [RESEARCH_STATUS.md](RESEARCH_STATUS.md)，完整分层接口清单见 [接口清单](docs/INTERFACES.md)。

## 工作原理

```mermaid
flowchart LR
    M[候选属性矩阵] --> D[设计谓词问题组]
    D --> A[收集二元回答]
    A --> U[更新候选集或后验分布]
    U --> Q{是否还有查询预算?}
    Q -->|是| D
    Q -->|否| R[返回剩余候选]
```

- **问题组设计：** 支持单谓词和复合谓词，以及贪心、联合与穷举搜索。
- **预算感知定位：** 考虑交互轮次、自适应规划与查询路径成本。
- **不确定性处理：** 未知属性、严格规则传播及带回答噪声的后验更新。
- **领域适配：** 在适用条件成立时提供能力筛选与离线视觉证据测量。

## 快速开始与最小可运行示例

使用 Python 3.12+（已在 Python 3.14.5 验证）。核心算法、合成实验、最小示例与单元测试**仅使用 Python 标准库**。

运行最小有限对象反向定位示例（涵盖矩阵构建、单谓词 vs 复合 OR、贪心 vs 联合/保底优化、区分度分析、回答更新、成本评价、多轮定位及未知属性规则传播）：

```sh
git clone https://github.com/AporiFell/PrediLoom.git
cd PrediLoom
python examples/minimal_identification.py
```

在已知矩阵上直接调用核心接口的最简代码片段：

```python
from prediloom import Matrix, design, indices, remaining

matrix = Matrix(["A", "B"], [[0, 0], [1, 0], [0, 1]], ids=["obj0", "obj1", "obj2"])
batch = design(matrix, matrix.questions(3), 1, method="beam")
answer = 1  # 来自外部真假问答。
candidates = [matrix.ids[i] for i in indices(remaining(matrix.all, batch.questions, [answer]))]
```

运行全部单元测试（25 项）：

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
- **不适用**：任务条件已知的多解能力检索（应直接调用 `pl02.domain.filter_capabilities`）、已缓存同作用域结果查询（直接回读 `evidence_routes`）、开放集或物理对象身份认证、高密度饱和矩阵与不可区分重复行。详情见 [RESEARCH_STATUS.md](RESEARCH_STATUS.md) 与 [适用边界报告](docs/pl03/APPLICABILITY_BOUNDARY_REPORT.md)。

## 仓库分层与目录结构

- **核心算法（纯标准库，可独立复用）**：`prediloom/`（矩阵建模、单/复合谓词生成、贪心/联合/穷举搜索、多轮查询、不确定性与后验更新、路径成本）及 `pl02/` 导出的算法原语（保底联合搜索、成本计价器、规则传播规划、自适应预算执行）。
- **实验脚本与合成数据**：`prediloom/{data,experiment,summarize}.py`、`pl02/reproduce.py`、`scripts/reproduce_pl01.sh`、`scripts/reproduce_pl02.sh`。
- **领域适配器与离线视觉测量**：`prediloom/domain.py`、`pl02/{domain,vision}.py`、`pl02/register.mjs`、`pl03/{protocol,planning,measurement,run}.py`、`pl03/routes.mjs`、`scripts/reproduce_pl03.sh`。
- **历史冻结产物与评价锁**：`config/`、`data/`、`results/`、`docs/pl01..03/`（含 SHA-256 校验，禁止修改历史分数）。

```text
PrediLoom/
├── prediloom/                  # 核心二元定位实现（model、search、uncertainty）与 PL-01 实验脚本
├── pl02/                       # PL-02 扩展算法原语（joint、cost、constraints、budget、domain）与离线视觉测量
├── pl03/                       # PL-03 Stage 18 领域适配器、覆盖规划（planning、protocol）与实测脚本
├── examples/                   # 最小可运行反向定位示例（minimal_identification.py）
├── tests/                      # 单元测试（test_prediloom.py、test_pl02.py、test_pl03.py、test_api_and_example.py）
├── scripts/                    # 复现脚本（reproduce_pl01.sh、reproduce_pl02.sh、reproduce_pl03.sh）
├── requirements/               # 可选绘图（plot.txt）与离线视觉测量依赖（pl02-vision.txt）
├── config/                     # 评价锁与冻结基线校验（PL02_EVALUATION_LOCK.json、PL03_EVALUATION_LOCK.json）
├── data/                       # 冻结领域能力标注（pl01/visureach_capabilities.json、pl02/visureach_stage18_pl02.json）
├── results/                    # 历史冻结实验产物与台账（pl01/、pl02/、pl03/）
├── docs/                       # 数学模型、接口清单、领域适用性与 PL-01/02/03 专题报告
└── RESEARCH_STATUS.md          # PL-01–PL-03 阶段冻结结论、适用边界与一致性核对
```

## 文档与历史结果

完整文档索引见 [文档目录](docs/README.md) 与 [接口清单](docs/INTERFACES.md)。

- **总览与基础**：[研究冻结状态](RESEARCH_STATUS.md) · [接口清单](docs/INTERFACES.md) · [数学模型](docs/overview/FORMULATION.md) · [相关研究](docs/overview/RELATED_WORK.md) · [领域适用性](docs/overview/DOMAIN_APPLICABILITY_REPORT.md)
- **PL-01 有限二元识别**：[综合结论](docs/pl01/PL01_REPORT.md) · [谓词表达](docs/pl01/PREDICATE_DESIGN_REPORT.md) · [联合优化](docs/pl01/JOINT_OPTIMIZATION_REPORT.md) · [查询预算](docs/pl01/QUERY_BUDGET_REPORT.md) · [分批交互](docs/pl01/ADAPTIVITY_REPORT.md) · [不确定性](docs/pl01/UNCERTAINTY_REPORT.md)（产物：`results/pl01/`）
- **PL-02 查询成本与约束消歧**：[PL-02 综合报告](docs/pl02/PL02_REPORT.md) · [联合优化复核](docs/pl02/JOINT_OPTIMIZATION_REVIEW.md) · [查询成本](docs/pl02/QUERY_COST_REPORT.md) · [共享计算](docs/pl02/SHARED_COMPUTATION_REPORT.md) · [约束传播](docs/pl02/CONSTRAINT_PROPAGATION_REPORT.md) · [自适应预算](docs/pl02/ADAPTIVE_BUDGET_REPORT.md)（评价锁：[PL02_EVALUATION_LOCK.json](config/PL02_EVALUATION_LOCK.json)，产物：`results/pl02/`）
- **PL-03 实际证据查询组合**：[PL-03 综合报告](docs/pl03/PL03_REPORT.md) · [实际证据查询形式化](docs/pl03/REAL_QUERY_FORMULATION.md) · [能力与成本](docs/pl03/CAPABILITY_AND_COST_REPORT.md) · [查询组合对照](docs/pl03/QUERY_COMBINATION_REPORT.md) · [适用边界](docs/pl03/APPLICABILITY_BOUNDARY_REPORT.md)（评价锁：[PL03_EVALUATION_LOCK.json](config/PL03_EVALUATION_LOCK.json)，产物：`results/pl03/`）

## 与 VisuReach 的关系

PrediLoom 可独立复用。CP04 集成研究系统组合了固定版本的 [VisuReach](https://github.com/AporiFell/dsh-visureach)、[EvidenWeft](https://github.com/AporiFell/EvidenWeft) 与 PrediLoom。[BM02 Preview 02](https://github.com/AporiFell/EvidenWeft-Archive/blob/e78cdabf09af45101ff4cc1f4b5b4337db8edf12/bm02/benchmark/BENCHMARK.md) 评测该完整系统，不能据此单独归因 PrediLoom 的贡献或宣称通用优势。

**复现边界：** BM02 除工具耗时外的耗时受网络波动及服务端、宿主等因素影响，仅供参考；工具耗时单独计量，但仍受负载与硬件影响。性能数据仅代表记录条件下的相对表现，不保证模型侧与硬件侧复现或跨环境排序一致。算法侧在输入、版本、依赖、配置及状态匹配的已记录确定性回归与固定请求重放范围内支持复跑验证，不保证跨环境逐位一致。[完整复现与解读说明](https://github.com/AporiFell/EvidenWeft-Archive/blob/main/REPRODUCIBILITY.md#中文)。

## 许可协议

本项目采用 [MIT License](LICENSE)。

[研究分支索引](https://github.com/AporiFell/EvidenWeft-Archive/blob/main/BRANCH_REGISTRY.md) · [品牌素材](assets/brand/)
