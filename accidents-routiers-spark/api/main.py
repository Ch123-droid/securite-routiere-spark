"""Backend FastAPI : toutes les données servies par l'interface sont calculées par Spark (Spark SQL + MLlib)."""
import os
import subprocess
import sys
import threading
import time

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pyspark.ml import PipelineModel
from pyspark.sql import functions as F

from src.common import OUT, ROOT, get_spark, read_json, read_table, table_exists
from src.ml import MODEL_PATH
from src.queries import NAMED, run_named

app = FastAPI(title="Accidents routiers Maroc - API Spark")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_lock = threading.Lock()   # une requête Spark à la fois (session locale partagée)
_spark = None
_proc = None
_model_cache = {"mtime": None, "model": None}


def _model():
    """Charge le PipelineModel MLlib une seule fois (rechargé si le pipeline est relancé)."""
    f = OUT / "ml_results.json"
    mt = f.stat().st_mtime if f.exists() else None
    if _model_cache["model"] is None or _model_cache["mtime"] != mt:
        _model_cache.update(model=PipelineModel.load(MODEL_PATH), mtime=mt)
    return _model_cache["model"]


def spark():
    global _spark
    if _spark is None:
        _spark = get_spark("api-accidents")
        _spark.sparkContext.setLogLevel("ERROR")
    return _spark


def _need_gold():
    if not table_exists(spark(), "gold_zone"):
        raise HTTPException(409, "Couche gold absente : lancez le pipeline (bouton « Lancer le pipeline » ou python -m src.run_all).")


@app.on_event("startup")
def warmup():
    """Démarre la JVM Spark et exécute une requête à blanc pour que la première page s'affiche vite."""
    def _w():
        try:
            with _lock:
                if table_exists(spark(), "gold_zone"):
                    run_named(spark(), "evolution_annuelle")
                    if (OUT / "models" / "lr_tues").exists():
                        _model()
        except Exception as e:  # ne jamais empêcher l'API de démarrer
            print("warmup:", e)
    threading.Thread(target=_w, daemon=True).start()


@app.get("/api/health")
def health():
    return {"ok": True, "spark_version": spark().version, "master": spark().sparkContext.master}


@app.get("/api/gold")
def gold():
    with _lock:
        _need_gold()
        rows = read_table(spark(), "gold_zone").orderBy("annee", "zone").collect()
        return {"rows": [r.asDict() for r in rows]}


@app.get("/api/sql")
def sql_catalog():
    return [{"name": k, "title": v[0]} for k, v in NAMED.items()]


@app.get("/api/sql/{name}")
def sql_named(name: str):
    if name not in NAMED:
        raise HTTPException(404, "Requête inconnue")
    with _lock:
        _need_gold()
        return run_named(spark(), name)


@app.get("/api/ml")
def ml():
    r = read_json("ml_results.json")
    if not r or "erreur" in r:
        raise HTTPException(409, "Résultats ML absents : lancez le pipeline.")
    return r


def _tail(n=15):
    f = OUT / "pipeline.log"
    return "\n".join(f.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]) if f.exists() else ""


@app.get("/api/stream")
def stream():
    """Suivi du pipeline : lu dans le journal écrit par Structured Streaming (léger, sans requête Spark pendant le flux)."""
    log = read_json("stream_log.json", [])
    state = read_json("pipeline_state.json", {})
    tables = {"bronze_accidents": sum(l["recus"] for l in log), "silver_accidents": log[-1]["silver_total"] if log else 0,
              "quarantine_accidents": sum(l["rejetes"] for l in log), "gold_zone": log[-1]["silver_total"] if log else 0}
    alive = bool(_proc and _proc.poll() is None)
    # Un pipeline lancé depuis un terminal (python -m src.run_all) est aussi suivi, via pipeline_state.json
    fresh = bool(state.get("running")) and (time.time() - os.path.getmtime(OUT / "pipeline_state.json")) < 300
    error = None
    if _proc and _proc.poll() not in (None, 0):
        error = {"code": _proc.poll(), "log": _tail()}
    return {"log": log, "tables": tables, "state": state, "quality": read_json("quality_collect.json", {}),
            "running": alive or fresh, "error": error, "log_tail": _tail(6) if alive else "",
            "quarantine": [r for l in log for r in l.get("rejets", [])]}


