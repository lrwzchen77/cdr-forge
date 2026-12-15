#!/usr/bin/env python3
"""汇总抗体设计实验指标并生成对照表与图表。

读取 results/ 下的基础/进阶运行与筛选策略结果，输出：
  results/metrics_summary.csv
  results/filtering_summary.csv
  results/summary_tables.md
  results/figures/fig_steps_quality_cost.png
  results/figures/fig_filtering_tradeoff.png

依赖：pandas, numpy, matplotlib
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MPL = True
except Exception as e:  # 无 matplotlib 时仍可生成表格
    plt = None
    HAS_MPL = False
    print(f"[warn] matplotlib unavailable ({e}); skip figures")

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
FIG = RESULTS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

METRICS = [
    "design_to_target_iptm",
    "design_ptm",
    "plip_hbonds_refolded",
    "delta_sasa_refolded",
    "filter_rmsd",
    "liability_score",
]
STEP_ORDER = ["design", "inverse_folding", "folding", "analysis", "filtering"]


def mean_identity(df: pd.DataFrame) -> float:
    """按 designed_sequence 计算两两序列同一性均值（多样性代理；越低越分散）。"""
    if "designed_sequence" not in df.columns:
        return float("nan")
    seqs = [str(s) for s in df["designed_sequence"] if isinstance(s, str) and s]
    if len(seqs) < 2:
        return float("nan")
    vals = []
    for i in range(len(seqs)):
        for j in range(i + 1, len(seqs)):
            a, b = seqs[i], seqs[j]
            n = max(len(a), len(b))
            vals.append(sum(x == y for x, y in zip(a.ljust(n), b.ljust(n))) / n)
    return float(np.mean(vals))


def parse_run_log(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace").replace("\r", "\n")
    times = {}
    for m in re.finditer(r"✓ Step (\w+) completed successfully in ([\d.]+)s", text):
        times[m.group(1)] = float(m.group(2))
    total = None
    m = re.search(r"ELAPSED=(\d+)s", text)
    if m:
        total = float(m.group(1))
    elif times:
        total = round(sum(times.values()), 1)
    return times, total


def row_for(name, subset, df, n_designs, steps, budget, times):
    row = {
        "experiment": name,
        "subset": subset,
        "n_designs": n_designs,
        "sampling_steps": steps,
        "budget": budget,
        "n_selected": len(df),
    }
    for c in METRICS:
        row[f"mean_{c}"] = round(float(df[c].mean()), 3) if c in df else np.nan
    for s in STEP_ORDER:
        row[f"{s}_s"] = times.get(s, np.nan)
    row["total_s"] = times.get("_total", np.nan)
    return row


# ---------------- 1. 设计参数实验（base / steps50 / steps200） ----------------
EXPERIMENTS = [
    ("base", "results/base", 16, 50, 6),
    ("steps50", "results/adv_steps50", 8, 50, 6),
    ("steps200", "results/adv_steps200", 8, 200, 6),
]

rows = []
for name, rel, n_designs, steps, budget in EXPERIMENTS:
    d = ROOT / rel
    all_csv = d / "all_designs_metrics.csv"
    top_csv = d / f"final_designs_metrics_{budget}.csv"
    if not all_csv.exists():
        print(f"[skip] {name}: missing {all_csv}")
        continue
    times, total = parse_run_log(d / "run.log")
    times["_total"] = total
    df_all = pd.read_csv(all_csv)
    rows.append(row_for(name, f"all{n_designs}", df_all, n_designs, steps, budget, times))
    if top_csv.exists():
        df_top = pd.read_csv(top_csv)
        rows.append(row_for(name, f"top{len(df_top)}", df_top, n_designs, steps, budget, times))

metrics_df = pd.DataFrame(rows)
metrics_df.to_csv(RESULTS / "metrics_summary.csv", index=False)
print("wrote results/metrics_summary.csv")
print(metrics_df.to_string(index=False))

# ---------------- 2. 筛选策略对照（fixed 16-candidate pool） ----------------
FILTER_VARIANTS = [
    # display, dir, budget, alpha, note
    ("baseline", "results/filtering/baseline", 6, 0.001, "默认：质量优先 (alpha=0.001), budget=6"),
    ("alpha=0.5", "results/filtering/alpha0.5", 6, 0.5, "质量-多样性折中"),
    ("alpha=1.0", "results/filtering/alpha1.0", 6, 1.0, "纯多样性"),
    ("interface-weighted", "results/filtering/interface_weighted", 6, 0.001,
     "强化氢键/盐桥/ΔSASA（权重减半→排名重要性×2）"),
    ("budget=3", "results/filtering/budget3", 3, 0.001, "更严格预算"),
    ("budget=12", "results/filtering/budget12", 12, 0.001, "更宽松预算"),
]

frows = []
for disp, rel, budget, alpha, note in FILTER_VARIANTS:
    d = ROOT / rel
    fcsv = d / f"final_designs_metrics_{budget}.csv"
    if not fcsv.exists():
        print(f"[skip] filter {disp}: missing {fcsv}")
        continue
    df = pd.read_csv(fcsv)
    row = {
        "strategy": disp,
        "budget": budget,
        "alpha": alpha,
        "n_selected": len(df),
        "mean_design_to_target_iptm": round(float(df["design_to_target_iptm"].mean()), 3),
        "mean_plip_hbonds_refolded": round(float(df["plip_hbonds_refolded"].mean()), 3),
        "mean_delta_sasa_refolded": round(float(df["delta_sasa_refolded"].mean()), 3),
        "mean_filter_rmsd": round(float(df["filter_rmsd"].mean()), 3),
        "mean_liability_score": round(float(df["liability_score"].mean()), 3),
        "mean_pairwise_identity": round(mean_identity(df), 4),
        "note": note,
    }
    flog = d / "filter.log"
    if not flog.exists() and disp == "baseline":
        flog = ROOT / "results/base/run.log"
    if flog.exists():
        m = re.search(r"filtering completed successfully in ([\d.]+)s",
                      flog.read_text(encoding="utf-8", errors="replace").replace("\r", "\n"))
        row["filter_wall_s"] = float(m.group(1)) if m else np.nan
    frows.append(row)

fdf = pd.DataFrame(frows)
fdf.to_csv(RESULTS / "filtering_summary.csv", index=False)
print("\nwrote results/filtering_summary.csv")
print(fdf.to_string(index=False))

# ---------------- 3. Markdown 表格 ----------------
lines = ["# 结果汇总表（由 scripts/analyze.py 生成）", ""]
lines += ["## 表 1 设计参数实验与基线", "",
          "| 实验 | 子集 | n | steps | mean ipTM | mean 氢键 | mean ΔSASA | mean RMSD | design(s) | folding(s) | analysis(s) | total(s) |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
for _, r in metrics_df.iterrows():
    lines.append(
        f"| {r['experiment']} | {r['subset']} | {r['n_selected']} | {int(r['sampling_steps'])} | "
        f"{r['mean_design_to_target_iptm']:.3f} | {r['mean_plip_hbonds_refolded']:.2f} | "
        f"{r['mean_delta_sasa_refolded']:.1f} | {r['mean_filter_rmsd']:.2f} | "
        f"{r['design_s']:.1f} | {r['folding_s']:.1f} | {r['analysis_s']:.1f} | {r['total_s']:.0f} |"
    )
lines += ["", "## 表 2 筛选策略对照（同一 16 候选池）", "",
          "| 策略 | budget | alpha | n | mean ipTM | mean 氢键 | mean ΔSASA | mean RMSD | mean liability | 平均两两序列同一性 | filtering(s) |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
for _, r in fdf.iterrows():
    lines.append(
        f"| {r['strategy']} | {r['budget']} | {r['alpha']} | {r['n_selected']} | "
        f"{r['mean_design_to_target_iptm']:.3f} | {r['mean_plip_hbonds_refolded']:.2f} | "
        f"{r['mean_delta_sasa_refolded']:.1f} | {r['mean_filter_rmsd']:.2f} | "
        f"{r['mean_liability_score']:.1f} | {r['mean_pairwise_identity']:.4f} | "
        f"{r.get('filter_wall_s', float('nan')):.1f} |"
    )
(RESULTS / "summary_tables.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("wrote results/summary_tables.md")

# ---------------- 4. 图 1：steps vs 质量与开销 ----------------
sel = metrics_df[metrics_df["subset"].str.startswith("all")]
if HAS_MPL and len(sel) >= 2:
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.5))
    metric_panels = [
        ("mean_design_to_target_iptm", "mean ipTM (all designs)"),
        ("mean_plip_hbonds_refolded", "mean interface H-bonds"),
        ("mean_delta_sasa_refolded", "mean ΔSASA (A^2)"),
        ("mean_filter_rmsd", "mean filter RMSD (A)"),
        ("mean_liability_score", "mean liability score"),
    ]
    labels = [f"{r['experiment']}\n(n={r['n_designs']}, steps={int(r['sampling_steps'])})"
              for _, r in sel.iterrows()]
    for ax, (col, title) in zip(axes.flat, metric_panels):
        vals = sel[col].astype(float).values
        ax.bar(range(len(vals)), vals, color="#4C72B0")
        ax.set_xticks(range(len(vals)))
        ax.set_xticklabels(labels, fontsize=8)
        ax.set_title(title, fontsize=10)
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.2f}" if v < 100 else f"{v:.0f}", ha="center", va="bottom", fontsize=8)
        ax.grid(axis="y", alpha=0.3)
    # last panel: stacked compute time
    ax = axes.flat[5]
    step_cols = [f"{s}_s" for s in STEP_ORDER]
    bottom = np.zeros(len(sel))
    colors = ["#4C72B0", "#55A868", "#C44E52", "#8172B2", "#CCB974"]
    for c, colr in zip(step_cols, colors):
        vals = sel[c].fillna(0).astype(float).values
        ax.bar(range(len(sel)), vals, bottom=bottom, label=c.replace("_s", ""), color=colr)
        bottom += vals
    ax.set_xticks(range(len(sel)))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_title("compute time (s, stacked by step)", fontsize=10)
    ax.legend(fontsize=7, loc="upper left")
    ax.grid(axis="y", alpha=0.3)
    fig.suptitle("Design parameter comparison: sampling steps vs quality and compute cost", fontsize=12)
    fig.tight_layout()
    fig.savefig(FIG / "fig_steps_quality_cost.png", dpi=160)
    plt.close(fig)
    print("wrote fig_steps_quality_cost.png")

# ---------------- 5. 图 2：筛选策略权衡 ----------------
if HAS_MPL and len(fdf) >= 2:
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
    x = fdf["mean_pairwise_identity"].astype(float).values
    y = fdf["mean_design_to_target_iptm"].astype(float).values
    ax = axes[0]
    ax.scatter(x, y, color="#C44E52", s=60)
    for i, s in enumerate(fdf["strategy"].values):
        ax.annotate(s, (x[i], y[i]), fontsize=7, xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("mean pairwise sequence identity (lower = more diverse)")
    ax.set_ylabel("mean ipTM")
    ax.set_title("quality vs sequence diversity")
    ax.grid(alpha=0.3)
    for ax, col, title in [
        (axes[1], "mean_plip_hbonds_refolded", "mean interface H-bonds"),
        (axes[2], "mean_delta_sasa_refolded", "mean ΔSASA (A^2)"),
    ]:
        vals = fdf[col].astype(float).values
        ax.bar(range(len(vals)), vals, color="#55A868")
        ax.set_xticks(range(len(vals)))
        ax.set_xticklabels(fdf["strategy"].values, rotation=30, ha="right", fontsize=8)
        ax.set_title(title, fontsize=10)
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=7)
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle("Filtering strategy comparison on the same 16-design candidate pool", fontsize=12)
    fig.tight_layout()
    fig.savefig(FIG / "fig_filtering_tradeoff.png", dpi=160)
    plt.close(fig)
    print("wrote fig_filtering_tradeoff.png")
