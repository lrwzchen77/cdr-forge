# CDRForge：面向有限算力的抗体 CDR 设计与筛选工作台

> 开源项目：CDRForge ｜ 小组编号：01组 ｜ 课题方向：生命科学
> 自拟研究题目：在国产 GPU 的有限算力下，提高采样步数或调整筛选策略能否提升 PD-L1 抗体 CDR 候选质量？
> 一句话：在国产沐曦 C550 上基于 BoltzGen（`antibody-anything` 协议）完成 PD-L1 抗原的抗体 CDR 设计、
> 打分与筛选，并系统比较**设计参数（采样步数）**与**筛选策略**对候选质量和计算开销的影响。

## 目录说明

```text
.
├── README.md                     # 本文件：项目说明与复现入口
├── LICENSE / CONTRIBUTING.md / CODE_OF_CONDUCT.md / SECURITY.md / THIRD_PARTY_NOTICES.md
├── .github/pull_request_template.md
├── docs/
│   ├── 开源说明.md                # 许可证与版权填写说明
│   ├── 实验记录.md                # 实验设计、命令、全部结果、失败记录
│   ├── 环境与卡点记录.md          # 环境/模型/数据卡点 + 解决方案（C550 实测）
│   └── LLM实验记录.md             # v1.0.0 后追加的 LLM 辅助策略/设计探索
├── scripts/
│   ├── env.sh                    # C550 环境变量（MACA / LD_LIBRARY_PATH / HF 镜像）
│   ├── setup.sh                  # 一次性准备：抗原、精简配置、权重、check
│   ├── run.sh                    # 跑完整 5 步流水线（参数可配）
│   ├── run_filter_variants.sh    # 在基线副本上重跑 5 种筛选策略（CPU）
│   ├── fetch_results.py          # 从 C550 拉取结果（连接信息仅读环境变量）
│   └── analyze.py                # 汇总指标表并画图
├── results/
│   ├── base/                     # 基础任务（16 designs, 50 steps, budget 6）
│   ├── adv_steps50/              # 进阶参数对照：8 designs, 50 steps
│   ├── adv_steps200/             # 进阶参数对照：8 designs, 200 steps（含 mx-smi 采样）
│   ├── filtering/                # 同一 16 候选池上的 6 种筛选策略结果
│   ├── figures/                  # 两张对照图
│   ├── metrics_summary.csv / filtering_summary.csv / summary_tables.md
├── src/ · notebooks/             # 预留目录（本实践代码在 scripts/）
```

## 项目简介

**CDRForge** 是在课题「01 抗体设计：搭建抗体设计助手」基础上独立命名的开源工作台，聚焦
“算力受限时，抗体 CDR 设计的参数选择与筛选策略是否可靠”这一可验证问题。
项目完成了**基础任务**与**进阶任务**，实践在用户自租的**沐曦 C550**单卡机器上完成，
使用沐曦镜像内预装的官方基线环境（BoltzGen 0.2.0 + Boltz-2 2.2.0，MACA 3.9），
所有中间结果、日志、配置与图表均留在本仓库中可核查。

## 研究问题与目标

- **基础任务（必做）**：在给定抗原（PD-L1，PDB 7UXQ chain A）及官方基线配置上，跑通
  「结构设计 → 序列设计（逆折叠）→ 复折叠 → 亲和力预测 → 打分筛选」完整流程，保留候选，
  并用全部候选 vs 筛选集的对照检查筛选是否有效。
- **进阶任务**：
  1. **设计参数对比**：固定 8 designs / budget 6，比较 `sampling_steps=50` 与 `sampling_steps=200`
     的候选质量与计算开销差异。
  2. **筛选策略对比**：在完全相同的 16 候选池上，只重跑 filtering 步骤，比较 6 种策略
     （alpha 质量-多样性权衡、界面指标加权、budget 严格程度）的候选指标、序列多样性与耗时。
- **验证方式**：以 BoltzGen 计算指标（iPTM、界面氢键、ΔSASA、复折叠 RMSD、liability）做量化对照；
  所有结果均为**计算预测**，不等同于湿实验验证的亲和力。

## 成员与贡献

