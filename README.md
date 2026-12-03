# PrediLoom

在有限题数和交互轮次内，使用真假回答定位有限候选集中的未知目标。给定候选属性矩阵，每题可问一个基础谓词或至多三个谓词的正向 OR。研究对象是整组题的联合分区、额外表达能力的收益及三种成本的交换关系。

主体假设候选属性完整、目标在集合内且回答正确。能力检索在任务条件和候选属性均已知时可直接过滤。部分属性、候选先验、能力成功率与回答错误分别建模。

## 仓库结构

```text
PrediLoom/
├── prediloom/                  # PL-01 核心实现（模型、搜索、不确定性、实验与汇总）
├── pl02/                       # PL-02 扩展实现（联合优化复核、查询成本、约束传播、自适应预算、离线测量）
├── tests/                      # 单元测试（test_prediloom.py、test_pl02.py）
├── scripts/                    # 复现脚本（reproduce_pl01.sh、reproduce_pl02.sh）
├── requirements/               # 可选绘图与离线视觉测量依赖
├── config/                     # 评价锁与冻结基线校验（PL02_EVALUATION_LOCK.json）
├── data/
│   ├── pl01/                   # PL-01 领域能力标注（visureach_capabilities.json）
│   └── pl02/                   # PL-02 阶段十八能力矩阵（visureach_stage18_pl02.json）
├── results/
│   ├── pl01/                   # PL-01 实验产物与图表
│   └── pl02/                   # PL-02 实验产物与测量台账
└── docs/
    ├── overview/               # 数学模型、相关研究、VisuReach 领域适用性审计
    ├── pl01/                   # PL-01 综合结果与专题报告
    └── pl02/                   # PL-02 综合结果与专题报告
```

## 复现

使用 Python 3.12+。算法、实验和测试只用标准库。绘图使用 `requirements/plot.txt` 指定的 Matplotlib。如需安装绘图依赖，可在虚拟环境执行 `python3 -m pip install -r requirements/plot.txt`。

```sh
./scripts/reproduce_pl01.sh /tmp/pl01-reproduction
```

不给目录时写入 `results/pl01/`。待比较的确定性 JSON/CSV 可以逐字节核对。`timings.csv` 记录本机墙钟时间，跨运行会波动。输入 JSON 支持 `names`、`rows`、可选 `ids` 和 `prior`，见 `prediloom.model.Matrix.read`。问题配置中的列号从零开始。下例在已知矩阵上设计一组问题并处理一个回答。

```python
from prediloom.model import Matrix, indices, remaining
from prediloom.search import design

matrix = Matrix(["A", "B"], [[0, 0], [1, 0], [0, 1]])
batch = design(matrix, matrix.questions(3), 1)
answer = 1  # Comes from the external oracle.
candidates = [matrix.ids[i] for i in indices(remaining(matrix.all, batch.questions, [answer]))]
```

## 结果与报告

完整文档索引见 [文档目录](docs/README.md)。

### 总览与理论基础

- [数学模型](docs/overview/FORMULATION.md) · [相关研究](docs/overview/RELATED_WORK.md) · [领域适用性](docs/overview/DOMAIN_APPLICABILITY_REPORT.md)

### PL-01 · 有限题数二元识别

- [综合结论](docs/pl01/PL01_REPORT.md) · [谓词表达](docs/pl01/PREDICATE_DESIGN_REPORT.md) · [联合优化](docs/pl01/JOINT_OPTIMIZATION_REPORT.md)
- [查询预算](docs/pl01/QUERY_BUDGET_REPORT.md) · [分批交互](docs/pl01/ADAPTIVITY_REPORT.md) · [不确定性](docs/pl01/UNCERTAINTY_REPORT.md)

`results/pl01/panels.json` 记录生成配置和全题池上限，`exact.json` 记录穷举证书，`primary.json` 记录各臂、面板、题数和随机重复的原始结果。`equal_cost.json`、`adaptive.json`、`objectives.json`、`uncertainty.json` 保存扩展对照。预算曲线、阈值表和图也在 `results/pl01/`。领域标注位于 `data/pl01/visureach_capabilities.json`，敏感性输出为 `results/pl01/domain_sensitivity.json`。

### PL-02 · 查询成本与约束消歧

- [PL-02 综合报告](docs/pl02/PL02_REPORT.md) · [联合优化复核](docs/pl02/JOINT_OPTIMIZATION_REVIEW.md) · [查询成本](docs/pl02/QUERY_COST_REPORT.md)
- [共享计算](docs/pl02/SHARED_COMPUTATION_REPORT.md) · [约束传播](docs/pl02/CONSTRAINT_PROPAGATION_REPORT.md) · [自适应预算](docs/pl02/ADAPTIVE_BUDGET_REPORT.md)

运行 `./scripts/reproduce_pl02.sh /tmp/pl02-check` 复现。历史 PL-01 结果位于 `results/pl01/`，PL-02 产物位于 `results/pl02/`，冻结配置与哈希锁位于 [评价锁](config/PL02_EVALUATION_LOCK.json)。

## PL-03 · 实际证据查询组合

[PL-03 综合报告](docs/pl03/PL03_REPORT.md) 区分能力筛选、有限二元识别和视觉证据覆盖。以固定版本的离线算法测量真实查询依赖和证据复用。逐项收据及策略结果在 `results/pl03/`，复现入口是 `scripts/reproduce_pl03.sh`。
