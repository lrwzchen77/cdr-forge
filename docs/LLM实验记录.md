# LLM 辅助探索实验记录（2026-12-21）

> 状态：`v1.0.0` 评审版本（tag `v1.0.0`，commit `0bc950c`）之后的追加探索，不改变已固定的评审快照。
> 设备与基础环境同前：1× 沐曦 C550（sGPU 切片配额 16000 MiB），Ubuntu 24.04.5，MACA 3.9.0.29，BoltzGen 0.2.0，Boltz-2 2.2.0。
> 所有指标均为 BoltzGen/Boltz-2 计算预测，**未经湿实验验证**；本页的“提升”均仅指计算指标。

## 0. 问题、资料线索与实验假设

课题资料提出：在相同计算预算和统一评价下，通用大语言模型能否利用自身的蛋白质知识辅助抗体设计，提高设计的有效性与计算效率。围绕该问题，本次做两个可执行的小实验：

| 编号 | 问题 | 干预 | 对照 / 评价 |
| --- | --- | --- | --- |
| E1 | LLM 能否帮助在**策略选择**上接近最优？ | LLM 基于蛋白质设计先验、在未看结果时选定一组 filtering 策略（alpha × 界面指标权重） | 同一候选池上的 3×3 策略网格（oracle）、BoltzGen 默认策略；统一效用 U 与两种敏感性效用 |
| E2 | **LLM 参与的抗体设计**能否提升基线？ | LLM 将 PD-L1 表位知识转成 BoltzGen `binding_types` 结合位点约束，跑完整 CDR 设计流水线 | 同规模、同采样步数的 `steps50`（8 designs / 50 steps / budget 6）以及官方 16-design 基线 `base`；指标与表位接触比例 |

### 0.1 参考资料要点（用于形成 LLM 提示，不作为本实验结论）

