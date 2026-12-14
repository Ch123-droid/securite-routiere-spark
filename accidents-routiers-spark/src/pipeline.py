"""Étapes 2 et 3 - Structured Streaming + prétraitement Spark SQL (architecture médaillon).

 flux JSON --> BRONZE (brut + métadonnées) --> contrôles qualité (Spark SQL)
                                   |--> QUARANTINE (rejets + motif)
                                   '--> SILVER (propre, dédupliqué) --> GOLD (indicateurs, fenêtres SQL)
"""
import time
from datetime import datetime

from pyspark.sql import functions as F
from pyspark.sql.types import LongType, StringType, StructField, StructType

from .common import CHECKPOINT, FMT, SERVERLESS, STREAM_IN, cache, read_json, read_table, table_exists, table_path, write_json
from .queries import GOLD_SELECT

SCHEMA = StructType([
    StructField("annee", LongType()), StructField("zone", StringType()),
    StructField("total_accidents", LongType()), StructField("tues", LongType()),
    StructField("blesses_graves", LongType()), StructField("blesses_legers", LongType()),
    StructField("total_victimes", LongType()),
])

VALIDATION_SQL = """
WITH n AS (
  SELECT *,
         CASE WHEN lower(trim(zone)) LIKE 'hors%'  THEN 'Hors agglomération'
              WHEN lower(trim(zone)) LIKE 'agglo%' THEN 'Agglomération' END AS zone_norm
  FROM batch_bronze
),
j AS (
  SELECT n.*, ROW_NUMBER() OVER (PARTITION BY n.annee, n.zone_norm ORDER BY n._ingest_ts) AS rn,
         (k.annee IS NOT NULL) AS deja_en_silver
  FROM n LEFT JOIN silver_keys k ON n.annee = k.annee AND n.zone_norm = k.zone
)
SELECT *,
  CASE
    WHEN annee IS NULL OR zone_norm IS NULL OR total_accidents IS NULL
         OR tues IS NULL OR blesses_graves IS NULL OR blesses_legers IS NULL OR total_victimes IS NULL
         THEN 'champ_manquant_ou_zone_inconnue'
    WHEN total_accidents <= 0 OR tues < 0 OR blesses_graves < 0 OR blesses_legers < 0 THEN 'valeur_negative_ou_nulle'
    WHEN total_victimes <> tues + blesses_graves + blesses_legers THEN 'incoherence_victimes'
    WHEN tues > total_victimes THEN 'tues_superieur_victimes'
    WHEN deja_en_silver OR rn > 1 THEN 'doublon'
  END AS motif_rejet
FROM j
"""


def _log_batch(entry: dict):
    log = read_json("stream_log.json", [])
    log.append(entry)
    write_json("stream_log.json", log)


def make_process_batch(spark):
    def process_batch(batch_df, batch_id: int):
        t0 = time.time()
        spark = batch_df.sparkSession  # session du micro-lot (clone) : les vues temporaires doivent y vivre
        batch = (batch_df.withColumn("_batch_id", F.lit(batch_id))
                 .withColumn("_ingest_ts", F.current_timestamp()))
        batch = cache(batch)
        n_in = batch.count()
        if n_in == 0:
            return
        # 1) BRONZE : données brutes, jamais modifiées
        batch.write.format(FMT).mode("append").save(table_path("bronze_accidents"))
        # 2) Validation Spark SQL
        batch.createOrReplaceTempView("batch_bronze")
        if table_exists(spark, "silver_accidents"):
            read_table(spark, "silver_accidents").select("annee", "zone").createOrReplaceTempView("silver_keys")
        else:
            spark.createDataFrame([], "annee long, zone string").createOrReplaceTempView("silver_keys")
        checked = cache(spark.sql(VALIDATION_SQL))
        good = checked.filter("motif_rejet IS NULL").select(
            "annee", F.col("zone_norm").alias("zone"),
            F.col("total_accidents").alias("accidents"), "tues", "blesses_graves", "blesses_legers",
            F.col("total_victimes").alias("victimes"), "_batch_id", "_ingest_ts")
        bad = checked.filter("motif_rejet IS NOT NULL").select(
            "annee", "zone", "total_accidents", "tues", "blesses_graves", "blesses_legers",
            "total_victimes", "motif_rejet", "_batch_id", "_ingest_ts")
        # Compteurs et motifs calculés AVANT toute écriture : écrire dans silver invalide le cache de `checked`
        # (silver_keys lit silver) et ferait requalifier les lignes valides en doublons.
        n_good, n_bad = good.count(), bad.count()
        motifs = {r["motif_rejet"]: r["c"] for r in bad.groupBy("motif_rejet").agg(F.count("*").alias("c")).collect()}
        sources = [r["_source_file"] for r in batch.select("_source_file").distinct().collect()]
        rejets = [{k: v for k, v in r.asDict().items() if not k.startswith("_")} for r in bad.limit(20).collect()]
        # 3) QUARANTINE + SILVER
        if n_bad:
            bad.write.format(FMT).mode("append").save(table_path("quarantine_accidents"))
        if n_good:
            good.write.format(FMT).mode("append").save(table_path("silver_accidents"))
        # 4) GOLD : recalcul complet (petit volume) avec fonctions de fenêtre
        silver = read_table(spark, "silver_accidents")
        silver.createOrReplaceTempView("silver_accidents")
        gold = spark.sql(GOLD_SELECT)
        gold.write.format(FMT).mode("overwrite").option("overwriteSchema", "true").save(table_path("gold_zone"))
        total_silver = silver.count()
        _log_batch({
            "batch_id": batch_id, "ts": datetime.now().isoformat(timespec="seconds"),
            "recus": n_in, "valides": n_good, "rejetes": n_bad, "motifs": motifs,
            "silver_total": total_silver, "fichiers": sources, "rejets": rejets, "duree_s": round(time.time() - t0, 2),
        })
        if not SERVERLESS:
            checked.unpersist()
            batch.unpersist()
    return process_batch


def start_stream(spark, live: bool = True):
    """Lance la requête Structured Streaming (lecture fichiers JSON, 1 fichier par micro-lot)."""
    STREAM_IN.mkdir(parents=True, exist_ok=True)
    src = (spark.readStream.schema(SCHEMA).option("maxFilesPerTrigger", 1).json(str(STREAM_IN))
           .withColumn("_source_file", F.col("_metadata.file_name")))
    w = (src.writeStream.foreachBatch(make_process_batch(spark))
         .option("checkpointLocation", str(CHECKPOINT / f"gold_stream_{int(time.time())}")))
    w = w.trigger(processingTime="1 second") if (live and not SERVERLESS) else w.trigger(availableNow=True)
    return w.start()


def wait_until_idle(q, producer_alive, patience: float = 4.0):
    """Attend que le producteur ait fini et que Spark ait consommé tous les lots."""
    idle_since = None
    while True:
        if q.exception():
            raise RuntimeError(f"Le flux Structured Streaming a échoué : {q.exception()}")
        busy = producer_alive() or q.status.get("isDataAvailable") or q.status.get("isTriggerActive")
        if busy:
            idle_since = None
        else:
            idle_since = idle_since or time.time()
            if time.time() - idle_since >= patience:
                return
        time.sleep(0.5)