@app.post("/api/pipeline/run")
def pipeline_run(delay: float = 2.0, inject_bad: bool = True):
    global _proc
    if _proc and _proc.poll() is None:
        raise HTTPException(409, "Le pipeline est déjà en cours.")
    OUT.mkdir(parents=True, exist_ok=True)
    logf = open(OUT / "pipeline.log", "w", encoding="utf-8")
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "PYSPARK_PYTHON": sys.executable}
    cmd = [sys.executable, "-u", "-m", "src.run_all", "--delay", str(delay)] + (["--inject-bad"] if inject_bad else [])
    _proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env)
    return {"started": True}


class Scenario(BaseModel):
    delta_acc_agglo: float = Field(0, ge=-50, le=100, description="Variation % des accidents en agglomération vs dernière année")
    delta_acc_hors: float = Field(0, ge=-50, le=100)
    gain_gravite_agglo: float = Field(0, ge=0, le=50, description="Réduction % de la létalité grâce à des mesures")
    gain_gravite_hors: float = Field(0, ge=0, le=50)


@app.post("/api/simulate")
def simulate(s: Scenario):
    m = read_json("ml_results.json")
    if not m or "erreur" in m:
        raise HTTPException(409, "Modèle absent : lancez le pipeline.")
    mod = m["modele"]
    with _lock:
        _need_gold()
        sp = spark()
        pm = _model()
        last = read_table(sp, "gold_zone").agg(F.max("annee")).first()[0]
        base = {r["zone"]: r for r in read_table(sp, "gold_zone").filter(F.col("annee") == last).collect()}
        moves = {"Agglomération": (s.delta_acc_agglo, s.gain_gravite_agglo), "Hors agglomération": (s.delta_acc_hors, s.gain_gravite_hors)}
        recs = []
        for z, r in base.items():
            hors = 1.0 if z == "Hors agglomération" else 0.0
            recs.append((z, "reference", float(r["accidents"]), hors))
            recs.append((z, "scenario", float(r["accidents"]) * (1 + moves[z][0] / 100), hors))
        df = sp.createDataFrame(recs, "zone string, cas string, accidents double, hors double") \
            .withColumn("acc_x_hors", F.col("accidents") * F.col("hors")).withColumn("tues", F.lit(0.0))
        pred = {(r["zone"], r["cas"]): r for r in pm.transform(df).collect()}
    inv, zones, tot = np.array(mod["xtx_inv"]), [], {"reference": 0.0, "scenario": 0.0, "actuel": 0, "acc_s": 0, "acc_r": 0, "bas": 0.0, "haut": 0.0}
    xs = np.zeros(len(inv))
    for z, r in base.items():
        pr, ps = pred[(z, "reference")], pred[(z, "scenario")]
        g = 1 - moves[z][1] / 100
        x = np.array([1.0] + [ps[c] if c in ("accidents", "hors") else ps["accidents"] * ps["hors"] for c in mod["colonnes"]])
        h = mod["t_crit_95"] * np.sqrt(mod["sigma2"] * (1 + x @ inv @ x))
        sc = ps["prediction"] * g
        zones.append({"zone": z, "accidents_actuels": int(r["accidents"]), "accidents_scenario": round(ps["accidents"]),
                      "tues_actuels": int(r["tues"]), "tues_modele_reference": round(pr["prediction"]),
                      "tues_scenario": round(sc), "bas": round(sc - h * g), "haut": round(sc + h * g),
                      "ecart_vs_reference": round(sc - pr["prediction"])})
        tot["reference"] += pr["prediction"]; tot["scenario"] += sc; tot["actuel"] += int(r["tues"])
        tot["acc_s"] += ps["accidents"]; tot["acc_r"] += r["accidents"]
        xs += x
    gm = 1 - np.mean([moves[z][1] for z in base]) / 100
    ht = mod["t_crit_95"] * np.sqrt(mod["sigma2"] * (len(base) + xs @ inv @ xs)) * gm
    return {"annee_reference": int(last), "zones": zones,
            "total": {"accidents_actuels": int(tot["acc_r"]), "accidents_scenario": round(tot["acc_s"]),
                      "tues_actuels": tot["actuel"], "tues_modele_reference": round(tot["reference"]),
                      "tues_scenario": round(tot["scenario"]), "bas": round(tot["scenario"] - ht), "haut": round(tot["scenario"] + ht),
                      "ecart_vs_reference": round(tot["scenario"] - tot["reference"])},
            "note": "Écart calculé par rapport à la prédiction du modèle sans changement (et non au réel), pour comparer des grandeurs de même nature."}
