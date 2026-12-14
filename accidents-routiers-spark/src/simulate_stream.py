"""Simulation du flux : un (année, zone) arrive à chaque micro-lot (fichier JSON déposé dans data/stream_input)."""
import json
import shutil
import time

import pandas as pd

from .common import CSV_LONG, STREAM_IN


def reset_input():
    if STREAM_IN.exists():
        shutil.rmtree(STREAM_IN, ignore_errors=True)
    STREAM_IN.mkdir(parents=True, exist_ok=True)


def _drop(name: str, record: dict):
    tmp = STREAM_IN.parent / f".{name}.tmp"
    tmp.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(STREAM_IN / name)  # dépôt atomique


def simulate(delay: float = 3.0, inject_bad: bool = False, log=print):
    """Dépose 8 lots (+2 lots corrompus si inject_bad) avec `delay` secondes entre chaque."""
    df = pd.read_csv(CSV_LONG).sort_values(["annee", "zone"])
    n = 0
    for _, r in df.iterrows():
        n += 1
        rec = {
            "annee": int(r.annee), "zone": r.zone, "total_accidents": int(r.total_accidents),
            "tues": int(r.tues), "blesses_graves": int(r.blesses_graves),
            "blesses_legers": int(r.blesses_legers), "total_victimes": int(r.total_victimes),
        }
        _drop(f"lot_{n:03d}_{r.annee}_{'agglo' if r.zone.startswith('Agglo') else 'hors'}.json", rec)
        log(f"[flux] lot {n} déposé : {r.annee} / {r.zone}")
        if inject_bad and n == 3:  # enregistrements volontairement faux pour démontrer le contrôle qualité
            n += 1
            _drop(f"lot_{n:03d}_corrompu_incoherent.json", {
                "annee": 2022, "zone": "Agglomération ", "total_accidents": 91635, "tues": 1629,
                "blesses_graves": 7990, "blesses_legers": 119133, "total_victimes": 999999})
            n += 1
            _drop(f"lot_{n:03d}_corrompu_negatif.json", {
                "annee": 2023, "zone": "Hors agglomération", "total_accidents": -5, "tues": 10,
                "blesses_graves": 1, "blesses_legers": 1, "total_victimes": 12})
            log("[flux] 2 lots corrompus injectés (test du contrôle qualité)")
        time.sleep(delay)
    return n