> 本组为单人小组：陈文喆任组长，承担调研、实验与整理工作。

| 学员序号 | 成员姓名 | GitLink 账号 | 分工与实际贡献 |
| --- | --- | --- | --- |
| 一号 | 陈文喆（组长） | @exile | 课题调研、方案设计、C550 环境与实验执行、结果整理、仓库维护 |

实践执行与记录：在 AI 助手（WorkBuddy Agent）协助下完成环境探索、脚本编写、C550 远程运行、
结果拉取与汇总（详见 §结果与验证证据 / Agent 工具与调用记录）。

## 方法与基线

- **工具与协议**：BoltzGen 0.2.0，`--protocol antibody-anything`；
  流程 5 步：`design`（结构生成）→ `inverse_folding`（序列设计）→ `folding`（复折叠验证）→
  `analysis`（指标计算）→ `filtering`（质量+多样性筛选）。
- **抗原**：PD-L1，PDB `7UXQ` chain A（官方 `example/fab_targets/pdl1.yaml` 给定）。
- **抗体骨架**：取自官方 `example/fab_scaffolds/` 的 Fab 可变区：
  `adalimumab.6cr1.yaml`、`necitumumab.6b3s.yaml`，共 63 个 CDR 设计残基。
- **配置简化说明**：官方 `pdl1.yaml` 含 14 个 Fab 骨架；为适配单卡 16 GB 切片与时间预算，
  派生 `pdl1_antibody_mini.yaml`（抗原与设计区定义不变，骨架取 2 个）。全部对照实验均在该配置下完成。
- **关键兼容设置**：`--use_kernels false`（国产卡不支持 cuequivariance 融合三角算子，见卡点 E-2）。
- **评价指标**：`design_to_target_iptm`、`plip_hbonds_refolded`、`delta_sasa_refolded`、
  `filter_rmsd`（低好）、`liability_score`（低好）、`design_ptm`；多样性用选择集序列两两同一性均值。
- **对照设计**：
  - 基础：全部 16 候选 vs top-6 筛选集；
  - 参数：`steps50` vs `steps200`（同 8 designs、同其余配置）；
  - 筛选：同一 16 候选池上的 `baseline` / `alpha=0.5` / `alpha=1.0` /
    `interface-weighted` / `budget=3` / `budget=12`。

## 运行环境

| 项目 | 实测值 |
| --- | --- |
| GPU | 1 × MetaX C550（物理显存 64 GB；本环境 sGPU 切片配额 16000 MiB，`torch.cuda.mem_get_info` total 15.22 GB） |
| OS / 驱动 | Ubuntu 24.04.5 LTS（Linux 5.15.0-119-generic），驱动 3.100.1，MACA 3.9.0.29 |
| Python | 3.12.14（conda `/opt/conda/bin/python`） |
| 深度学习 | torch 2.8.0+metax3.9.0.8（`torch.cuda.is_available()=True`，设备名 `MetaX C550`），bf16-mixed；pytorch-lightning 2.5.0 |
| 应用与依赖 | boltzgen 0.2.0、boltz 2.2.0、numpy 2.1.3、pandas 3.0.5、biopython 1.84、rdkit、matplotlib（BoltzGen 自带） |
| 非交互 shell 必备 | 显式 export `MACA_PATH` / `PATH` / `LD_LIBRARY_PATH`（见 `scripts/env.sh`） |
| 模型缓存 | `HF_HOME=/data/huggingface_home`，`HF_ENDPOINT=https://hf-mirror.com` |

> 环境加载与兼容细节、所有实际踩坑与解决见 [`docs/环境与卡点记录.md`](docs/环境与卡点记录.md)。

## 数据与模型

- **抗原结构**：PDB `7UXQ`（PD-L1），从 RCSB 下载：`https://files.rcsb.org/download/7UXQ.cif`。
- **Fab 骨架配置**：官方镜像 `/opt/boltzgen/example/fab_scaffolds/` 中
  `adalimumab.6cr1.yaml`、`necitumumab.6b3s.yaml`。
