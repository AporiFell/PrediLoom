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

允许更多项时的签名数下降对应候选对目标与签名数目标不同。例如中间一行，最多三项的期望剩余 2.83，低于最多二项的 3.00，却把可唯一定位比例从 25.0% 降到 8.3%。D1/D2 等重复行在这些谓词下无法拆开。小矩阵适合检查证据标签和表达敏感性，尚不能估计真实视频成功率或证明将检索器接入 VisuReach 的收益。[可追溯标注](../../data/pl01/visureach_capabilities.json) · [敏感性结果](../../results/pl01/domain_sensitivity.json)

## PL-02 按查询问题选择接口

| 领域 | 适用接口 | 本轮依据 |
|---|---|---|
| A 已知属性，未知目标 | 固定或自适应二元识别 | 先核对重复行和容量上限。密集属性与紧计算上限常更适合单项。 |
| B 部分属性未知 | 兼容补全及可选规则传播 | 按候选世界传播；错误规则可能删去真实属性世界。 |
| C 已知任务，查全部能力 | 逐行直接能力过滤 | 连贯点组关系返回 R3、R4。加参考补偿条件只剩 R4。若同一行须交付原图且产生演化路线，结果为空。 |
| D 属性需要测量 | 以有效证据和采集成本为主 | 测量原图、配准或点组能否重用。新视频、ROI、PTS 或拟合须计成本。 |

过滤函数返回全部确定匹配和可能匹配。条件支持在合理条件下计 1，条件单列。成功率未标定，值为空。属性未知与 0 的匹配由接口区分。[PL-02 能力矩阵](../../data/pl02/visureach_stage18_pl02.json) · [过滤结果](../../results/pl02/filtering.json)

## 阶段十八名称与调用职责

最新可取得的能力目录来自分支 `4b600cc0aa31244098024da4d2c570424f2acfec`，含 45 个能力条目、39 个工具条目。两个阶段十九研究分支声明沿用冻结的阶段十八配置。能力归属从 EvidenWeft `6966b19` 和 VisuReach `b049a43` 实现独立核对。PL-01 的类比标签保留在原表，本轮映射限于阶段十八的明确用法。[能力目录](https://github.com/AporiFell/dsh-visureach/blob/4b600cc0aa31244098024da4d2c570424f2acfec/video_observer_offline060/capability_catalog.json) · [阶段十九使用说明](https://github.com/AporiFell/dsh-visureach/blob/b2b67c0a24263f37cc690bda3d4c479ade2ef77b/research/stage19/README.md)

| 名称 | 实际算法及输出 | 查询入口及边界 |
|---|---|---|
| R0 | CR-01 近时距两点测量。往返 LK 和静态中位平移约束后输出两点距离改变与坐标 | C/D 的 `evidence_routes/local_relation` 或 Figure 2 增补。与 R3/R4 使用独立点跟踪根，能共享源图 |
| R3 | CR-02 的 LK/SIFT 局部同动点组，输出图像平面组间关系 | C/D 同上。支持图像域共移、分离、接近等条件结果，物理身份超出该输出 |
| R4 | 同一连贯分组，加验证通过的全局或局部参照后输出补偿关系 | C/D 同上。参照不可用的图像平面行保留未解析标签 |
| E | CR-03 在共享准确 PTS 上接续 R3/R4 关系，用中间原始栅格作往返见证 | D 的 `evidence_routes/relation_evolution`，返回有序 PTS、状态、共同点数及根 |
| 原图与 AMR | 原图按合法 PTS 独立解码；AMR 在授权节点上细化时间/空间并产生测量引用 | `delivery_request` 各模式可用。额外启用 A2 后注册 `amr_query`、`amr_refine`；细化零自动附图 |

实际调用冻结 JS 的 `apply`，在无 DSH 的本地注册收集器中核对工具 schema。A/B/C/D 分别注册 22/28/32/34 个工具，D 同时启用 AMR。C 登记局部关系通道，D 另有演化通道。目录的静态/动态初始配置分别登记 32/8 个工具。注册核验覆盖入口，实际运用仍需合格源、证据绑定及条件内的测量。离线像素实跑范围见共享报告。[阶段十八算法](https://github.com/AporiFell/EvidenWeft/blob/6966b1980f04a566a1e9aa407c7de8a61a8b273a/research/stage18/candidate.py) · [阶段十八查询入口](https://github.com/AporiFell/dsh-visureach/blob/b049a43312c9ee799ba8263cfb1cd8ba1767e9db/video_observer_offline060/navigation_links.js) · [注册结果](../../results/pl02/registration.json) · [实测](../pl02/SHARED_COMPUTATION_REPORT.md)
