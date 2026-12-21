#!/usr/bin/env python3
"""Summarize LLM-guided filtering-strategy grid and compute a shared utility.

Reads:
  results/base/all_designs_metrics.csv, results/adv_steps50/all_designs_metrics.csv,
  results/adv_steps200/all_designs_metrics.csv  (reference pools)
  results/llm_filter/<pool>/<strategy>/final_designs_metrics_6.csv  (selected sets)

Writes:
  results/llm_filter_summary.csv
  results/llm_filter_summary.md

Utility U (pre-registered): within each pool, map each of five metrics to an
empirical percentile in [1/N, 1] with higher = better (ipTM, H-bonds, dSASA;
invert RMSD and liability). U is the mean of these 5 percentiles over selected
designs. It balances interface confidence, contact complementarity, structure
consistency and liability risk without mixing raw units.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

POOLS = {
    "base": ("results/base/all_designs_metrics.csv", 16),
    "steps50": ("results/adv_steps50/all_designs_metrics.csv", 8),
    "steps200": ("results/adv_steps200/all_designs_metrics.csv", 8),
}
METRICS = [
    ("design_to_target_iptm", True),
    ("plip_hbonds_refolded", True),
    ("delta_sasa_refolded", True),
    ("filter_rmsd", False),
    ("liability_score", False),
]
STRATEGIES = [f"a{a}_w{w}" for a in ["0.001", "0.5", "1.0"] for w in ["1", "0.5", "0.25"]]


def pct_score(value: float, ref: np.ndarray, higher_better: bool) -> float:
    if higher_better:
        return float((ref <= value).sum() / len(ref))
    return float((ref >= value).sum() / len(ref))


def pairwise_identity(df: pd.DataFrame) -> float:
    col = "designed_sequence" if "designed_sequence" in df.columns else "sequence"
    seqs = [str(s) for s in df[col].dropna() if str(s)]
    if len(seqs) < 2:
        return float("nan")
    vals = []
    for i in range(len(seqs)):
        for j in range(i + 1, len(seqs)):
            a, b = seqs[i], seqs[j]
            n = max(len(a), len(b))
            vals.append(sum(x == y for x, y in zip(a.ljust(n), b.ljust(n))) / n)
    return float(np.mean(vals))


def main():
    rows = []
    for pool, (ref_rel, n_ref) in POOLS.items():
        ref = pd.read_csv(ROOT / ref_rel)
        pct_ref = {m: ref[m].to_numpy(float) for m, _ in METRICS}
        for strat in STRATEGIES:
            f = RES / "llm_filter" / pool / strat / "final_designs_metrics_6.csv"
            if not f.exists():
                print("MISSING", f)
                continue
            sel = pd.read_csv(f)
            design_scores = []
            for _, r in sel.iterrows():
                design_scores.append(np.mean([
                    pct_score(float(r[m]), pct_ref[m], higher)
                    for m, higher in METRICS
                ]))
            row = {
                "pool": pool,
                "strategy": strat,
                "n_selected": len(sel),
                "utility_U": float(np.mean(design_scores)),
                "mean_iptm": float(sel["design_to_target_iptm"].mean()),
                "mean_hbonds": float(sel["plip_hbonds_refolded"].mean()),
                "mean_dsasa": float(sel["delta_sasa_refolded"].mean()),
                "mean_rmsd": float(sel["filter_rmsd"].mean()),
                "mean_liability": float(sel["liability_score"].mean()),
                "mean_pairwise_identity": pairwise_identity(sel),
                "ids": ";".join(sorted(str(x) for x in sel["id"].tolist())),
            }
            rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(RES / "llm_filter_summary.csv", index=False)
    if df.empty:
        print("no results")
        return

    lines = ["# LLM 筛选策略对照汇总（自动生成）", "",
             "统一效用 U：池内五指标（ipTM、氢键、ΔSASA 越高越好；RMSD、liability 越低越好）的经验百分位均值，"
             "先按候选池归一化再对入选候选求均值。", ""]
    for pool in POOLS:
        sub = df[df["pool"] == pool].sort_values("utility_U", ascending=False)
        if sub.empty:
            continue
        lines += [f"## {pool}（参考池 n={POOLS[pool][1]}，选择集 n=6）", "",
                  "| 策略 | U | ipTM | 氢键 | ΔSASA | RMSD | liability | 两两同一性 |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for _, r in sub.iterrows():
            lines.append(f"| {r['strategy']} | {r['utility_U']:.4f} | {r['mean_iptm']:.3f} | "
                         f"{r['mean_hbonds']:.2f} | {r['mean_dsasa']:.1f} | {r['mean_rmsd']:.2f} | "
                         f"{r['mean_liability']:.1f} | {r['mean_pairwise_identity']:.4f} |")
        best = sub.iloc[0]
        lines += ["", f"- 该池网格内最优 U：`{best['strategy']}`（U={best['utility_U']:.4f}）；"
                  f"默认基线 `a0.001_w1`：U={sub[sub['strategy']=='a0.001_w1']['utility_U'].iloc[0]:.4f}。", ""]
    # cross-pool summary
    pivot = df.pivot_table(index="strategy", columns="pool", values="utility_U")
    pivot["mean_U"] = pivot.mean(axis=1)
    lines += ["## 跨池平均 U", "", pivot.sort_values("mean_U", ascending=False).round(4).to_string(), ""]
    (RES / "llm_filter_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", RES / "llm_filter_summary.csv", RES / "llm_filter_summary.md")


if __name__ == "__main__":
    main()