- **模型权重**：HuggingFace `boltzgen/boltzgen-1`（经 hf-mirror 下载）：
  `boltzgen1_diverse.ckpt`、`boltzgen1_adherence.ckpt`、`boltzgen1_ifold.ckpt`、
  `boltz2_conf_final.ckpt`、`boltz2_aff.ckpt`；另有 inference-data `mols.zip`（moldata）。
  权重不随本仓库分发，按 `scripts/setup.sh` 自动下载到缓存。
- **外部材料许可**：见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。

## 复现步骤

> 连接密码/主机信息**不写入仓库**，本地通过环境变量传入；在 C550 本机上运行则无需 SSH。

### 0. 一次性准备（C550 上）

```bash
bash scripts/setup.sh
# 自动完成：下载 7uxq.cif；生成 pdl1_antibody_mini.yaml；下载/补齐 5 个权重；boltzgen check
```

### 1. 运行基础流水线（约 23 min）

```bash
N_DESIGNS=16 BUDGET=6 STEPS=50 bash scripts/run.sh /data/antibody_work/runs/full
```

### 2. 运行进阶实验

```bash
# A. 采样步数对照（各约 15 min）
N_DESIGNS=8 BUDGET=6 STEPS=50  bash scripts/run.sh /data/antibody_work/runs/steps50
N_DESIGNS=8 BUDGET=6 STEPS=200 bash scripts/run.sh /data/antibody_work/runs/steps200

# B. 筛选策略对照（CPU-only，约 25 s/个，依赖上面 full 结果）
bash scripts/run_filter_variants.sh
```

### 3. 本地拉取结果并生成表/图

```bash
export AB_SSH_HOST=<ip> AB_SSH_PORT=<port> AB_SSH_USER=<user> AB_SSH_PWD=<password>
python scripts/fetch_results.py full:results/base steps50:results/adv_steps50 steps200:results/adv_steps200
python scripts/analyze.py     # 生成 results/metrics_summary.csv 等 + 图（需 pandas/numpy/matplotlib）
```

**预期输出**：每个 run 目录下产生 `run.log`、`steps.yaml`、`config/*.yaml`、
`final_ranked_designs/{all_designs_metrics.csv, final_designs_metrics_6.csv, final_6_designs/*.cif, results_overview.pdf}`。
本仓库 `results/` 下已经保存了本次实际结果。

## 结果与验证证据

### 1. 流程跑通（5/5 步，0 失败）

| 实验 | 配置 | 步骤结果 | 耗时（s） | 日志 |
| --- | --- | --- | --- | --- |
| base | 16 designs / 50 steps / budget 6 | 5/5 成功，16 候选→top6 | 1393.7（各步之和：design 298.1 / inv 38.2 / fold 551.6 / ana 483.4 / filter 22.4） | `results/base/run.log` |
| steps50 | 8 designs / 50 steps / budget 6 | 5/5 成功，8 候选→top6 | 870（墙钟） | `results/adv_steps50/run.log` |
| steps200 | 8 designs / 200 steps / budget 6 | 5/5 成功，8 候选→top6 | 884（墙钟） | `results/adv_steps200/run.log` |
| 筛选对照 ×5 | 只重跑 filtering | 全部 rc=0 | 22–26 s/个（CPU） | `results/filtering/*/filter.log`（baseline 见 `results/base/run.log`） |

### 2. 基础任务：筛选有效性对照（全部 16 vs top-6）

| 指标 | 全部 16 均值 | top-6 均值 | 变化 |
| --- | --- | --- | --- |
| `design_to_target_iptm` | 0.262 | **0.322** | +0.060 |
| `plip_hbonds_refolded` | 3.44 | **4.00** | +0.56 |
| `delta_sasa_refolded` | 851.2 | **891.2** | +40.1 |
| `filter_rmsd` | 8.45 | **5.81** | −2.64 |
| `liability_score` | 149.4 | 172.5 | +23.1（变差，见局限） |

→ 筛选在界面置信度、氢键、埋藏面积、结构一致性上富集了更优候选；最佳候选 `rank01` ipTM=0.459、氢键 7。

### 3. 进阶任务 A：采样步数 50 vs 200（8 designs，控制其余变量）

![采样步数对照](results/figures/fig_steps_quality_cost.png)

