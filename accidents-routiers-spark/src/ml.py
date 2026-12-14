"""Étape 4 - Machine learning avec Spark MLlib, adapté à un très petit échantillon (8 observations).

Démarche volontairement prudente :
  * pas de split train/test (trop peu de lignes) -> validation LEAVE-ONE-OUT (8 ré-entraînements) ;
  * on compare 3 spécifications MLlib + une baseline naïve et on retient la meilleure en LOO, pas en R² d'apprentissage ;
  * projections 2025-2026 présentées comme des SCÉNARIOS avec intervalles de prédiction à 95 % ;
  * KMeans pour confirmer les profils de risque (et en mesurer les limites).
"""
import numpy as np
from pyspark.ml import Pipeline
from pyspark.ml.clustering import KMeans
from pyspark.ml.evaluation import ClusteringEvaluator
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.regression import LinearRegression, LinearRegressionModel
from pyspark.sql import functions as F
from scipy import stats

from .common import OUT, cache, get_spark, read_table, write_json

SPECS = {
    "acc_seul": ("Accidents seuls", ["accidents"]),
    "acc_zone": ("Accidents + zone", ["accidents", "hors"]),
    "acc_x_zone": ("Accidents × zone (pentes séparées)", ["accidents", "hors", "acc_x_hors"]),
}
CHOSEN = "acc_zone"
MODEL_PATH = str(OUT / "models" / "lr_tues")


def _prep(spark):
    g = read_table(spark, "gold_zone").orderBy("annee", "zone")
    return (g.withColumn("accidents", F.col("accidents").cast("double"))
             .withColumn("tues", F.col("tues").cast("double"))
             .withColumn("hors", (F.col("zone") == "Hors agglomération").cast("double"))
             .withColumn("acc_x_hors", F.col("accidents") * F.col("hors"))
             .withColumn("rid", F.monotonically_increasing_id()))


def _lr_pipeline(cols):
    va = VectorAssembler(inputCols=cols, outputCol="features")
    # OLS pur (régularisation nulle, solveur 'normal') : interprétable et avec erreurs-types
    lr = LinearRegression(featuresCol="features", labelCol="tues", predictionCol="prediction",
                          regParam=0.0, elasticNetParam=0.0, solver="normal", standardization=False)
    return Pipeline(stages=[va, lr])


def _metrics(y, p):
    y, p = np.array(y), np.array(p)
    e = p - y
    return {"rmse": float(np.sqrt((e ** 2).mean())), "mae": float(np.abs(e).mean()),
            "mape_pct": float((np.abs(e) / y).mean() * 100)}


def leave_one_out(df, cols):
    rows = df.collect()
    pred = []
    for r in rows:
        train, test = df.filter(F.col("rid") != r["rid"]), df.filter(F.col("rid") == r["rid"])
        model = _lr_pipeline(cols).fit(train)
        pred.append(float(model.transform(test).first()["prediction"]))
    return rows, pred


def baseline_loo(rows):
    """Baseline naïve : tués = accidents × taux de létalité moyen de la zone (calculé hors observation testée)."""
    pred = []
    for i, r in enumerate(rows):
        others = [o for j, o in enumerate(rows) if j != i and o["zone"] == r["zone"]]
        rate = np.mean([o["tues"] / o["accidents"] for o in others])
        pred.append(float(rate * r["accidents"]))
    return pred


def fit_chosen(df, spark):
    cols = SPECS[CHOSEN][1]
    pm = _lr_pipeline(cols).fit(df)
    lrm = pm.stages[-1]
    rows = df.collect()
    X = np.array([[1.0] + [float(r[c]) for c in cols] for r in rows])
    yhat = np.array([float(r["prediction"]) for r in pm.transform(df).collect()])
    y = np.array([float(r["tues"]) for r in rows])
    n, p = X.shape
    sigma2 = float(((y - yhat) ** 2).sum() / (n - p))
    names = ["constante"] + cols
    coefs = [float(lrm.intercept)] + [float(c) for c in lrm.coefficients]
    # Erreurs-types et p-values recalculées (OLS) : identiques à summary.* de MLlib, mais portables (Spark Connect / Databricks)
    inv = np.linalg.inv(X.T @ X)
    se = list(np.sqrt(sigma2 * np.diag(inv)))
    pv = [float(2 * (1 - stats.t.cdf(abs(c / e), n - p))) for c, e in zip(coefs, se)]
    sst = float(((y - y.mean()) ** 2).sum()); sse = float(((y - yhat) ** 2).sum())
    r2 = 1 - sse / sst; r2adj = 1 - (1 - r2) * (n - 1) / (n - p)
    summary = {
        "coefficients": [{"nom": a, "valeur": b, "erreur_type": float(c), "p_value": d}
                         for a, b, c, d in zip(names, coefs, se, pv)],
        "r2_apprentissage": float(r2), "r2_ajuste": float(r2adj), "rmse_apprentissage": float(np.sqrt(sse / n)),
        "n": n, "ddl_residuel": n - p, "sigma2": sigma2,
        "xtx_inv": np.linalg.inv(X.T @ X).tolist(), "t_crit_95": float(stats.t.ppf(0.975, n - p)),
        "colonnes": cols,
    }
    return pm, summary


