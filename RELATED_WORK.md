# 相关研究与创新边界

## 最接近的数学模型

**Test Cover / Test Set。** 把每道题视为候选集上的一个测试集。目标是分开所有可区分候选对时，每个测试覆盖其两侧的无序对，恰好化为这些对上的 Set Cover。固定题数并最大化分开候选对时是 Maximum Coverage。此等价关系直接由题的真假边界推出，不依赖 OR 的构造方法。de Bontridder 等的 *Approximation algorithms for the test cover problem*（Mathematical Programming 98, 477–491, 2003）是经典入口，Nemhauser、Wolsey 和 Fisher（1978）的单调次模最大化对应候选对覆盖的贪心分析。本轮无法从云网络取得这两篇原文。报告采用上述直接归约，不把通用结论扩展到硬短路成本或未知值。[Test Cover 书目检索](https://dblp.org/search?q=Approximation%20algorithms%20for%20the%20test%20cover%20problem) · [次模最大化论文](https://doi.org/10.1007/BF01588971)

**Binary Identification / Generalized Binary Search。** 可将读行当作假设，题作为假设的二元划分。在均匀后验且每次只问一题时，覆盖贪心等价于尽量平衡真假两侧。这是 S5 与经典广义二分搜索的交点。Nowak 的 *The Geometry of Generalized Binary Search*（IEEE TIT, 2011）研究查询空间结构与贪心搜索条件，原文下载受当前网络限制。本轮阅读了 Tosh 和 Dasgupta 的 *Diameter-Based Active Learning*（ICML 2017）正文。该文用版本空间的假设对距离推进主动学习，我们在已知有限矩阵使用无权候选对，度量对象及最优性要求不同。[Nowak 书目检索](https://ieeexplore.ieee.org/search/searchresult.jsp?queryText=The%20Geometry%20of%20Generalized%20Binary%20Search) · [Tosh 和 Dasgupta 正文](https://github.com/mlresearch/v70/blob/gh-pages/tosh17a/tosh17a.pdf)

## 查询模式与近邻问题

- **固定和分批查询设计。** 预先确定整组查询对应 non-adaptive design。批次内固定、批次间重选对应 batch-adaptive design。查阅了 Perchet 等 *Batched Bandit Problems* 的 PMLR 扩展摘要和 Coja-Oghlan 等两阶段设计正文。前者展示了限制反馈批次的独立价值，目标是 bandit regret。后者在稀疏感染模型将首批结果用于第二批。这些文献的误差、成本及模型假设与有限固定属性矩阵不同。[Perchet 等](https://github.com/mlresearch/v40/blob/gh-pages/Perchet15.pdf) · [Coja-Oghlan 等](https://github.com/mlresearch/v125/blob/gh-pages/coja-oghlan20a/coja-oghlan20a.pdf)
- **Group Testing。** Coja-Oghlan 等 *Optimal Group Testing*（COLT 2020）让每个测试池对多个个体求 OR，目标是恢复一个稀疏未知个体集合。PrediLoom 是对同一未知对象的预定义属性求 OR，并由候选矩阵限制可实现的属性向量。如果列是任意被测位置且候选涵盖所有可能的稀疏向量，则存在形式对应。常见池测试的测试尺寸和稀疏渐近结论不适用于当前三项上限的有限题池。[正文 §1、§2.5](https://github.com/mlresearch/v125/blob/gh-pages/coja-oghlan20a/coja-oghlan20a.pdf)
- **多命中目标的预算检索。** 阅读了 Jiang 等 *Efficient Nonmyopic Active Search*（ICML 2017）正文。其任务是用付费标签发现尽可能多的目标类成员，属于和闭集单目标定位不同的效用问题。能力检索可有多项合法输出，不能用唯一率代替其效用。[Jiang 等](https://github.com/mlresearch/v70/blob/gh-pages/jiang17d/jiang17d.pdf)

联合分区、最大覆盖贪心、穷举、束搜索和贝叶斯更新都已有成熟用法。本轮的贡献是可复现地将正向有限宽度 OR、逐项短路缓存、反馈轮次和词表属性结构放在同一实验协议下比较。限制表达的精确等求值前沿、真实分布上的批次设计和带相关误差的最低成本策略仍可继续研究，当前结果不提出通用近似界或数学创新主张。
