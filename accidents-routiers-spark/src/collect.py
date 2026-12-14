"""Étape 1 - Collecte : fusion des 4 fichiers XLSX (data.gov.ma) en une table 'longue' propre.

Chaque fichier a la forme : lignes = indicateurs, colonnes = Agglomération / Hors agglomération / Total.
On le transforme en 1 ligne par (année, zone) et on vérifie la cohérence (contrôles sur le fichier source).
"""
import re
from pathlib import Path

import pandas as pd

from .common import CSV_LONG, RAW, write_json

INDICATEURS = {
    "Total Accidents": "total_accidents",
    "Tués": "tues",
    "Blessés Graves": "blesses_graves",
    "Blessés légers": "blesses_legers",
    "Total Victimes": "total_victimes",
}


def collect() -> pd.DataFrame:
    rows, checks = [], []
    for f in sorted(Path(RAW).glob("statistiqes_accidents_*.xlsx")):
        annee = int(re.search(r"(\d{4})", f.name).group(1))
        df = pd.read_excel(f, header=0)
        df.columns = ["indicateur", "Agglomération", "Hors agglomération", "Total"]
        df["indicateur"] = df["indicateur"].astype(str).str.strip()
        df = df.set_index("indicateur")
        for zone in ("Agglomération", "Hors agglomération"):
            rec = {"annee": annee, "zone": zone}
            for lib, col in INDICATEURS.items():
                rec[col] = int(df.loc[lib, zone])
            rows.append(rec)
        for lib in INDICATEURS:  # contrôle : Total = Agglo + Hors agglo
            ok = int(df.loc[lib, "Agglomération"] + df.loc[lib, "Hors agglomération"]) == int(df.loc[lib, "Total"])
            checks.append({"fichier": f.name, "controle": f"Total = Agglo + Hors agglo ({lib})", "ok": bool(ok)})
    out = pd.DataFrame(rows).sort_values(["annee", "zone"]).reset_index(drop=True)
    for _, r in out.iterrows():
        ok = r.tues + r.blesses_graves + r.blesses_legers == r.total_victimes
        checks.append({"fichier": f"{r.annee}/{r.zone}", "controle": "Victimes = Tués + Graves + Légers", "ok": bool(ok)})
    CSV_LONG.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(CSV_LONG, index=False, encoding="utf-8")
    write_json("quality_collect.json", {"lignes": len(out), "controles": checks, "tous_ok": all(c["ok"] for c in checks)})
    return out


if __name__ == "__main__":
    d = collect()
    print(d.to_string(index=False))
    print(f"\n{len(d)} observations -> {CSV_LONG}")
