# PrediLoom 在视频观察系统中的位置与收益边界

第一阶段源码审计 · [PrediLoom 基线 94847b1](https://github.com/AporiFell/PrediLoom/tree/94847b1235caaeb28fa48026fdd9b9fa178d37fc)

**决策建议**　把 PrediLoom 保留为离线分析工具。当前产品观察链没有找到对它的调用。在历史合成收据上，即使预知十个动作的全部回答，也只能覆盖 30 项既定需求中的 14 项。三问贪心已达到这条边界。扩大搜索或要求 Agent 多问，无法从这些收据补齐其余 16 项。优先分清缺测、已测但不支持、同源证据和真正的新证据。

## 1. 先分清运行入口与历史适配

| 入口 | 实际依赖和产物 | 边界 |
|---|---|---|
| [PL-01 脚本](../../../../scripts/reproduce_pl01.sh#L4-L9) | `prediloom.experiment` 生成矩阵、精确证书和各策略记录，`domain` 用手工能力表做情形分析，`summarize` 产出汇总及图。见 `prediloom/experiment.py:42–102,153–182`、`domain.py:12–42` | 未解析的能力行单列。核心用标准库，绘图另需 Matplotlib。没有加载视频 |
| [PL-02 脚本](../../../../scripts/reproduce_pl02.sh#L11-L34) | 默认 `pl02.reproduce:9–16` 顺序执行联合设计、成本、约束、预算、过滤。可选 `--vision` 才取历史快照，执行注册检查及 `pl02.vision` | 四项研究读同一评价锁和早期数据。彼此无文件先后依赖。视觉分支读取历史版本，不依赖刚写出的合成结果 |
| [PL-03 脚本](../../../../scripts/reproduce_pl03.sh#L11-L27) | 三份历史快照 → `pl02/register.mjs` 采集模式和工具 → `pl03.run` 生成合成片、测量和策略记录 → `pl03/routes.mjs` 用保存收据查询旧处理器 | 注册结果独立写入。Python 本身读取目录 JSON 和本仓库能力矩阵。只有最后的路由检查需要前一步的 `evidence.json` |

[PL-02 锁](../../../../config/PL02_EVALUATION_LOCK.json) 的 `domain` 与 [PL-03 锁](../../../../config/PL03_EVALUATION_LOCK.json) 的 `source_commits` 都指向 [EvidenWeft Stage 18](https://github.com/AporiFell/EvidenWeft/tree/6966b1980f04a566a1e9aa407c7de8a61a8b273a)、[产品 Stage 18](https://github.com/AporiFell/dsh-visureach/tree/b049a43312c9ee799ba8263cfb1cd8ba1767e9db) 和[能力目录快照](https://github.com/AporiFell/dsh-visureach/tree/4b600cc0aa31244098024da4d2c570424f2acfec)。脚本按提交抓取并比对 `FETCH_HEAD`。PL-02 锁另列的 Stage 19 提交未参与上述三个抓取。

在产品 `88d7bfe`、EvidenWeft `f3330a0`、Archive `e4cacc2` 基线检索 Python、JS、MJS、TS、Shell、依赖清单及包定义，未找到 `prediloom` 或独立的 `pl01/02/03` 运行引用。PrediLoom 的脚本、Python、MJS 中也未发现 Archive 运行依赖。归档文献关联不形成在线计算边。

**同名工具的协议已变化。** 本次用 Node 直接调用当前产品的 [installNavigationLinks](https://github.com/AporiFell/dsh-visureach/blob/88d7bfed8f00f789d9249eb2f57b89075ee62c41/video_observer_offline060/navigation_links.js#L78-L90)，沿用 [历史路由脚本](../../../../pl03/routes.mjs#L8-L23) 的两个 Stage 18 开关，取得 12 个 `evidence_routes` 渠道。旧脚本要求的 `relation_evolution` 不在枚举中。旧脚本注入空 ledger 和自建 `relationEvidence`，当前处理器读取会话记录、按 `result_ref` 载入结果，并将 `relation_figure2` 等映射到 `computed`（同文件 133–206 行）。两者不能直接替换，也不能把旧计时当作当前工具时延。

## 2. 从候选空间到可验证证据

| 模块与源码 | 输入 → 输出 | 保有状态、成本与失效条件 |
|---|---|---|
| [Matrix](../../../../prediloom/model.py#L24-L105)、[design / exact / adaptive](../../../../prediloom/search.py#L50-L167) | 已知闭集二元矩阵、先验和题数 → OR 问题、答案分区、目标路径与代价 | 列位图与活动候选掩码。宽度 1–3，问题池至多为相应组合数之和。精确搜索枚举各大小的子集，贪心和束搜索只保留有限状态。有求值上限时保留提问顺序，因短路会改变成本 |
| [未知与噪声](../../../../prediloom/uncertainty.py#L12-L52)、[约束](../../../../pl02/constraints.py#L16-L64) | 部分属性、有效规则或噪声参数 → 可行补全、后验或未解 | 每行有 u 个未知位时，规则过滤前最多生成 2^u 个世界。未知回答不删候选，矛盾后验可为 None。硬规则失效可误删真值，不能把图像相似硬编码为身份 |
| [guarded_design](../../../../pl02/joint.py#L32-L45)、[forecast / execute](../../../../pl02/budget.py#L9-L69) | 活动集合、问题池、预算 → 贪心和束搜索中较优解、分支计划 | 每个预算点重跑两种搜索。按历史最好分区保底。后续分支依赖前一批回答，期望剩余不保证逐例成功 |
| [Meter](../../../../pl02/cost.py#L11-L81)、[能力过滤](../../../../pl02/domain.py#L8-L17) | 单目标行、根映射、失败集合与价格 → 调用、轮次、共享根及派生计数。已知任务约束直接过滤能力表 | 缓存按会话、批次或问题清空。失败也计费并可缓存为 None。价格是模拟单位。过滤保留全部确定匹配和待定项 |
| [PL-03 动作表](../../../../pl03/protocol.py#L36-L53)、[策略](../../../../pl03/planning.py#L18-L113) | B 用三对原始像素相等性区分五种取样签名。C 用目标集、动作和操作权重做覆盖选择 | C 的联合选择按声明增益、未付操作权重、动作数排序。自适应仅对明确成功项销账，却将所选动作声明的操作都记作已付。参考拟合、见证可能跳过，须另查实际计数 |

下图是 PL-03 离线测量的一次展开。三帧按先后记为 e、m、l。实线为计算或读写依赖，虚线为条件调用。策略先读已保存结果做回放，三问预算另开测量实例校对。批内执行在源码中仍按顺序进行。

```mermaid
flowchart TD
  Lock["锁定动作、目标、帧号与 ROI"] --> Case["合成片、源摘要、探测时基与 PTS"]
  Case --> RGB["整段 BGR 帧库"]
  RGB --> Eq["三对像素比较与帧摘要"]
  RGB --> Gray["整段灰度帧库"]
  Gray --> R0["R0 点对测量"]
  Gray --> Phase["相位平移"]
  Gray --> Tracks["帧特征与有向帧对跟踪"]
  Tracks --> Groups["连贯分组"]
  Tracks -.-> Ref["R4 活跃时拟合参照"]
  Phase -.-> Ref
  Groups --> R3["R3 关系"]
  Groups --> R4["R4 关系与参照状态"]
  Ref -.-> R4
  R3 --> Scope["两端支持点范围过滤"]
  R0 --> Scope
  R4 --> Scope
  Scope --> Witness["R3 在 em 与 ml 分别见证"]
  Gray --> Witness
  Witness --> Join["拼接并校验三处精确 PTS"]
  Eq --> Rows["每动作的状态、证据根与详情"]
  Phase --> Rows
  Scope --> Rows
  Ref -.-> Rows
  Join --> Rows
  Rows --> Bin["B 有限签名定位"]
  Rows --> Plan["C 按声明选择并读取结果"]
  Rows --> Routes["历史路由回读"]
  Lock --> Plan
  Plan --> Coverage["达成、缺失、证据单元与唯一源对"]
```

[Measurer](../../../../pl03/measurement.py#L30-L125) 每例固定源、时钟、ROI 和帧组，按操作名及跨度惰性缓存。相邻跨度可共享帧与特征，不能直接共享不同方向或不同端点的跟踪。R3/R4 复用同一跨度的轨迹和分组。R4 仅在足够运动支持下求参照。E 先取 R3，再筛选范围和见证，最后要求三处 PTS 一致（[127–218 行](../../../../pl03/measurement.py#L127-L218)）。光栅比较用整帧，局部支持受 ROI 限制。跨区域最多共享过滤前且不依赖 ROI 的结果，见证与拼接必须按各自区域计算。

若日后扩大缓存作用域，至少绑定源摘要、流与时基、有序 PTS、解码规格、算法与参数版本、必要的原生坐标范围及支路。帧特征还要保留方法和尺寸。当前短键仅在单实例有效。整段保留 F 帧的 BGR 与灰度，按 8 位紧密排列约需 `4 × F × W × H` 字节，尚未算特征与临时副本。长视频不能从短片结果推断内存可行性。

[coverage](../../../../pl03/planning.py#L133-L152) 分开计数目标与 PTS、算法根、源摘要与时基及 PTS 对。证据单元按目标和 PTS 去重只适用于这里的单片固定区域。多个算法根可以来自同一源对。测量达成、像素相同、证据已回读都不能代替原图交付、Agent 观察记录、Claim 验证或未采样时间的物理身份判断。

## 3. 性能预算及应停止投入的方向

### 已有历史计时

从 [PL-03 timing](../../../../results/pl03/timing.json) 及 [evidence](../../../../results/pl03/evidence.json) 复算。原条件为 8 个合成片、每片固定 10 个动作。时间先取片内 3 次中位，再取 8 片中位。调用数每片只计一次，跟踪和分组各自合并 em 与 ml。

| 每片十动作 | 解码次数合计 | 灰度 | 跟踪 | 分组 | 参考拟合 | 每片查询中位耗时 |
|---|---:|---:|---:|---:|---:|---:|
| 逐动作清应用缓存 | 80 | 56 | 48 | 48 | 4 | 1,105.610 ms |
| 片内共享 | 8 | 8 | 16 | 16 | 4 | 177.554 ms |
| 已建 JSON 索引的内存读取 | 0 | 0 | 0 | 0 | 0 | 0.000912 ms |

缓存文件首次载入另计约 0.070 ms。末行是 [read_cached](../../../../pl03/run.py#L23-L30) 的 Python 字典取值。旧 Node 渠道另记在 [route_timing](../../../../results/pl03/route_timing.json)。`query_total` 排除初始化探测、源摘要、策略搜索和 Agent 往返。`memo` 在外层计时内可调用内层，灰度、解码、跟踪等时间不能相加。冷与共享中位数相差约 928 ms，只能归于这个已实现的共享对照。

[PL-02 vision](../../../../results/pl02/vision.json) 另测两个单支路中位数之和与一次联合调用。按 [measure_case / run](../../../../pl02/vision.py#L56-L129) 保留 R3、R4 相同根和关系输出，三例分别从 9,095、10,620、648 ms 到 5,679、5,962、328 ms。其边界包含整次 `candidate.relations`，与 PL-03 单动作计时不能合并。

### 优化上限

以下上限分母不同，且共享同一批工作，不可相加。仅改 PrediLoom 代码对当前产品路径的直接可释放预算为零。

| 方向 | 在对应工作量上的上限 | 决策与风险 |
|---|---|---|
| 同源不同维度合并 | 上表冷起点最多去掉 72/80 次重复整段解码、48/56 次灰度、各 32/48 次跟踪和分组。共享条件已兑现这部分，同键重复参考拟合可再省 0 次 | 若应用到其他模块，先核实有多少真正相同的根。保留每支路的范围、失败与结果，不能把共享算成新增证据 |
| 完全命中已保存结果 | 相对共享状态，全部命中才能免除 8 次解码和至多约 177.554 ms 的中位查询工作。对首次请求或新取样可省 0 次必需测量 | 读缓存仍需校验和加载。单独优化字典读取的中位上限不足 1 微秒 |
| 复用单帧哈希 | 三对光栅各算两个 SHA，固定三帧时每片可把摘要计算从 6 次减至 3 次。整帧相等比较仍保留 | 只影响摘要分量，不能省解码或替换逐像素判定。优先级低 |
| 固定计划并行 | 共享前置已完成且两支独立、各耗时 x 与 y 时，至多缩短 `min(x, y)`。两支等长最多省其串行段一半 | e/m/l 两段见证后才可拼接。自适应反馈不可提前。当前缓存和随机状态可变，未验证并发确定性及峰值内存 |
| 预算前缀复用 | 本次以 `generate("sparse", 24, 7, 59771)`、宽度 3、预算 1–6 调 `guarded_design`，累加两搜索的 `evaluated` 为 4,646。若单次遍历保留各深度结果，至多免去 3,226 次重复展开（69.4%） | 仅指同输入、同顺序、同目标和同上限的六次规划，非视频耗时。保留贪心保底、平局顺序和原独立计时语义。优先级低 |
| 避免无信息重复问答 | 合成回调 `identify(3, 3, "adaptive", lambda span: None)` 连续三次问 em，五个候选都保留。若失败确定且作用域不变，可少触发至多 2 次相同读取 | 仅为原型的未知回答路径，未观察到真实 Agent 频率。瞬时失败、换源和主动复核仍可重试。C 的 `pending.remove` 已移除问过的动作 |

## 4. 哪些工具调用可能来自计划不足

[策略记录](../../../../results/pl03/policies.json) 固定每片至多 3 动作，分母仍为 8 片、30 个目标。下面的轮次是逻辑批次。内核次数仅按 [run.py:115–130](../../../../pl03/run.py#L115-L130) 选定的测量类型累计，不含解码、跟踪和分组。

| 策略 | 达成目标 | 逻辑动作 | 逻辑轮次 | 内核次数 |
|---|---:|---:|---:|---:|
| 按独立顺序取前项 | 10 | 24 | 8 | 30 |
| 贪心覆盖 | 14 | 20 | 8 | 28 |
| 联合覆盖 | 14 | 20 | 8 | 29 |
| 收到结果后重选 | 13 | 23 | 23 | 31 |

独立顺序可能反复查相近组关系而漏掉平移和参照。对已有同范围有效结果可先查收据，已知能力条件直接过滤。若目标开放、支持不足或需要确认中间帧，仍由 Agent 决定是否回源。这里没有线上工具轨迹，无法给真实调用判定浪费率。

**只作事后上限核算。** 每片对十个已保存动作求全部成功目标的并集，再枚举不超过三项的 176 个子集，仅要求达到相同目标集合。贪心与联合逐片均已覆盖并集，进一步靠选择增加的目标上限为 0。理想预知回答时最少共需 12 个动作，相对贪心的 20 个最多减少 8 个。此下界允许放弃无法成功的尝试，不能保留全部失败记录、反证或证据多样性。它不作为可执行策略、观看限额或新分数。以下代码从仓库根目录只读复核。

```python
import json
from itertools import combinations
from pathlib import Path
from pl03.planning import coverage

def read(name):
    return json.loads(Path(f"results/pl03/{name}.json").read_text())

total = cap = minimum = attempts = 0
for e, p in zip(read("evidence"), read("policies"), strict=True):
    assert e["case"] == p["case"]
    q, goals = e["queries"], p["goals"]
    def hits(names):
        return coverage([q[n] for n in names], goals)["achieved"]
    full = hits(q)
    total += len(goals)
    cap += len(full)
    minimum += min(k for k in range(4) for names in combinations(q, k)
                   if hits(names) == full)
    for strategy in ("greedy", "joint"):
        row = next(r for r in p["c"] if r["strategy"] == strategy and r["budget"] == 3)
        assert row["achieved"] == full
        if strategy == "greedy":
            attempts += row["questions"]
assert (total, cap, minimum, attempts) == (30, 14, 12, 20)
```

## 5. 验证记录与交接

- 本次用 Python 3.12.14 运行 `python -m unittest discover -s tests -v`，25/25 通过。最小示例 `python examples/minimal_identification.py` 得到 6/6 唯一叶。`read_lock()` 和 `load_protocol()` 分别校验 13 和 22 个早期文件，清单有重叠，未覆盖本轮 PL-03 输出。
- `python -m pl02.reproduce "$out"` 写至独立临时目录，`joint、cost、constraints、budget、filtering` 五份 JSON 与基线逐字节相同。PL-03 在已有收据上调用 `identify`、`coverage_plan` 和 `coverage`，96 条 B 的问题、测量、轮次、剩余候选及 160 条 C 的动作序列、次数、轮次与覆盖字段均与基线一致。能力过滤经 JSON 序列化后也一致。
- 视觉历史复跑未执行。三个历史快照的对象在本地检出不可用，两个当前主线也缺少脚本所需的历史研究目录。本次未另取快照。环境的 NumPy 2.5.5、OpenCV 5.0.0.93 发行包和 Pillow 13.0.0 与 [历史视觉依赖](../../../../requirements/pl02-vision.txt) 不一致。没有重新验证旧视觉内核、真实对话、长片、线上计时或准确性。
- 后续若另获授权评估产品计划，先保留来源、原生 PTS 与坐标、算法版本、证据根、未知项、复核意图、实际调用及耗时。分别统计相同读取、新证据和必要复核。先确认当前工具协议与缓存命中，再考虑把“尚未覆盖哪些目标”提供给 Agent。产品基线与历史协议分开验收。
