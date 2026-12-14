# Sécurité routière au Maroc 2021-2024 — Pipeline Apache Spark

Pipeline complet : **fusion XLSX → flux simulé → Structured Streaming → Spark SQL (bronze/silver/gold) → MLlib → API FastAPI (Spark) → dashboard Next.js**.
Jeu de données : data.gov.ma, thématique *Sécurité routière* — fiche : `<< lien de la fiche >>`.

## Prérequis
- Python 3.10+ (testé 3.12) · **Java 17 ou 21** (`java -version`) · Node.js 18+ (testé 22)
- Windows : PySpark écrit mal en local sans `winutils` → utilisez **WSL2** ou Databricks (voir plus bas).

## Lancement (3 terminaux)

### 0. Installation (une fois)
```bash
cd accidents-routiers-spark
python -m venv .venv
source .venv/bin/activate            # Windows (WSL) idem ; PowerShell : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd frontend && npm install && cd ..
```

### 1. Exécuter le pipeline Spark (génère les résultats)
```bash
python -m src.run_all --fast --inject-bad     # rapide (~1,5 min) : tous les lots d'un coup
# ou, pour la démo en direct (1 lot toutes les 3 s) :
python -m src.run_all --delay 3 --inject-bad
```
Résultat : `data/lake/` (bronze, silver, quarantine, gold) et `outputs/` (`ml_results.json`, `stream_log.json`, modèle MLlib).
`--inject-bad` ajoute 2 enregistrements corrompus pour montrer la quarantaine.

### 2. Terminal 2 — Backend FastAPI + Spark
```bash
uvicorn api.main:app --port 8000
```
Attendre ~15 s (démarrage de la JVM Spark). Test : http://localhost:8000/api/health · documentation : http://localhost:8000/docs

### 3. Terminal 3 — Interface
```bash
cd frontend
npm run dev          # http://localhost:3000   (ou : npm run build && npm start)
```
Ouvrir http://localhost:3000. L'onglet **Pipeline Spark** permet de relancer le flux en direct (bouton ▶) ; le **Simulateur** interroge le modèle MLlib.

## Notebook
`notebooks/projet_accidents_spark.ipynb` (déjà exécuté, sorties incluses). Pour le relancer :
```bash
pip install jupyter matplotlib
jupyter notebook notebooks/projet_accidents_spark.ipynb
```

## Bonus Databricks (Free Edition)
1. Importer le dossier du projet dans votre Workspace (*Workspace → Create → Git folder*, ou upload du zip puis extraction).
2. Créer un **Volume** (*Catalog → workspace → default → Create → Volume* nommé `accidents`).
3. Ouvrir `notebooks/projet_accidents_spark.ipynb`, attacher le calcul **Serverless**, et dans la cellule 0 décommenter :
   `os.environ["WORK_DIR"] = "/Volumes/workspace/default/accidents"`
4. Exécuter toutes les cellules. Le format de stockage passe automatiquement à **Delta**, et le streaming utilise `trigger(availableNow=True)` (seul mode supporté en serverless).
5. Première cellule si `openpyxl` manque : `%pip install openpyxl scipy` puis redémarrer Python.

> Le chemin local a été testé de bout en bout. Le chemin Databricks est adapté (Delta, serverless, sans `cache()`/`sparkContext`) mais **n'a pas pu être exécuté sur Databricks** : si une cellule échoue, envoyez le message d'erreur.

## Structure
```
src/collect.py          fusion XLSX + contrôles de cohérence
src/simulate_stream.py  flux simulé (1 fichier JSON par micro-lot)
src/pipeline.py         Structured Streaming + validation Spark SQL + médaillon
src/queries.py          requêtes Spark SQL nommées (gold)
src/ml.py               MLlib : régression (leave-one-out), projections, KMeans
src/run_all.py          orchestrateur
api/main.py             FastAPI (calculs Spark)
frontend/               dashboard Next.js (mode sombre, simulateur, pipeline live)
docs/RAPPORT.md         rapport (démarche, résultats, limites)
```

## Dépannage
| Symptôme | Solution |
|---|---|
| `JAVA_HOME is not set` / `Unable to locate a Java Runtime` | Installer Java 17/21 et exporter `JAVA_HOME` |
| Dashboard : « Couche gold absente » (409) | Lancer l'étape 1 ou le bouton ▶ de l'onglet Pipeline |
| Port 8000/3000 occupé | `uvicorn api.main:app --port 8001` + `API_URL=http://127.0.0.1:8001 npm run dev` |
| Première page lente | Normal : démarrage de la JVM (le backend préchauffe Spark au lancement) |
