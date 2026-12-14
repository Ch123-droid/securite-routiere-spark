"use client";
import { Card } from "./ui";

const REQ = [
  ["ok", "Dataset et problématique", "Statistiques des accidents 2021-2024 (data.gov.ma, thématique Sécurité routière). Question décisionnelle : la hausse des accidents fait-elle plus de morts, où agir, que prévoir ?", "Accueil · Volume vs gravité"],
  ["ok", "Collecte des données", "Fusion des 4 fichiers XLSX en une table propre, avec 28 contrôles de cohérence. Lien de la fiche à renseigner dans le README et le rapport.", "Pipeline Spark · Qualité des données"],
  ["ok", "Traitement en temps réel", "Flux simulé (1 fichier JSON par année et zone) consommé par Spark Structured Streaming, en micro-lots.", "Pipeline Spark · Micro-lots traités"],
  ["ok", "Prétraitement avec Spark SQL", "Validation (valeurs négatives, cohérence, doublons), quarantaine, couches bronze/silver/gold, agrégations et fonctions de fenêtre.", "Pipeline Spark · Explorateur Spark SQL"],
  ["ok", "Machine learning avec Spark MLlib", "Régression linéaire (3 variantes + baseline) validée en leave-one-out, KMeans, projections avec intervalles à 95 %.", "Modèle ML · Projections"],
  ["ok", "Application avec backend Spark", "API FastAPI qui exécute Spark SQL et le modèle MLlib à chaque requête ; interface Next.js ; simulateur « et si… ».", "Simulateur · tout le tableau de bord"],
  ["ok", "Restitution et aide à la décision", "Lecture décisionnelle sur chaque écran, décomposition volume/gravité, recommandations et limites explicites.", "Volume vs gravité · Modèle ML"],
  ["part", "Bonus Databricks", "Code adapté (Delta, serverless) et notebook fourni, mais pas encore exécuté sur Databricks : à valider avant la soutenance.", "Notebook, README"],
] as const;

export default function Conformite() {
  return (<div className="grid">
    <Card title="Exigences du contrôle" sub="Chaque ligne indique où la voir dans l'application">
      {REQ.map(([st, t, d, w]) => (<div className="req" key={t}><div className={`ok ${st === "part" ? "part" : ""}`} aria-label={st === "ok" ? "Réalisé" : "À valider"}>{st === "ok" ? "✓" : "!"}</div>
        <div><h4>{t}</h4><p>{d}</p><p style={{ color: "var(--ink)" }}>À voir : {w}</p></div></div>))}</Card>
    <Card title="Livrables" sub="Contenu de l'archive"><p style={{ margin: 0 }}>Code source (src, api, frontend) · notebook exécuté · données brutes et scripts de collecte · rapport (docs/RAPPORT.md) · instructions de lancement (README).</p></Card>
  </div>);
}
