# 适用领域与 VisuReach 参考审计

PL-01 的收益来自闭集内目标身份未知且答案可获得。能力检索常用的是另一种接口：把已知任务约束直接应用在候选能力表上，返回所有兼容能力。若某项属性需要原图、匹配、拟合或人工观测，查询成本应取实际请求、测量及失败成本。共享帧与根证据也使多个表项相关。

## 读到的实现

- VisuReach 稳定仓库提交 `7391c4a` 的 D1–D6 是可重叠提名。D1 使用配准后时间中值的局部残差，D2 是已配准两帧差异足迹，D3 测局部区域到图像边缘的距离，D4 记录图像视角位移，D5 记录缺口或未配准变化，D6 给时间覆盖锚。目录保留原帧、PTS、支持关系和适用范围。[提名实现](https://github.com/AporiFell/dsh-visureach/blob/7391c4a888210a067b1d7c31629ce52021090fb4/video_observer_offline060/vendor/P2_24/if16_research/nominate.py#L107-L218)
- R0 型局部点对与 R4 型参照可分别从 `local_observation.pair` 的输出审计。互匹配描述子形成坐标对。区域外匹配经留出验证估计仿射变换，只有覆盖和局部点满足各自条件时才报告局部像素残差或目标投影误差。两行可能来自同一调用，代号这里表示输出族。IF09 `s2` 以背景参照、匹配和稳定平台给出局部相对位移。归档中的 R3 代号存在复用，本轮无法建立该代号与所指运动一致性点组的确切映射，将其单独标为未知。[点对与参照实现](https://github.com/AporiFell/dsh-visureach/blob/7391c4a888210a067b1d7c31629ce52021090fb4/video_observer_offline060/python/local_observation.py#L35-L101) · [相对位移实现](https://github.com/AporiFell/dsh-visureach/blob/7391c4a888210a067b1d7c31629ce52021090fb4/video_observer_offline060/vendor/P2_24/if09_research/subjects.py#L95-L168)
- E 型关系波形计算独立观测端点的离散投影签名变化，并标记未观测间隔。其支持范围是图像关系，物理接触和对象同一性还需要证据。EvidenWeft 提交 `bd0d87e` 的 DACF 区间发现输出左右锚点、区间和连续性状态，请求精确源样本有独立路径。[关系波形](https://github.com/AporiFell/dsh-visureach/blob/7391c4a888210a067b1d7c31629ce52021090fb4/video_observer_offline060/vendor/P2_24/p223_research/timeline.py#L13-L63) · [DACF 区间发现](https://github.com/AporiFell/EvidenWeft/blob/bd0d87e690c74146d36305685f39e9794d88158e/dacf_round2/regions.py#L96-L186)
- 用归档索引的 SHA-256 验证后，阅读了源码快照中 `research/bwi01/stage10/adaptive_host.mjs` 和归档报告中的 `algorithm/research/stage12/AMR_DOMAIN_REPORT.md`。阶段十二记录了根时间细化、两层空间细化和空间内时间细化，细化和原图交付分开。AMR 标记的是按需改变测量范围的能力。此次没有在宿主上执行 VisuReach、AMR 或视频实验。[源码归档](https://github.com/AporiFell/EvidenWeft-Archive/releases/tag/research-source-2026-12-01) · [报告归档](https://github.com/AporiFell/EvidenWeft-Archive/releases/tag/records-2026-11-30)

## 标注敏感性

矩阵逐行记录依据，共 12 个已审计输出和 1 个未解析的 R3 标识。每列对应一个可审核的直接能力。1 表示代码所定义的直接输出，0 表示该行输出范围未包含此证据，C 表示可在代码的适用条件下提供，空值表示无法标注。0 和 C 均限定在行的输出范围，例如有时间锚不等于能测量运动。三种情形各用三问并独立控制表达式宽度。未解析行保留在矩阵里，并从数值敏感性中排除。

| 定义 | 全题池上限 | 单项签名 | 最多二项签名 | 最多三项签名 | 三项唯一率 |
|---|---:|---:|---:|---:|---:|
| 条件支持暂不计为可用 | 5 | 4 | 5 | 5 | 25.0% |
| 允许条件支持 | 8 | 5 | 6 | 5 | 8.3% |
| 允许条件支持且聚合 D6 所有覆盖锚 | 7 | 5 | 6 | 7 | 41.7% |

允许更多项时的签名数下降对应候选对目标与签名数目标不同。例如中间一行，最多三项的期望剩余 2.83，低于最多二项的 3.00，却把可唯一定位比例从 25.0% 降到 8.3%。D1/D2 等重复行在这些谓词下无法拆开。小矩阵适合检查证据标签和表达敏感性，尚不能估计真实视频成功率或证明将检索器接入 VisuReach 的收益。[可追溯标注](data/visureach_capabilities.json) · [敏感性结果](results/domain_sensitivity.json)