| 指标（全候选均值） | steps50 | steps200 | 变化 |
| --- | --- | --- | --- |
| `design_to_target_iptm` | 0.257 | 0.255 | −0.002 |
| `plip_hbonds_refolded` | 3.13 | 2.63 | −0.50 |
| `delta_sasa_refolded` | 847.1 | 815.7 | −31.5 |
| `filter_rmsd` | 11.65 | 11.31 | −0.34 |
| `liability_score` | 157.5 | 155.0 | −2.5 |
| design 步耗时 | 214.4 s | 245.0 s | +30.6 s（+14.3%） |
| 总耗时（墙钟） | 870 s | 884 s | +14 s（+1.6%） |

**结论（负向/中性，如实记录）**：在本单次小样本（n=8）对照中，把采样步数从 50 提到 200
**未带来一致的质量提升**（全候选 ipTM 几乎不变，氢键与 ΔSASA 均值下降）；design 步耗时 +14%，
但总开销只 +1.6%。原因之一可能是随机性与小样本主导；每组仅 1 次运行、未做种子重复，不能作统计结论。

### 4. 进阶任务 B：同一 16 候选池上的 6 种筛选策略

![筛选策略对照](results/figures/fig_filtering_tradeoff.png)

| 策略 | n | 平均 ipTM | 平均氢键 | 平均 ΔSASA | 平均 RMSD | 平均 liability | 平均两两同一性 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| baseline (α=0.001, b=6) | 6 | 0.322 | 4.00 | 891.2 | 5.81 | 172.5 | 0.1317 |
| α=0.5 | 6 | 0.319 | 4.17 | 837.5 | 6.13 | 158.3 | 0.1206 |
| α=1.0（纯多样性） | 6 | 0.288 | 4.33 | 824.9 | 6.56 | 148.3 | 0.1120 |
| interface-weighted | 6 | 0.302 | **4.67** | **967.5** | **4.51** | 153.3 | 0.1213 |
| budget=3 | 3 | **0.369** | **6.00** | **981.4** | **1.84** | 166.7 | 0.1199 |
| budget=12 | 12 | 0.277 | 3.42 | 869.8 | 9.12 | 152.1 | 0.1292 |

**要点**：
- α 从 0.001→1.0：质量下降（ipTM 0.322→0.288）、多样性提高（同一性 0.1317→0.1120），权衡符合预期。
- 界面指标加权：氢键 +16.7%、ΔSASA +8.6%、RMSD 5.81→4.51，但 ipTM 略降（0.322→0.302）。
- budget 3/6/12：选择越严格，入选均值越高（ipTM 0.369/0.322/0.277）；budget=12 明显混入低质量候选。
- 开销：filtering 仅 22–26 s CPU，相比 14–23 min 全流程可忽略，重跑筛选性价比高。

### 5. GPU 实测记录

| 实验或配置 | GPU 型号与数量 | 计算精度 | 输入规模 | 耗时及统计范围 | 峰值显存 | 结果质量指标 | 日志链接 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base（16 designs, 50 steps, budget 6） | 1×MetaX C550（sGPU 切片 16000 MiB 配额） | bf16-mixed | 1 抗原 + 2 Fab 骨架，63 设计残基/候选，16 候选 | 1393.7 s（5 步耗时之和，含各步模型/数据加载；开始 12-14 17:13:00） | 未部署采样器（未获取，见说明） | ipTM 0.262→top6 0.322；氢键 3.44→4.00；ΔSASA 851→891；RMSD 8.45→5.81 | `results/base/run.log` |
| steps50（8 designs, 50 steps, budget 6） | 同上 | bf16-mixed | 1 抗原 + 2 Fab 骨架，8 候选 | 870 s 墙钟（design 214.4 / inv 34.6 / fold 354.9 / ana 220.8 / filter 22.4 s） | 未部署采样器（未获取） | 全候选 ipTM 0.257；top6 0.268；氢键 3.13→3.67 | `results/adv_steps50/run.log` |
| steps200（8 designs, 200 steps, budget 6） | 同上 | bf16-mixed | 1 抗原 + 2 Fab 骨架，8 候选 | 884 s 墙钟（design 245.0 / inv 32.8 / fold 333.7 / ana 227.9 / filter 21.6 s） | `mx-smi` 5 s 采样（155 样本）：物理 Mem-Usage 峰值 22754 MiB（空载基线 13029 MiB，增量约 9.7 GiB） | 全候选 ipTM 0.255；top6 0.279；氢键 2.63→2.50 | `results/adv_steps200/run.log`、`results/adv_steps200/mx_samples.log` |
| 筛选对照 ×5 | CPU-only（无 GPU） | — | 16 候选池 | 22.3–25.8 s/个（budget=3 因与 steps50 GPU 步骤并发为 71.2 s） | N/A | 见 §4 表 | `results/filtering/*/filter.log` |

