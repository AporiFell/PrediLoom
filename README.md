# PrediLoom · PL-01

在有限题数和交互轮次内，使用真假回答定位有限候选集中的未知目标。给定候选属性矩阵，每题可问一个基础谓词或至多三个谓词的正向 OR。研究对象是整组题的联合分区、额外表达能力的收益及三种成本的交换关系。

主体假设候选属性完整、目标在集合内且回答正确。能力检索在任务条件和候选属性均已知时可直接过滤。部分属性、候选先验、能力成功率与回答错误分别建模。

## 复现

使用 Python 3.12。算法、实验和测试只用标准库。绘图使用 `requirements-plot.txt` 指定的 Matplotlib。如需安装绘图依赖，可在虚拟环境执行 `python3 -m pip install -r requirements-plot.txt`。

```sh
./reproduce.sh /tmp/pl01-reproduction
```

不给目录时写入 `results/`。待比较的确定性 JSON/CSV 可以逐字节核对。 `timings.csv` 记录本机墙钟时间，跨运行会波动。输入 JSON 支持 `names`、`rows`、可选 `ids` 和 `prior`，见 `prediloom.model.Matrix.read`。问题配置中的列号从零开始。下例在已知矩阵上设计一组问题并处理一个回答。

```python
from prediloom.model import Matrix, indices, remaining
from prediloom.search import design

matrix = Matrix(["A", "B"], [[0, 0], [1, 0], [0, 1]])
batch = design(matrix, matrix.questions(3), 1)
answer = 1  # Comes from the external oracle.
candidates = [matrix.ids[i] for i in indices(remaining(matrix.all, batch.questions, [answer]))]
```

## 结果与报告

- [综合结论](PL01_REPORT.md) · [数学模型](FORMULATION.md) · [相关研究](RELATED_WORK.md)
- [谓词表达](PREDICATE_DESIGN_REPORT.md) · [联合优化](JOINT_OPTIMIZATION_REPORT.md) · [查询预算](QUERY_BUDGET_REPORT.md)
- [分批交互](ADAPTIVITY_REPORT.md) · [不确定性](UNCERTAINTY_REPORT.md) · [领域适用性](DOMAIN_APPLICABILITY_REPORT.md)

`results/panels.json` 记录生成配置和全题池上限，`exact.json` 记录穷举证书，`primary.json` 记录各臂、面板、题数和随机重复的原始结果。`equal_cost.json`、`adaptive.json`、`objectives.json`、`uncertainty.json` 保存扩展对照。预算曲线、阈值表和图也在 `results/`。领域标注位于 `data/visureach_capabilities.json`，敏感性输出为 `results/domain_sensitivity.json`。

## PL-02 · 查询成本与约束消歧

[PL-02 综合报告](PL02_REPORT.md) 汇总保底联合优化、查询成本、部分属性传播、自适应预算及阶段十八域审计。运行 `./reproduce_pl02.sh /tmp/pl02-check` 复现。历史 PL-01 结果位于 `results/`，PL-02 产物位于 `results/pl02/`。
