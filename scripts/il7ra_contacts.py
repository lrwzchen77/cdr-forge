#!/usr/bin/env python3
"""Target-chain contact residues for IL-7Rα (3UP1 chain A) antibody candidates.

Checks what fraction of IL-7Rα residues contacted by each candidate fall in the
pre-specified IL-7-binding site (3UP1 chain-relative positions 20, 46-48,
66-71, 127-128, 180-182; from the 3DI2 IL-7/IL-7Rα interface).

Usage: python scripts/il7ra_contacts.py <cif_dir> <output_csv>
"""
import csv
import sys
from pathlib import Path

import numpy as np
from Bio.PDB import MMCIFParser

EPITOPE = {20} | {46, 47, 48} | set(range(66, 72)) | {127, 128} | {180, 181, 182}
CUTOFF = 5.0


def contacts(path: Path):
    model = MMCIFParser(QUIET=True).get_structure("x", str(path))[0]
    if "A" not in model:
        raise ValueError(f"no chain A in {path}")
    tgt_res = [r for r in model["A"] if r.id[0] == " "]
    nums = [r.id[1] for r in tgt_res]
    offset = nums[0] - 1  # candidate CIF may renumber 1..N or 2..N+1
    tgt_atoms, tgt_pos = [], []
    for r in tgt_res:
        for a in r:
            if a.element != "H":
                tgt_atoms.append(a.get_coord())
                tgt_pos.append(r.id[1] - offset)
    tgt_xyz = np.asarray(tgt_atoms, dtype=float)
    hit = {}
    for c in model:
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
                    pos = tgt_pos[idx]
                    hit[pos] = min(hit.get(pos, 99.0), float(d[idx]))
    hit_ids = sorted(hit)
    epi_hit = [i for i in hit_ids if i in EPITOPE]
    return {
        "file": path.name,
        "n_target_contacts": len(hit_ids),
        "n_epitope_contacts": len(epi_hit),
        "fraction_in_epitope": len(epi_hit) / len(hit_ids) if hit_ids else float("nan"),
        "contact_positions": ";".join(map(str, hit_ids)),
        "epitope_contact_positions": ";".join(map(str, epi_hit)),
    }


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: il7ra_contacts.py <cif_dir> <output_csv>")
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