> 显存统计说明：`mx-smi` 报物理卡 65536 MiB，但 sGPU 表显示 Vram Quota 16000 MiB，
> `torch.cuda.mem_get_info(0)` 报 total 15.22 GB；`mx-smi` 物理 Memory-Usage 在 steps200 期间
> 最小 13029 / 最大 22754 MiB（含运行前已有 13029 MiB 占用）。未对单进程做逐帧采样，
> base/steps50 未部署采样器，相关峰值标为未获取，不猜测。

### 6. Agent 工具与调用记录

本实践的远程执行与整理由 WorkBuddy Agent 在人工指令下完成；实际工具接口与执行日志如下：

| 科研步骤 | 工具或执行入口 | 输入与输出 | 调用或执行记录 | 失败情况与处理 |
| --- | --- | --- | --- | --- |
| 环境勘察 | SSH exec（paramiko）+ shell | 主机环境 → `mx-smi` / python 版本 / `torch.cuda` 结果 | 本次会话 SSH 命令；结论沉淀在 `docs/环境与卡点记录.md` §5 | `libmpi.so.40` 缺失 → `scripts/env.sh` 显式设置 `LD_LIBRARY_PATH` |
| 数据准备 | `curl`（RCSB） | `7UXQ.cif` → `/opt/boltzgen/example/fab_targets/7uxq.cif` | `scripts/setup.sh` | 镜像缺失该文件 → 从 RCSB 下载 |
| 模型准备 | `boltzgen download all` + `curl` 直链 | 5 个 `.ckpt` → HF 缓存 | `scripts/setup.sh` | hf-mirror xet 429 → curl resolve 直链补齐 |
| 基线/参数运行 | `boltzgen run`（SSH 后台任务） | 配置 YAML → 候选 CIF/指标 CSV/`run.log` | `results/base|adv_steps50|adv_steps200/run.log` | 默认 kernels 失败 → `--use_kernels false`；`set -u` 下 `LD_LIBRARY_PATH` unbound → `${VAR:-}` |
| 筛选策略重跑 | `boltzgen run --steps filtering` | 16 候选池 → 6 组筛选输出与 `filter.log` | `results/filtering/*/filter.log` | 首次缺 `MACA_PATH` 报 NoneType → export 后 rc=0 |
| 结果拉取 | `scripts/fetch_results.py`（SFTP） | C550 结果 → `results/` | 本次会话输出（`FETCH_DONE`） | SSH 客户端超时 ≠ 远端失败 → 轮询 `run.log` 判定 |
| 汇总与作图 | `scripts/analyze.py` / C550 matplotlib | CSV → 汇总表 + 2 张 PNG | `results/summary_tables.md`、`results/figures/*` | 本地缺 matplotlib → 在 C550 生成图后拉回 |

### 7. 组内复现与展示

