"""Orchestrateur : collecte -> flux simulé + Structured Streaming + Spark SQL -> MLlib.

  python -m src.run_all                  # démo live (3 s entre chaque lot)
  python -m src.run_all --fast           # tout d'un coup (availableNow), pour tester
  python -m src.run_all --inject-bad     # ajoute 2 enregistrements corrompus pour montrer la quarantaine
"""
import argparse
import shutil
import threading
import time
from datetime import datetime

from .collect import collect
from .common import CHECKPOINT, LAKE, OUT, SERVERLESS, STREAM_IN, get_spark, write_json
from .ml import run_ml
from .pipeline import start_stream, wait_until_idle
from .simulate_stream import reset_input, simulate


def state(step, **kw):
    write_json("pipeline_state.json", {"etape": step, "maj": datetime.now().isoformat(timespec="seconds"), **kw})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--inject-bad", action="store_true")
    a = ap.parse_args()

    for p in (LAKE, CHECKPOINT):
        shutil.rmtree(p, ignore_errors=True)
    for f in ("stream_log.json", "ml_results.json"):
        (OUT / f).unlink(missing_ok=True)
    t0 = time.time()
    state("collecte", running=True)
    collect()
    spark = get_spark()
    if not SERVERLESS:
        spark.sparkContext.setLogLevel("ERROR")
    reset_input()

    if a.fast or SERVERLESS:
        state("streaming", running=True)
        simulate(delay=0, inject_bad=a.inject_bad)
        start_stream(spark, live=False).awaitTermination()
    else:
        state("streaming", running=True)
        th = threading.Thread(target=simulate, kwargs={"delay": a.delay, "inject_bad": a.inject_bad}, daemon=True)
        q = start_stream(spark, live=True)
        th.start()
        wait_until_idle(q, th.is_alive)
        q.stop()

    state("machine_learning", running=True)
    run_ml(spark)
    state("termine", running=False, duree_s=round(time.time() - t0, 1))
    print(f"Pipeline terminé en {time.time() - t0:.0f}s -> dossier outputs/")


if __name__ == "__main__":
    main()