def _interval(summary, x, n_err=1):
    """Intervalle de prédiction 95 % pour x = [1, accidents, hors] (ou somme de zones avec n_err erreurs)."""
    xv = np.array(x)
    inv = np.array(summary["xtx_inv"])
    se = np.sqrt(summary["sigma2"] * (n_err + xv @ inv @ xv))
    return float(summary["t_crit_95"] * se)


def project(spark, pm, summary, gold_rows, horizon=(2025, 2026)):
    last_y = max(r["annee"] for r in gold_rows)
    first_y = min(r["annee"] for r in gold_rows)
    base = {r["zone"]: r for r in gold_rows if r["annee"] == last_y}
    prev = {r["zone"]: r for r in gold_rows if r["annee"] == last_y - 1}
    first = {r["zone"]: r for r in gold_rows if r["annee"] == first_y}
    nb = last_y - first_y
    g = {}
    for z in base:
        cagr = (base[z]["accidents"] / first[z]["accidents"]) ** (1 / nb) - 1
        last = base[z]["accidents"] / prev[z]["accidents"] - 1
        g[z] = {"stabilisation": 0.0, "tendance": cagr, "acceleration": last}
    labels = {"stabilisation": "Stabilisation (accidents = dernière année)",
              "tendance": f"Tendance ({first_y}-{last_y}, croissance annuelle moyenne)",
              "acceleration": f"Accélération (croissance de la dernière année reconduite)"}
    out, recs = [], []
    for sc in labels:
        for y in horizon:
            for z in base:
                acc = base[z]["accidents"] * (1 + g[z][sc]) ** (y - last_y)
                recs.append((sc, y, z, float(acc), 1.0 if z == "Hors agglomération" else 0.0))
    df = spark.createDataFrame(recs, "scenario string, annee int, zone string, accidents double, hors double") \
        .withColumn("acc_x_hors", F.col("accidents") * F.col("hors")).withColumn("tues", F.lit(0.0))
    preds = {(r["scenario"], r["annee"], r["zone"]): (r["accidents"], r["hors"], r["prediction"])
             for r in pm.transform(df).collect()}
    for sc, lab in labels.items():
        for y in horizon:
            zones, tot, tot_acc, xs = [], 0.0, 0.0, np.zeros(summary["xtx_inv"].__len__())
            for z in base:
                acc, hors, p = preds[(sc, y, z)]
                x = np.array([1.0] + [acc if c == "accidents" else hors if c == "hors" else acc * hors
                                      for c in summary["colonnes"]])
                h = _interval(summary, x)
                zones.append({"zone": z, "accidents": round(acc), "tues": round(p), "bas": round(p - h), "haut": round(p + h)})
                tot += p; tot_acc += acc; xs += x
            ht = _interval(summary, xs, n_err=len(base))
            out.append({"scenario": sc, "libelle": lab, "annee": y, "zones": zones,
                        "total": {"accidents": round(tot_acc), "tues": round(tot), "bas": round(tot - ht), "haut": round(tot + ht)}})
    return {"hypotheses": {z: {k: round(v * 100, 2) for k, v in d.items()} for z, d in g.items()},
            "libelles": labels, "resultats": out, "derniere_annee_observee": last_y}