- 复现人：陈文喆（组长本人）。本组为单人小组，无第二位组员独立复现，如实记录此限制。
- 评审版本：Release [`v1.0.0`](https://github.com/lrwzchen77/cdr-forge/releases/tag/v1.0.0)
  （tag `v1.0.0`，固定本次评审版本；后续迭代保留该 tag 与 Release）。
- 复现命令与结果差异：在非 C550 本地环境（Windows，Python 3.12 + pandas 3.1.2，无 matplotlib）执行
  `python scripts/analyze.py`，由 `results/` 原始候选指标 CSV 与日志重生成
  `results/metrics_summary.csv`、`results/filtering_summary.csv`、`results/summary_tables.md`，
  重生成文件与仓库已提交版本**逐字节一致**（`git diff` 为空）；另从原始
  `all_designs_metrics.csv` / `final_designs_metrics_6.csv` 独立复算 README 表中均值，结果一致
  （base：iPTM 0.262→0.322、氢键 3.44→4.00、ΔSASA 851→891、RMSD 8.45→5.81、liability 149.4→172.5）。
  差异与限制：本地无 matplotlib，未重绘 `results/figures/` 两张 PNG（由 C550 生成并入库，文件保留）；
  未重跑依赖沐曦 C550 + BoltzGen 环境的 GPU 五步流程，端到端复现需按「复现步骤」在 C550 上执行。
- 展示材料：本 README、`results/figures/` 两张图、各 run 的 `results_overview.pdf`。

## 8. LLM 辅助探索（2026-12-21，`v1.0.0` 之后）

> 以下为固定评审版本 `v1.0.0` 之后的追加探索，不改变 `v1.0.0` 快照；LLM 为 WorkBuddy Agent
> 单次会话（环境标注模型 DeepSeek-V4.1-Flash）。全部为计算预测，未经湿实验验证。
> 注：E2/E3 的表位残基由已知复合物界面计算辅助确定，再转写为 `binding_types` 约束；实验检验
> 的是该弱条件化干预的效果，**不是对 LLM 蛋白推理/设计能力的评测**，模型能力对比需另行同协议
> 多模型实验。完整记录、提示与局限见 [`docs/LLM实验记录.md`](docs/LLM实验记录.md)。

- **E1 LLM 预设筛选策略（无新生成）**：在 `base`(16)、`steps50`(8)、`steps200`(8) 三个候选池上，
  对 `alpha∈{0.001,0.5,1.0} × 界面指标权重 w∈{1,0.5,0.25}` 的 9 种 filtering 策略做 27 次
  CPU 复跑（全部 `rc=0`），评价统一效用 U（ipTM/氢键/ΔSASA 越高越好、RMSD/liability 越低越好，
  池内百分位均值）。LLM 在看网格结果前的推荐 `alpha=0.5, w=0.5, budget=6` 平均 U=**0.6569**，
  高于默认 `a0.001_w1` 的 0.6215（+5.7%），在 2/3 个池达到网格最优；网格最优共用策略
  `a0.001_w0.5` 平均 0.6667。但在只看 ipTM+氢键的 U2 下，LLM 策略略低于默认（0.6892 vs 0.6962）。
  结论：**LLM 先验能提出较好的候选策略，但不能替代小网格实测选择**。[汇总表](results/llm_filter_summary.md)
- **E2 LLM 表位约束引导 CDR 设计（pilot）**：让 LLM 将 PD-L1 表位知识转为 BoltzGen
  `binding_types`（7UXQ label 37..41,49,59,96..108 为 binding，其余 not_binding），保持骨架、
  CDR 长度范围与采样参数不变，在 C550 跑 8 designs/50 steps/budget 6（5/5 步成功，0 失败）。
  对照同规模 `steps50`：全 8 候选 ipTM 0.257→0.281、氢键 3.125→3.375、liability 157.5→151.9
  改善，但 ΔSASA 847.1→729.4、RMSD 11.65→12.68 变差；top-6 同向（ipTM 0.268→0.307、
  氢键 3.67→3.83，ΔSASA 839.4→735.8、RMSD 10.33→13.69）。与官方 16-design `base` top-6
  （ipTM 0.322、氢键 4.00、ΔSASA 891.2、RMSD 5.81）比亦未全面超过。表位接触比例 0.508（对照
  `steps50` 0.448、`base` 0.558），且 1 个 top-6 候选接触主要在表位外，说明约束为软条件化。
  **结论：本次单次 n=8 pilot 未显示 LLM 表位约束能稳定提升基线，结果为混合/有取舍；需多种子
  重复与更大样本验证。** 产物见 [`results/llm_epitope50/`](results/llm_epitope50/) 与
  [`results/llm_filter/`](results/llm_filter/)。
- **E3 难靶点扩展：IL-7Rα（2026-12-21 晚）**：针对“PD-L1 较易、提升困难”的反馈，改用 IL-7Rα
  胞外域（PDB 3UP1 chain A，201 aa）做同规模对照（8 designs / 50 steps / budget 6，同一对 Fab
  骨架）。IL-7Rα 基线明显更难：全候选 ipTM 0.187、氢键 2.625、ΔSASA 788.2、RMSD 18.70（PD-L1
  `steps50`：0.257 / 3.125 / 847.1 / 11.65）；top-6 为 0.189 / 2.833 / 787.5 / 17.61。LLM 约束
  指向 IL-7 结合表位（由 3DI2 界面换算为 3UP1 链内位置 20,46..48,66..71,127..128,180..182）后：
  全 8 候选 ipTM 0.187→0.224（+19.7%）、氢键 2.625→2.75，但 ΔSASA 788.2→773.7、RMSD 18.70→21.17、
  liability 141.9→166.9 变差；top-6 ipTM 0.189→0.237（+25.0%）、氢键 2.833→3.167、ΔSASA
  787.5→824.6，但 RMSD 17.61→21.04、liability 155.0→158.3 变差；最佳候选 ipTM 0.208→0.350
  （`il7ra_llm_epitope_5`，氢键 2、liability 220）。top-6 表位接触比例 0.061→0.148（2/6 vs 1/6
  候选有表位接触；rank1 为 61.9%）。**结论：难靶点上出现表位/界面置信度的局部信号，但以结构
  一致性（RMSD）和 liability 为代价，且为单次 n=8 pilot，不能判定稳定提升。** 另：完整靶点基线
  前两次尝试失败（设计步停滞一次、SIGSEGV 一次），第三次成功；LLM 约束运行一次成功（996 s），
  详见 [docs/LLM实验记录.md §3](docs/LLM实验记录.md)。产物见
  [`results/il7ra_base8/`](results/il7ra_base8/)、[`results/il7ra_llm8/`](results/il7ra_llm8/)。

## 局限与后续计划

- **计算预测，未湿实验验证**：iPTM 整体偏低（0.17–0.46），这批小规模、低采样候选尚不是高置信设计；
  不将预测指标表述为真实亲和力。
- **样本与重复有限**：参数对照每组仅 1 次运行、n=8，未固定随机种子做多次重复；差异可能被随机性主导。
- **配置简化**：官方 14 个 Fab 骨架仅用 2 个；`sampling_steps` 降低到 50/200 以适配预算。
- **显存记录不完整**：仅 steps200 有 5 s 采样，且为物理卡口径；单进程逐帧峰值未获取。
- **后续**：①增加重复与更大 `num_designs`、恢复全部 14 个骨架；②加入天然骨架/已有抗体作为外部对照；
  ③将筛选指标与更可靠的亲和力预测/实验结合；④系统搜索 `metrics_override` 权重与 `budget`。
  另可进一步核查 `sampling_steps` 50→200 耗时非线性增长的实现原因。

## 许可证与引用

除另行标注的第三方材料外，本项目的原创代码及相关文档采用**木兰宽松许可证第 2 版（MulanPSL-2.0）**，
完整条款见 [LICENSE](LICENSE)。各贡献者保留其贡献的版权。

```text
Copyright (c) 2026 陈文喆
```

第三方代码、数据、模型及其他材料按其原有许可证或使用条款处理，详见
[第三方材料清单](THIRD_PARTY_NOTICES.md)。主要引用：
- BoltzGen（MetaX-MACA/LifeScience 适配环境，v0.2.0）
- Boltz-2（v2.2.0，用于 folding / affinity）
- PD-L1 结构 PDB 7UXQ（RCSB PDB）
- BoltzGen 模型权重 `boltzgen/boltzgen-1`（HuggingFace）

## 参与与反馈

贡献方式见 [CONTRIBUTING.md](CONTRIBUTING.md)，交流遵循[协作规范](CODE_OF_CONDUCT.md)。
普通问题在本仓库 Issue 中反馈，敏感安全问题按 [SECURITY.md](SECURITY.md) 处理。
