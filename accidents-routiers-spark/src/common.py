"""Configuration commune : chemins, format de stockage, SparkSession."""
import json
import os
import sys
from pathlib import Path

from pyspark.sql import SparkSession

# Windows : sans ceci Spark cherche 'python3' (introuvable) et se bloque ; on force l'interpréteur du venv
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
# Dossier de travail (données générées). Sur Databricks, pointer vers un Volume : WORK_DIR=/Volumes/<catalog>/<schema>/<volume>/accidents
WORK = Path(os.environ.get("WORK_DIR", ROOT))
RAW = ROOT / "data" / "raw"
CSV_LONG = WORK / "data" / "accidents_long.csv"
STREAM_IN = WORK / "data" / "stream_input"
CHECKPOINT = WORK / "data" / "checkpoints"
LAKE = WORK / "data" / "lake"
OUT = WORK / "outputs"
# Databricks serverless (Free Edition) : pas de cache(), pas de sparkContext, uniquement le trigger availableNow
SERVERLESS = os.environ.get("DATABRICKS_RUNTIME_VERSION", "").startswith("client")

# Parquet en local, Delta sur Databricks (détection automatique, forçable via STORAGE_FORMAT)
FMT = os.environ.get("STORAGE_FORMAT", "delta" if "DATABRICKS_RUNTIME_VERSION" in os.environ else "parquet")

ZONES = ("Agglomération", "Hors agglomération")


def cache(df):
    """cache() sauf sur serverless où il n'est pas supporté."""
    return df if SERVERLESS else df.cache()


def get_spark(app: str = "accidents-routiers-maroc") -> SparkSession:
    if "DATABRICKS_RUNTIME_VERSION" in os.environ:  # la session existe déjà : ne rien reconfigurer
        return SparkSession.builder.getOrCreate()
    return (
        SparkSession.builder.appName(app)
        .master(os.environ.get("SPARK_MASTER", "local[2]"))
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )


def table_path(name: str) -> str:
    return str(LAKE / name)


def read_table(spark, name: str):
    return spark.read.format(FMT).load(table_path(name))


def table_exists(spark, name: str) -> bool:
    p = Path(table_path(name))
    if str(p).startswith("/") and not p.exists():  # évite un avertissement Spark bruyant avant la 1re écriture
        return False
    try:
        read_table(spark, name).limit(1).count()
        return True
    except Exception:
        return False


def write_json(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / (name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    tmp.replace(OUT / name)


def read_json(name: str, default=None):
    p = OUT / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))