- **OpenAI GPT-6 技术报告**（2026-11-24，[PDF](https://cdn.openai.com/pdf/gpt-6-a-universal-foundation-model-for-protein-biology.pdf)、[博客](https://openai.com/index/gpt-6-models-demonstrate-intrinsic-protein-design-capabilities/)）：GPT-6 家族可仅凭推理与代码完成蛋白质骨架生成、逆折叠等任务，并可用自然语言指定结合界面、二级结构等约束；在抗体环区重设计中，针对 IL-4Rα 的 182 个 VHH 环区设计中有 128 个（70%）显示结合迹象，针对 5 种靶向 PD-1/PD-L1 治疗性抗体的 272 个片段中有 179 个（66%）显示结合迹象。报告同时强调：结合不等于特异性/稳定性/成药性，完整结构预测仍是短板（平均 TM-score 0.38，而 ESMFold2 为 0.93），其流程仍依赖 Boltz-2 等专用模型筛选。这说明 LLM 的蛋白质先验可用于提出设计/筛选约束，但必须用专用模型和实验核验。
- **Anthropic Claude Opus 5.5 System Card**（2026-09-22，[二手报道](https://biotender.online/opus55-protein)）：报告称其在 de novo binder design 基准上为 82.6%，蛋白序列生成 60.2%。
- **MutaBench**（上海交大/耶鲁，arXiv:2612.07874，2026-12；[二手报道](https://biotender.online/mutabench)）：通用 LLM 在零样本/少样本突变效应预测的 8 类任务中 7 类领先专用基线，但蛋白质变异效应任务仍由专用模型领先——LLM 先验强但有任务边界。
- **PD-1/PD-L1 复合物** PDB [4ZQK](https://www.rcsb.org/structure/4ZQK) 与靶点结构 PDB [7UXQ](https://www.rcsb.org/structure/7UXQ)：用于核对 PD-L1 表位残基编号（7UXQ chain A 的 label_seq_id 1–127 对应 auth 18–144）。
- 本实践已有的采样步数对照（50 vs 200，8 designs、单次）显示无一致质量增益，且总耗时只差 1.6%；这提示“提高步数”并非显然更优。要进一步做采样超参的在线优化需要多次带种子的 GPU 重复，超出本次探索预算，因此 E1 聚焦成本极低（CPU filtering）的**筛选策略选择**；同时把 LLM 对生成阶段的干预放在 E2 的表位约束上。

### 0.2 LLM 身份与提示记录

- LLM：WorkBuddy Agent 会话（环境标注模型：DeepSeek-V4.1-Flash），2026-12-21；为**单一 LLM、单次会话**，未做多模型、多次采样或盲法统计。
- 提示 A（E2，约 16:38）与输出 A：

```text
【提示 A】你熟悉蛋白质结构与抗体设计。只依据 PD-L1 的蛋白质知识，为 BoltzGen 抗体 CDR
从头设计提出一个结合位点约束方案。靶点：人 PD-L1（PDB 7UXQ chain A，label_seq_id 1..127，
auth 18..144）；骨架：adalimumab.6cr1、necitumumab.6b3s；保持骨架、CDR 长度范围和采样
参数不变。请给出应作为 binding 的靶点残基（7UXQ label_seq_id，1-based，可用区间）、
不应结合区域及理由与风险。

【输出 A】将结合位点限定在 PD-L1 IgV 结构域正面（PD-1/抗体结合面）：
label 37..41、49、59、96..108（auth 54..58 IVYWE、66 Q、76 V、113..125 RCMISYGGADYKR）；
其余标记 not_binding。
理由：该区域覆盖已知 PD-1/PD-L1 界面核心热点（Y56、M115、S117、A121、D122、Y123、
K124、R125 等），把采样集中在该可成药表面，预期提高界面置信度与接触互补性。
风险：可能缩小表位多样性；binding_types 是条件化信号而非硬约束，需检查实际接触。
```

- 提示 B（E1，约 16:39，网格结果产生前）与输出 B：

```text
【提示 B】在已有三个候选池（base 16、steps50 8、steps200 8）上只重跑 BoltzGen filtering
（budget=6）。候选策略：alpha ∈ {0.001, 0.5, 1.0} × 界面指标逆重要性权重
w ∈ {1（默认）, 0.5（界面指标重要性 ×2）, 0.25（×4）}，共 9 种。请在未看到 9 种策略
结果的情况下，依据抗体界面优化先验推荐一个统一策略，说明理由与失败风险。

【输出 B】推荐 alpha=0.5、w=0.5（氢键/盐桥/ΔSASA 的逆重要性权重 0.5）、budget=6。
理由：抗体-抗原界面质量不仅由 ipTM 决定，氢键/盐桥/埋藏面积是互补性的直接代理；默认
过滤对 ipTM 较强，界面加权可提升互补性；alpha=0.5 在质量与多样性间折中，budget=6
与基线可比。风险：alpha 可能损害 ipTM/氢键选择；若候选界面质量与 ipTM 强相关，加权
可能无效；需小网格核验。
```

> 说明：输出 A 中的 7UXQ label 编号经 4ZQK 的 PD-1/PD-L1 界面残基与 7UXQ 序列比对核对后才写入配置；核对只确认编号映射，不改变 LLM 给出的表位区域。

## 1. E1：LLM 预设筛选策略 vs 默认 vs 3×3 网格

### 1.1 方法

- 候选池（同一批候选结构与指标，只重跑 filtering，budget 固定 6）：
  - `base`：`results/base` 的 16 个候选（`full` run）；
  - `steps50`：`results/adv_steps50` 的 8 个候选；
  - `steps200`：`results/adv_steps200` 的 8 个候选。
- 策略网格：`alpha ∈ {0.001, 0.5, 1.0}` × `w ∈ {1, 0.5, 0.25}`（共 9 种；w<1 时设置
  `metrics_override plip_hbonds_refolded=w delta_sasa_refolded=w plip_saltbridge_refolded=w`）。
- 运行：复制各 run 到 `/data/antibody_work/llm_filter/<pool>_<alpha>_w<weight>/`，删除
  `final_ranked_designs` 后执行 `boltzgen run ... --steps filtering --budget 6 --alpha ...`；
  共 27 次，全部 `rc=0`（3 并发执行，单次墙钟 52–129 s；因并发/共享 CPU 高于日常 22–26 s）。
- **统一效用 U**（在看网格结果前定义）：对每个候选池，把 5 个指标（`design_to_target_iptm`、
  `plip_hbonds_refolded`、`delta_sasa_refolded` 越高越好；`filter_rmsd`、`liability_score`
  越低越好）映射为池内经验百分位（越高越好），每个入选候选取 5 项均值，再对入选的 6 个候选
  取均值。U 平衡界面置信度、接触互补性、结构一致性与 liability 风险；所有策略选择数均为 6。
- 敏感性分析：另算 U4（去掉 liability，4 项）与 U2（仅 ipTM + 氢键）。
- 本实验不涉及新的生成，所以冻结了抗原/骨架/候选指标；局限是候选池只有 3 个、每池样本小。

### 1.2 结果（跨池）

| 策略 | 角色 | base U | steps50 U | steps200 U | 平均 U |
| --- | --- | --- | --- | --- | --- |
| `a0.001_w1` | BoltzGen 默认（α=0.001，无 override） | 0.6062 | 0.6458 | 0.6125 | 0.6215 |
| `a0.5_w0.5` | **LLM 预设选择** | 0.7208 | 0.6250 | 0.6250 | **0.6569** |
| `a0.001_w0.5` | 网格最优/最佳共用策略 | 0.7208 | 0.6542 | 0.6250 | **0.6667** |
| `a0.5_w1` | 对照（仅 α=0.5） | 0.6125 | 0.6458 | 0.6125 | 0.6236 |
| `a1.0_w1` | 对照（仅 α=1.0） | 0.5958 | 0.5917 | 0.5792 | 0.5889 |

- LLM 预设策略 `a0.5_w0.5` 在 base 和 steps200 上达到该池网格最优 U，在 steps50 上低于
  默认策略（0.6250 vs 0.6458）及池内最优 0.6542；平均 U 0.6569，较默认 +0.0354（相对
  +5.7%），达到网格平均最优 0.6667 的约 98.5%。
- 在 base 池，默认选中 `{05,07,08,09,13,14}`，LLM 策略选中 `{01,07,08,10,14,15}`：均值从
  ipTM 0.322 / 氢键 4.00 / ΔSASA 891.2 / RMSD 5.81 / liability 172.5 变为 0.302 / 4.67 /
  967.5 / 4.51 / 153.3（牺牲约 0.02 ipTM，换更高接触互补性与更低 RMSD/风险）。
- 敏感性（跨池平均 U）：

| 效用定义 | 默认 | LLM 预设 | 网格最优 | LLM − 默认 |
| --- | --- | --- | --- | --- |
| U5（5 指标均衡） | 0.6215 | 0.6569 | 0.6667 | +0.0354（+5.7%） |
| U4（去掉 liability） | 0.6450 | 0.6797 | 0.6988 | +0.0347（+5.4%） |
| U2（仅 ipTM + 氢键） | 0.6962 | 0.6892 | 0.7066 | −0.0070（−1.0%） |

- 结论：**LLM 蛋白质先验能提出一个优于默认的均衡筛选策略，并在 2/3 个池达到网格最优，
  但并非稳定最优**；当评价只看 ipTM+氢键时，LLM 的 α=0.5 选择甚至略差于默认。
  因此 LLM 更适合作为“先验候选策略提出者”，配合极廉价的 filtering 小网格（本实验 27 次
  CPU 运行）做实测定夺；它不能替代在具体候选池上的验证。完整 27 行结果见
  [`results/llm_filter_summary.md`](../results/llm_filter_summary.md) 与 `results/llm_filter_summary.csv`。

## 2. E2：LLM 表位约束引导的抗体 CDR 设计（pilot）

### 2.1 设计与配置

- 在 `scripts/llm_epitope.yaml` 中，仅对靶点实体增加 `binding_types`：LLM 建议的表位
  label `37..41,49,59,96..108` 标为 `binding`，补集 `1..36,42..48,50..58,60..95,109..127`
  标为 `not_binding`；其余与 `pdl1_antibody_mini.yaml` 相同（2 个 Fab 骨架、相同 CDR 长度范围）。
- 运行：`N=8`、`sampling_steps=50`、`diffusion_samples=1`、`budget=6`、`--use_kernels false`，
  C550 单卡；5/5 步成功（0 失败），产出 8 个候选与 top-6。
- 与已有 `steps50`（同 N=8 / 50 steps / budget 6、无表位约束）做直接对照；`base`（16 designs）
  只作官方基线参照，样本数不同。
- **注意**：`llm_epitope50` 运行期间同时跑了 27 个 filtering 网格作业，因此其各步耗时被 CPU
  竞争抬高，**不能用于耗时/效率比较**（`steps50` 为 870 s，`llm_epitope50` 为 1040 s，仅说明
  流水线完整跑通）。此外，骨架 CDR 长度由配置范围随机采样，本次 run.log 报设计残基 49
  （`steps50` 43；实际候选 `designed_sequence` 平均长度 57.9 vs 58.25），属于额外随机方差。

### 2.2 指标结果

**全部 8 候选（均值）**

| 指标 | steps50（对照） | llm_epitope50 | 变化（LLM − 对照） |
| --- | --- | --- | --- |
| `design_to_target_iptm` | 0.257 | 0.281 | +0.024 |
| `plip_hbonds_refolded` | 3.125 | 3.375 | +0.250 |
| `delta_sasa_refolded` | 847.1 | 729.4 | −117.8 |
| `filter_rmsd` | 11.65 | 12.68 | +1.03（变差） |
| `liability_score` | 157.5 | 151.9 | −5.6 |
| `design_ptm` | 0.702 | 0.691 | −0.011 |

**Top-6（筛选集均值）**

| 指标 | steps50（对照） | llm_epitope50 | 变化（LLM − 对照） |
| --- | --- | --- | --- |
| `design_to_target_iptm` | 0.268 | 0.307 | +0.039 |
| `plip_hbonds_refolded` | 3.667 | 3.833 | +0.166 |
| `delta_sasa_refolded` | 839.4 | 735.8 | −103.6 |
| `filter_rmsd` | 10.33 | 13.69 | +3.36（变差） |
| `liability_score` | 160.8 | 154.2 | −6.7 |
| `design_ptm` | 0.707 | 0.682 | −0.024 |

**官方基线参照 `base`（16 designs，非同等样本）**：全部候选 ipTM 0.262、氢键 3.44、ΔSASA 851.2、
RMSD 8.45、liability 149.4；top-6 为 0.322 / 4.00 / 891.2 / 5.81 / 172.5。LLM 表位约束
run 的 top-6 除 liability 更低外，ipTM、氢键、ΔSASA、RMSD 均不及 `base` top-6；其单个最佳
候选 ipTM 0.374（`pdl1_llm_epitope_6`）高于 `steps50` 最佳 0.329，但氢键 2、RMSD 13.2，
并非全面更优。

**表位约束是否作用到实际接触（top-6 复合物、重原子距离 <5 Å 的靶点接触残基）**

| 统计 | base top-6 | steps50 top-6 | llm_epitope50 top-6 |
| --- | --- | --- | --- |
| 平均表位内接触比例（表位接触数 / 靶点接触总数） | 0.558 | 0.448 | 0.508 |
| 中位比例 | 0.546 | 0.508 | 0.598 |
| 平均表位接触残基数 | 13.5 | 12.5 | 11.2 |

LLM 组中 `rank2` 仅 1/24 接触落在表位（其余接触在表位外），说明 `binding_types` 不是硬约束；
总体上并未比同配置 `steps50` 更集中地接触表位（中位数略高、均值更低）。明细见
`results/llm_epitope50/contacts_top6.csv`。

### 2.3 结论（诚实、有限）

- 在本单次、n=8 的 pilot 中，LLM 表位约束使**全候选 ipTM 和氢键小幅上升、liability 降低，
  但 ΔSASA 与复折叠 RMSD 明显变差**；top-6 与官方 16-design 基线比也未全面超过。
  **不能判定 LLM 参与设计“提升了基线”**；结果更像“用界面置信度/风险换取了较弱的界面接触面积
  与结构一致性”。这与 GPT-6 报告“LLM 可提供设计先验但需专用模型筛选与实验验证”的结论一致。
- 结构相关指标（ΔSASA、RMSD）在该约束下变差，可能原因：结合位点被限制到单一表位后，
  采样多样性/骨架优化空间变小；`binding_types` 仅为模型条件化特征而非硬过滤；本次只有单次
  运行，随机性（骨架长度、扩散随机性）不可忽略。
- 该实验只验证“LLM 提出结合界面约束”这一种参与形式，**未验证** LLM 直接生成 CDR 序列/突变体
  或替代 BoltzGen/Boltz-2 的强干预形式。

## 3. 难靶点扩展：IL-7Rα（2026-12-21 傍晚）

### 3.1 动机、靶点与配置

- 反馈：PD-L1 属于相对容易设计的靶点，提升空间有限；建议尝试更难靶点 IL-7Rα，检验
  “LLM 表位约束”在困难靶点上是否仍成立，并观察完整设计流程的难度（含运行稳定性）。
- 靶点结构：人 IL-7Rα（CD127）胞外域**未结合配体**晶体结构 PDB
  [3UP1](https://www.rcsb.org/structure/3UP1) chain A（从
  `https://files.rcsb.org/download/3UP1.cif` 下载）。建模 201 aa（auth 12–212；N 端 15、
  C 端 7 个 unresolved 残基由 `boltzgen check` 裁去）；只取蛋白链 A，不含糖链。
- 对照设置（同为 8 designs / 50 steps / budget 6 / `diffusion_samples=1` / `--use_kernels false`，
  同一对 Fab 骨架）：
  - 基线 `il7ra_base8`：`scripts/il7ra_antibody_mini.yaml`，无结合位点约束；
  - LLM 表位约束 `il7ra_llm8`：`scripts/il7ra_llm_epitope.yaml`。LLM 依据 IL-7Rα/IL-7
    生物学知识，选择**阻断 IL-7 结合的受体表位**作为约束：先用已知 IL-7/IL-7Rα 复合物 PDB
    [3DI2](https://www.rcsb.org/structure/3DI2)（IL-7Rα 链 B 与 IL-7 链 A，重原子 <4.5 Å）核对
    界面残基（auth 31, 57–59, 77–82, 138–139, 191–193），再换算为 3UP1 chain A 截去未解析
    后的 1-based 链内位置 `20, 46..48, 66..71, 127..128, 180..182`（15 个残基）；其余
    `not_binding`。`boltzgen check` 的 binding 可视化确认高亮恰为该 15 个位置。
- 与 PD-L1（127 aa）相比，靶点增大到 201 aa，且设计表位位于 D1/D2 结构域之间的 IL-7 结合面；
  除靶点（及结合位点约束）外，流程参数与前面 E2 保持一致。

### 3.2 运行与故障记录

| 尝试 | 开始时间（CST） | 结果 | 说明 |
| --- | --- | --- | --- |
| 基线尝试 1 | 17:34:09 | 未完成（人工终止） | design 步写出 3/8 中间设计后停滞 >9 min（单个 worker 线程持续 100% CPU；`mx-smi` 物理显存约 12.7 GB，配额 16 GB），日志无报错；终止清理后重试 |
| 基线尝试 2 | 17:48:47 | 失败（SIGSEGV） | design 步退出 `Signals.SIGSEGV: 11`，`RC=1`、`ELAPSED=118s`，无候选写出 |
| 基线尝试 3 | 17:52:41 | **成功** | 5/5 步成功，`RC=0`，`ELAPSED=1068s` |
| LLM 约束运行 | 18:10:42 | **成功** | 5/5 步成功，`RC=0`，`ELAPSED=996s` |

- 各步耗时（s）：
  - `il7ra_base8`：design 279.1 / inverse_folding 34.5 / folding 456.0 / analysis 253.0 / filtering 21.8；
  - `il7ra_llm8`：design 267.7 / inverse_folding 34.0 / folding 407.9 / analysis 240.3 / filtering 21.9。
  - 作为背景，PD-L1 `steps50`（8 designs/50 steps）为 870 s；IL-7Rα 两次成功运行均更慢，符合更大靶点的
    计算开销预期（各一次运行，不能据此比较约束的耗时效应）。
- **故障说明**：同一基线配置前两次失败（一次停滞、一次 SIGSEGV，均无 OOM 报错），第三次成功；随后
  LLM 约束运行一次成功。应视为 201 aa 大靶点在当前 16 GB sGPU 切片上的偶发运行不稳定，不能归因于
  LLM 或表位约束本身。复现时请保留日志并准备重试。

### 3.3 指标结果

**全部 8 候选（均值）**（PD-L1 `steps50` 列出仅作难度尺度参照）

| 指标 | PD-L1 steps50 | IL-7Rα base8 | IL-7Rα llm8 | LLM − IL-7Rα 基线 |
| --- | --- | --- | --- | --- |
| `design_to_target_iptm` | 0.257 | 0.187 | 0.224 | **+0.037（+19.7%）** |
| `plip_hbonds_refolded` | 3.125 | 2.625 | 2.750 | +0.125（+4.8%） |
| `delta_sasa_refolded` | 847.1 | 788.2 | 773.7 | −14.6（−1.8%） |
| `filter_rmsd` | 11.65 | 18.70 | 21.17 | +2.48（+13.2%，变差） |
| `liability_score` | 157.5 | 141.9 | 166.9 | +25.0（+17.6%，变差） |
| `design_ptm` | 0.702 | 0.766 | 0.748 | −0.018 |

**Top-6（筛选集均值）**

| 指标 | PD-L1 steps50 top6 | IL-7Rα base8 top6 | IL-7Rα llm8 top6 | LLM − IL-7Rα 基线 |
| --- | --- | --- | --- | --- |
| `design_to_target_iptm` | 0.268 | 0.189 | 0.237 | **+0.047（+25.0%）** |
| `plip_hbonds_refolded` | 3.667 | 2.833 | 3.167 | +0.333（+11.8%） |
| `delta_sasa_refolded` | 839.4 | 787.5 | 824.6 | +37.1（+4.7%） |
| `filter_rmsd` | 10.33 | 17.61 | 21.04 | +3.43（+19.5%，变差） |
| `liability_score` | 160.8 | 155.0 | 158.3 | +3.3（+2.2%，变差） |
| `design_ptm` | 0.707 | 0.771 | 0.748 | −0.023 |

- **最佳候选**：基线 `il7ra_antibody_mini_7` ipTM **0.208**（氢键 3、ΔSASA 838.3、RMSD 21.7、
  liability 185）；LLM 约束组 `il7ra_llm_epitope_5` ipTM **0.350**（氢键 2、ΔSASA 942.7、
  RMSD 16.9、liability 220）。LLM 组 top1 的界面置信度更高，但氢键更少、liability 更高，不能
  只看 ipTM。

**约束是否作用到实际结合位点（top-6 复合物、重原子 <5 Å 靶点接触残基）**

| 统计 | IL-7Rα base8 top6 | IL-7Rα llm8 top6 |
| --- | --- | --- |
| 平均表位内接触比例 | 0.061 | 0.148 |
| 中位比例 | 0.000 | 0.000 |
| 平均表位接触残基数 | 1.33 | 3.33 |
| 至少 1 个表位接触的候选数 | 1/6 | 2/6 |

- 明细：LLM 组 `il7ra_llm_epitope_5`（rank1）13/21 个靶点接触位于表位内（61.9%），
  `il7ra_llm_epitope_7`（rank5）7/26（26.9%），其余 4 个无表位接触；基线组仅 `mini_5`
  8/22（36.4%），其余 5 个为 0。明细见 `results/il7ra_base8/contacts_top6.csv` 与
  `results/il7ra_llm8/contacts_top6.csv`。
- 说明：`binding_types` 仍是条件化信号而非硬约束；但 IL-7 位点约束确实使 top-1 候选
  集中在 IL-7 结合面，且组内出现表位接触的候选增多（2/6 vs 1/6）。

### 3.4 结论（诚实、有限）

- **难靶点确认**：同为 8 designs / 50 steps / budget 6，IL-7Rα 基线的全候选 ipTM 0.187、氢键
  2.625、ΔSASA 788.2、RMSD 18.70，明显差于 PD-L1 `steps50`（0.257 / 3.125 / 847.1 / 11.65）；
  top-6 同样更低（ipTM 0.189 vs 0.268，氢键 2.833 vs 3.667，RMSD 17.61 vs 10.33）。这与反馈
  “PD-L1 较易、IL-7Rα 更难”一致，也说明不能把 PD-L1 上微小的指标差异外推到其他靶点。
- **LLM 表位约束在难靶点上呈现局部积极信号**：全候选 ipTM +19.7%、氢键 +4.8%；top-6 ipTM
  +25.0%、氢键 +11.8%、ΔSASA +4.7%；top1 候选 ipTM 0.350（基线最佳 0.208）且 61.9% 接触落在
  IL-7 表位。原因可能是难靶点有更大的界面置信度提升空间，且表位先验把候选导向了功能相关
  表面（过程指标同向）。
- **但不是一致提升**：RMSD 明显变差（全 +2.48 Å / top-6 +3.43 Å），liability 变差（全 +25 /
  top-6 +3.3），`design_ptm` 略降，全候选 ΔSASA −1.8%；表位约束对 4/6 个 top-6 候选仍未生效。
  单次 n=8、未做种子重复，无法区分约束效应与随机波动；因此只能表述为“在难靶点上观察到
  值得进一步验证的局部表位/置信度信号与结构一致性代价”，**不能判定 LLM 参与已提升基线**。
- 运行层面：201 aa 靶点在同一切片上出现偶发停滞/SIGSEGV（前两次失败、后续成功），复现成本与
  不稳定性也说明“整个设计会很困难”。

### 3.5 归因边界补充（2026-12-23 复盘）

- E2（PD-L1）与 E3（IL-7Rα）的 binding 表位残基，均是**先用结构复合物界面接触计算**确定
  （4ZQK 的 PD-1/PD-L1 界面；3DI2 的 IL-7/IL-7Rα 界面），再由本次 LLM 会话转写为 BoltzGen
  `binding_types` 约束。LLM 在本实验中的角色是“把表位目标转写为设计规范/提出策略”，**不是**
  独立从序列或结构推断表位，也未直接生成或重设计 CDR 序列。
- 因此 E2/E3 检验的是“表位约束 + 既定流程”这组弱条件化干预在单次 n=8 下的效果，
  **不能用于评价或比较 LLM 的蛋白质推理/设计能力上限**。本次仅用一个模型（WorkBuddy Agent，
  环境标注 DeepSeek-V4.1-Flash）、单次提示，无多模型、盲法或独立重复；模型强弱与随机性、
  实现细节混在一起，无法归因到模型能力。
- 另外，IL-7Rα 结果并非“没有提升”：ipTM、氢键、top-6 ΔSASA 与 top-1 ipTM 有提升，但 RMSD
  与 liability 变差，属于混合结果。要判断更强的通用模型（如 GPT-6.2、Claude Opus 5.5 等）
  是否更好，需要同协议对照：固定提示、工具与资产预算，多个模型各做独立重复，预注册主终点，
  并分别测试“仅表位约束”“LLM 直接序列/突变设计”“随机表位或大小匹配约束”等消融。

## 4. 复现与产物索引

- 配置与脚本：`scripts/llm_epitope.yaml`、`scripts/run_llm_epitope.sh`、
  `scripts/run_llm_filter_grid.sh`、`scripts/llm_filter_analyze.py`、`scripts/llm_contacts.py`；
  IL-7Rα：`scripts/il7ra_antibody_mini.yaml`、`scripts/il7ra_llm_epitope.yaml`、
  `scripts/run_il7ra_base.sh`、`scripts/run_il7ra_llm.sh`、`scripts/il7ra_contacts.py`。
- 运行产物：
  - E2（PD-L1）：`results/llm_epitope50/`（`run.log`、`steps.yaml`、`config/*.yaml`、
    `all_designs_metrics.csv`、`final_designs_metrics_6.csv`、`final_6_designs/*.cif`、
    `results_overview.pdf`、`contacts_top6.csv`）；
  - E3（IL-7Rα）：`results/il7ra_base8/`、`results/il7ra_llm8/`（同上文件结构 + `contacts_top6.csv`）；
  - E1：`results/llm_filter/<pool>/<strategy>/`（27 组 `final_designs_metrics_6.csv` 与 `filter.log`）、
    `results/llm_filter_summary.csv`、`results/llm_filter_summary.md`。
- 复现命令（C550，需按既有 `scripts/env.sh` 环境）：
  ```bash
  # E2：将 scripts/llm_epitope.yaml 放到 /opt/boltzgen/example/fab_targets/ 后
  bash scripts/run_llm_epitope.sh
  # E3：下载 3UP1 并放入两个 IL-7Rα 配置后运行（失败时保留日志并重试）
  curl -fsSL -o /opt/boltzgen/example/fab_targets/3up1.cif https://files.rcsb.org/download/3UP1.cif
  cp scripts/il7ra_antibody_mini.yaml scripts/il7ra_llm_epitope.yaml /opt/boltzgen/example/fab_targets/
  bash scripts/run_il7ra_base.sh
  bash scripts/run_il7ra_llm.sh
  # E1：先有 runs/full、runs/steps50、runs/steps200 再执行
  bash scripts/run_llm_filter_grid.sh
  # 分析（本地）
  python scripts/llm_filter_analyze.py
  python scripts/llm_contacts.py results/llm_epitope50/final_6_designs results/llm_epitope50/contacts_top6.csv
  python scripts/il7ra_contacts.py results/il7ra_base8/final_6_designs results/il7ra_base8/contacts_top6.csv
  python scripts/il7ra_contacts.py results/il7ra_llm8/final_6_designs results/il7ra_llm8/contacts_top6.csv
  ```
- 所有数据与日志均来自 C550 真实运行；未提交连接信息或权重。E1 的 U 效用定义由本次分析预先
  设定，属于单一评价口径，已用 U4/U2 做敏感性对照；E2/E3 的结论受单次 n=8 与随机骨架长度限制。

## 5. 后续计划

1. E2/E3 重复 3–5 个随机种子并扩大 `num_designs`（如 16/32），以区分约束效应与随机噪声；增加
   无表位约束但相同设计残基长度的匹配对照。
2. 将 `binding_types` 弱条件化与更强约束（热点残基接触、界面距离/结构约束）区分开，并在分析
   中预先定义“表位接触比例”作为过程指标，而非只看终局指标。
3. 试验 LLM 直接参与 CDR 序列设计（如对 top 候选提出有限点突变/环区重设计），用 Boltz-2 复折叠
   与同一套界面指标评测，并保留湿实验前必须的边界说明。
4. 将 E1 扩展为“LLM 提出 2–3 个候选策略 + 小网格实测选择”的主动学习流程，并在独立候选池上
   测试其泛化；对采样步数等需 GPU 的超参，用带重复的小预算优化而不是单次先验决策。
5. 对 IL-7Rα 增加多种子/更大 N 的重复，加入“非 IL-7 位点、但同样受限大小”的对照表位，以区分
   “表位聚焦带来的置信度提升”与一般性约束效应；同时记录并排查 201 aa 靶点在该 sGPU 切片上的
   偶发停滞/SIGSEGV（显存、进程与驱动状态）。
