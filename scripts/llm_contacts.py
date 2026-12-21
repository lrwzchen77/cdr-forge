#!/usr/bin/env python3
"""Compute target-chain contact residues of candidate antibody-antigen complexes.

Used as a mechanism check for the LLM epitope-constrained design run:
what fraction of target residues contacted by each designed antibody fall in
the pre-specified PD-L1 epitope (7UXQ label_seq_id 37..41, 49, 59, 96..108)?

Usage:
  python scripts/llm_contacts.py <cif_dir> <output_csv>
"""
import csv
import sys
from pathlib import Path

import numpy as np
from Bio.PDB import MMCIFParser

EPITOPE = set(range(37, 42)) | {49, 59} | set(range(96, 109))
CUTOFF = 5.0


def contacts(path: Path):
    s = MMCIFParser(QUIET=True).get_structure("x", str(path))[0]
    if "A" not in s:
        raise ValueError(f"no chain A in {path}")
    tgt_res = [r for r in s["A"] if r.id[0] == " "]
    nums = [r.id[1] for r in tgt_res]
    # Candidate refold CIFs renumber chain A 2..128 for the 127-residue target;
    # map back to original 7UXQ label_seq_id 1..127.
    offset = nums[0] - 1 if nums[0] > 1 else 0
    tgt_atoms, tgt_labels = [], []
    for r in tgt_res:
        for a in r:
            if a.element != "H":
                tgt_atoms.append(a.get_coord())
                tgt_labels.append((r.id[1] - offset, r.get_resname()))
    tgt_xyz = np.asarray(tgt_atoms, dtype=float)
    hit = {}
    for c in s:
        if c.id == "A":
            continue
        for r in c:
            if r.id[0] != " ":
                continue
            for a in r:
                if a.element == "H":
                    continue
                d = np.linalg.norm(tgt_xyz - a.get_coord(), axis=1)
                for idx in np.where(d < CUTOFF)[0]:
                    lab = tgt_labels[idx][0]
                    hit[lab] = min(hit.get(lab, 99.0), float(d[idx]))
    hit_ids = sorted(hit)
    epi_hit = [i for i in hit_ids if i in EPITOPE]
    return {
        "file": path.name,
        "n_target_contacts": len(hit_ids),
        "n_epitope_contacts": len(epi_hit),
        "fraction_in_epitope": len(epi_hit) / len(hit_ids) if hit_ids else float("nan"),
        "contact_labels": ";".join(map(str, hit_ids)),
        "epitope_contact_labels": ";".join(map(str, epi_hit)),
    }


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: llm_contacts.py <cif_dir> <output_csv>")
    cif_dir, out_csv = Path(sys.argv[1]), Path(sys.argv[2])
    rows = [contacts(p) for p in sorted(cif_dir.glob("*.cif"))]
    if not rows:
        raise SystemExit(f"no CIF files in {cif_dir}")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    fracs = [r["fraction_in_epitope"] for r in rows]
    n_epi = [r["n_epitope_contacts"] for r in rows]
    print(f"files={len(rows)} mean_fraction_in_epitope={np.nanmean(fracs):.3f} "
          f"mean_epitope_contacts={np.nanmean(n_epi):.2f}")
    print("wrote", out_csv)


if __name__ == "__main__":
    main()