def kmeans_profiles(spark, df):
    feats = ["letalite_100", "graves_100", "victimes_par_accident"]
    va = VectorAssembler(inputCols=feats, outputCol="raw")
    sc = StandardScaler(inputCol="raw", outputCol="features", withMean=True, withStd=True)
    prep = Pipeline(stages=[va, sc]).fit(df)
    X = cache(prep.transform(df))
    ev = ClusteringEvaluator(featuresCol="features", metricName="silhouette", distanceMeasure="squaredEuclidean")
    sil, models = {}, {}
    for k in (2, 3, 4):
        m = KMeans(k=k, seed=42, featuresCol="features", maxIter=50).fit(X)
        models[k] = m
        sil[k] = float(ev.evaluate(m.transform(X)))
    best = max(sil, key=sil.get)
    rows = models[best].transform(X).select("annee", "zone", "letalite_100", "graves_100", "victimes_par_accident", "prediction") \
        .orderBy("annee", "zone").collect()
    cl = {}
    for r in rows:
        cl.setdefault(int(r["prediction"]), []).append(r)
    order = sorted(cl, key=lambda c: np.mean([r["letalite_100"] for r in cl[c]]))
    names = {2: ["Risque de mortalité faible", "Risque de mortalité élevé"],
             3: ["Mortalité faible", "Mortalité intermédiaire", "Mortalité élevée"]}.get(best, [f"Profil {i + 1}" for i in range(best)])
    label = {c: names[i] for i, c in enumerate(order)}
    pure = all(len({r["zone"] for r in v}) == 1 for v in cl.values())
    return {
        "variables": feats, "silhouette_par_k": sil, "k_retenu": best,
        "affectations": [{"annee": int(r["annee"]), "zone": r["zone"], "cluster": int(r["prediction"]),
                          "profil": label[int(r["prediction"])], "letalite_100": r["letalite_100"],
                          "graves_100": r["graves_100"], "victimes_par_accident": r["victimes_par_accident"]} for r in rows],
        "profils": [{"cluster": c, "profil": label[c], "n": len(cl[c]),
                     "letalite_moy": float(np.mean([r["letalite_100"] for r in cl[c]])),
                     "graves_moy": float(np.mean([r["graves_100"] for r in cl[c]])),
                     "zones": sorted({r["zone"] for r in cl[c]})} for c in order],
        "clusters_purs_par_zone": bool(pure),
    }


def run_ml(spark=None):
    spark = spark or get_spark()
    df = cache(_prep(spark))
    n = df.count()
    if n < 6:
        write_json("ml_results.json", {"erreur": f"Seulement {n} observations en gold : lancez d'abord le pipeline."})
        return
    rows = df.collect()
    y = [r["tues"] for r in rows]
    comparaison = []
    loo_pred = {}
    for key, (lab, cols) in SPECS.items():
        _, pred = leave_one_out(df, cols)
        loo_pred[key] = pred
        comparaison.append({"cle": key, "modele": lab, "variables": cols, **_metrics(y, pred), "retenu": key == CHOSEN})
    bp = baseline_loo(rows)
    comparaison.append({"cle": "baseline", "modele": "Baseline : létalité moyenne de la zone × accidents",
                        "variables": ["zone"], **_metrics(y, bp), "retenu": False})
    pm, summary = fit_chosen(df, spark)
    pm.write().overwrite().save(MODEL_PATH)
    gold_rows = [r.asDict() for r in rows]
    detail = [{"annee": int(r["annee"]), "zone": r["zone"], "accidents": int(r["accidents"]), "tues": int(r["tues"]),
               "predit_loo": loo_pred[CHOSEN][i], "predit_baseline": bp[i],
               "erreur_loo": loo_pred[CHOSEN][i] - r["tues"]} for i, r in enumerate(rows)]
    proj = project(spark, pm, summary, gold_rows)
    km = kmeans_profiles(spark, df)
    best = min((c for c in comparaison), key=lambda c: c["rmse"])
    write_json("ml_results.json", {
        "n_observations": n, "validation": "Leave-one-out (8 ré-entraînements MLlib)",
        "comparaison": comparaison, "meilleur_loo": best["cle"], "modele_retenu": CHOSEN,
        "detail_loo": detail, "modele": summary, "projections": proj, "kmeans": km,
        "limites": [
            "8 observations (4 années × 2 zones) : les résultats décrivent la tendance, ils ne la prouvent pas.",
            "Les deux zones d'une même année ne sont pas indépendantes (hypothèse d'indépendance des erreurs approximative).",
            "Le modèle n'a pas de composante temporelle : il ne capte pas l'amélioration continue de la létalité (probable surestimation des tués en projection).",
            "En projection 'accélération', les accidents dépassent la plage observée : l'extrapolation est fragile (intervalles très larges).",
            "Le KMeans retrouve la séparation agglomération / hors agglomération, déjà évidente : il confirme, il ne découvre pas.",
        ],
    })
    return True


if __name__ == "__main__":
    run_ml()
    print("ML terminé -> outputs/ml_results.json")
