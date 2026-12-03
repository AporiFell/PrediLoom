# PL-02 查询成本、约束消歧与适用性

一组复合问题能同时少问、少计算，条件是它保有所需的区分质量，并且短路或同作用域结果复用省下的工作超过新增计算。在一个稀疏面板，将期望剩余固定在 3.167，两道共享根 OR 把三道单项的平均计算成本从 11.0 降到 9.5，总成本从 16.0 降到 13.5。固定三问上限并追求最大区分时，稀疏对照往往要多付计算成本。密集属性容易饱和，固定最坏计算上限 10 时也未见稳定复合优势。

保留同预算和目标下的贪心解可防止束搜索退化，经 39 个冻结面板、16 个新留出面板和 75 个开发精确证书复核。部分属性未知时，用二元补全传播规则可在相同问题组上缩小候选并确认更多属性。错误规则会排除真实补全，因此候选身份和真实属性分别核验。质量停止策略以少量区分质量换取更少的求值和往返，平均剩余目标不能作为逐目标保证。

阶段十八的能力目录、实际工具注册及 R0、R3、R4、E 映射均已核查。三个受控视频的实跑表明，R3+R4 可共享原图、点跟踪和连贯分组。两个有关系输出的面板比两次冷批处理快约 **37.6%** 和 **43.9%**，逐根输出相同。该结果适用于所测离线关系支路；真实问答时延和任务效用尚未测量。能力表与任务约束都已知时，直接过滤可返回所有兼容能力。

[联合优化](JOINT_OPTIMIZATION_REVIEW.md) · [查询成本](QUERY_COST_REPORT.md) · [共享计算](SHARED_COMPUTATION_REPORT.md) · [约束传播](CONSTRAINT_PROPAGATION_REPORT.md) · [自适应预算](ADAPTIVE_BUDGET_REPORT.md) · [领域适用性](../overview/DOMAIN_APPLICABILITY_REPORT.md) · [评价锁](../../config/PL02_EVALUATION_LOCK.json)

## 复现

从仓库根目录运行 `./scripts/reproduce_pl02.sh /tmp/pl02-check`，执行测试和标准库实验。实际离线测量另外使用 Node、FFmpeg/FFprobe 和 `requirements/pl02-vision.txt` 中的 Python 依赖。使用已安装依赖的解释器运行 `PL02_PYTHON=/path/to/python ./scripts/reproduce_pl02.sh /tmp/pl02-vision-check --vision`。脚本按评价锁导出三个 Git 提交到临时目录。原始 PL-01 结果及能力表哈希随每次运行核验。
