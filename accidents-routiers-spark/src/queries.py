"""Requêtes Spark SQL nommées (couche gold) - utilisées par le pipeline, l'API et le notebook."""
from .common import read_table

GOLD_SELECT = """
SELECT annee, zone, accidents, tues, blesses_graves, blesses_legers, victimes,
       ROUND(tues * 100.0 / NULLIF(accidents, 0), 3)            AS letalite_100,
       ROUND(blesses_graves * 100.0 / NULLIF(accidents, 0), 3)  AS graves_100,
       ROUND(victimes * 1.0 / NULLIF(accidents, 0), 3)          AS victimes_par_accident,
       ROUND((accidents - LAG(accidents) OVER (PARTITION BY zone ORDER BY annee)) * 100.0
             / NULLIF(LAG(accidents) OVER (PARTITION BY zone ORDER BY annee), 0), 2) AS var_accidents_pct,
       ROUND((tues - LAG(tues) OVER (PARTITION BY zone ORDER BY annee)) * 100.0
             / NULLIF(LAG(tues) OVER (PARTITION BY zone ORDER BY annee), 0), 2)      AS var_tues_pct
FROM silver_accidents
ORDER BY annee, zone
"""

NAMED = {
    "evolution_annuelle": (
        "Évolution nationale : volume, victimes et létalité par année",
        """
        SELECT annee,
               SUM(accidents) AS accidents, SUM(tues) AS tues,
               SUM(blesses_graves) AS blesses_graves, SUM(victimes) AS victimes,
               ROUND(SUM(tues) * 100.0 / SUM(accidents), 2) AS letalite_100,
               ROUND((SUM(accidents) - LAG(SUM(accidents)) OVER (ORDER BY annee)) * 100.0
                     / LAG(SUM(accidents)) OVER (ORDER BY annee), 1) AS var_accidents_pct,
               ROUND((SUM(tues) - LAG(SUM(tues)) OVER (ORDER BY annee)) * 100.0
                     / LAG(SUM(tues)) OVER (ORDER BY annee), 1) AS var_tues_pct
        FROM gold_zone GROUP BY annee ORDER BY annee
        """,
    ),
    "part_hors_agglo": (
        "Hors agglomération : part des accidents vs part des tués",
        """
        SELECT annee,
               ROUND(100.0 * SUM(CASE WHEN zone = 'Hors agglomération' THEN accidents END) / SUM(accidents), 1) AS part_accidents_pct,
               ROUND(100.0 * SUM(CASE WHEN zone = 'Hors agglomération' THEN tues END) / SUM(tues), 1)          AS part_tues_pct,
               ROUND(MAX(CASE WHEN zone = 'Hors agglomération' THEN letalite_100 END)
                     / MAX(CASE WHEN zone = 'Agglomération' THEN letalite_100 END), 2)                          AS ratio_letalite
        FROM gold_zone GROUP BY annee ORDER BY annee
        """,
    ),
    "decomposition_volume_gravite": (
        "Pourquoi les tués ont varié : effet VOLUME (plus d'accidents) vs effet GRAVITÉ (taux de létalité)",
        """
        WITH b AS (SELECT MIN(annee) a0, MAX(annee) a1 FROM gold_zone),
        d AS (
          SELECT x.zone, x.annee AS annee0, y.annee AS annee1,
                 y.tues - x.tues AS delta_tues,
                 (y.accidents - x.accidents) * (x.tues * 1.0 / x.accidents)  AS effet_volume,
                 y.accidents * (y.tues * 1.0 / y.accidents - x.tues * 1.0 / x.accidents) AS effet_gravite
          FROM gold_zone x JOIN gold_zone y ON x.zone = y.zone
          JOIN b ON x.annee = b.a0 AND y.annee = b.a1
        )
        SELECT zone, annee0, annee1, delta_tues,
               ROUND(effet_volume, 0) AS effet_volume, ROUND(effet_gravite, 0) AS effet_gravite
        FROM d
        UNION ALL
        SELECT 'Total', MIN(annee0), MIN(annee1), SUM(delta_tues),
               ROUND(SUM(effet_volume), 0), ROUND(SUM(effet_gravite), 0) FROM d
        """,
    ),
    "gravite_blesses": (
        "Blessés graves pour 100 accidents, par zone (signal d'alerte en agglomération)",
        """
        SELECT annee, zone, blesses_graves, graves_100, letalite_100
        FROM gold_zone ORDER BY zone, annee
        """,
    ),
    "classement_risque": (
        "Classement des couples (année, zone) par létalité",
        """
        SELECT RANK() OVER (ORDER BY letalite_100 DESC) AS rang, annee, zone, accidents, tues, letalite_100
        FROM gold_zone ORDER BY rang
        """,
    ),
}


def register(spark):
    read_table(spark, "gold_zone").createOrReplaceTempView("gold_zone")


def run_named(spark, name):
    register(spark)
    titre, sql = NAMED[name]
    rows = [r.asDict() for r in spark.sql(sql).collect()]
    return {"name": name, "title": titre, "sql": " ".join(sql.split()), "rows": rows}
