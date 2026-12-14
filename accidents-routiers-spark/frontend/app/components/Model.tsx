"use client";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { C, Card, Table, Tip, fmt } from "./ui";

export default function Model({ ml }: any) {
  const m = ml.modele, km = ml.kmeans;
  const det = ml.detail_loo.map((d: any) => ({ ...d, lab: `${String(d.annee).slice(2)} ${d.zone.startsWith("Agglo") ? "Agg." : "Hors"}` }));
  return (<div className="grid">
    <div className="insight warn"><b>Honnêteté statistique.</b> {ml.n_observations} observations seulement : on n'évalue pas avec un R² d'apprentissage (R² = {fmt(m.r2_apprentissage, 2)}, trompeur),
      mais avec une validation <b>leave-one-out</b> : chaque point est prédit par un modèle entraîné sur les 7 autres.</div>
    <div className="grid g2">
      <Card title="Comparaison des modèles (MLlib, leave-one-out)" sub="Erreur sur des observations jamais vues — plus bas = meilleur">
        <Table rows={ml.comparaison} hl={(r: any) => r.retenu} cols={[{ k: "modele", l: "Modèle" }, { k: "rmse", l: "RMSE", f: (v: any) => fmt(v, 0) }, { k: "mae", l: "MAE", f: (v: any) => fmt(v, 0) }, { k: "mape_pct", l: "Erreur moy. %", f: (v: any) => fmt(v, 1) + " %" }]} />
        <p className="muted" style={{ fontSize: 13 }}>Retenu : <b>accidents + zone</b>. Il bat la baseline naïve (RMSE {fmt(ml.comparaison[3].rmse, 0)}) mais de peu : l'essentiel du signal est déjà « chaque zone a sa létalité ». Les modèles plus complexes ne font pas mieux.</p></Card>
      <Card title="Prédit (LOO) vs réel — tués" sub="Chaque barre « prédit » vient d'un modèle qui n'a pas vu cette observation">
        <ResponsiveContainer width="100%" height={300}><BarChart data={det}><CartesianGrid stroke={C.line} vertical={false} />
          <XAxis dataKey="lab" stroke={C.mute} fontSize={11} interval={0} /><YAxis stroke={C.mute} domain={[1000, 2400]} /><Tooltip {...Tip} formatter={(v: any) => fmt(v)} /><Legend />
          <Bar dataKey="tues" name="Réel" fill={C.acc} radius={[5, 5, 0, 0]} /><Bar dataKey="predit_loo" name="Prédit (LOO)" fill={C.hors} radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></Card>
      <Card title="Modèle retenu : coefficients" sub={`tués = constante + a × accidents + b × [hors agglomération] · ${m.ddl_residuel} degrés de liberté`}>
        <Table rows={m.coefficients} cols={[{ k: "nom", l: "Terme" }, { k: "valeur", l: "Coef.", f: (v: any) => fmt(v, 4) }, { k: "erreur_type", l: "Erreur-type", f: (v: any) => fmt(v, 4) },
          { k: "p_value", l: "p-value", f: (v: any) => <span style={{ color: v < 0.05 ? C.good : C.mute, fontWeight: 600 }}>{fmt(v, 3)}</span> }]} />
        <p className="muted" style={{ fontSize: 13 }}>+100 accidents ≈ +{fmt(m.coefficients[1].valeur * 100, 1)} tués (p = {fmt(m.coefficients[1].p_value, 3)}). Être hors agglomération ajoute ≈ {fmt(m.coefficients[2].valeur, 0)} tués à volume égal (p = {fmt(m.coefficients[2].p_value, 3)}). R² ajusté = {fmt(m.r2_ajuste, 2)} (descriptif).</p></Card>
      <Card title="Clustering KMeans (MLlib)" sub={`Variables standardisées : ${km.variables.join(", ")}`}>
        <div className="chips">{Object.entries(km.silhouette_par_k).map(([k, s]: any) => <span key={k} className={`chip ${+k === km.k_retenu ? "on" : ""}`}>k = {k} · silhouette {fmt(s, 2)}</span>)}</div>
        <Table rows={km.profils} cols={[{ k: "profil", l: "Profil" }, { k: "n", l: "n" }, { k: "letalite_moy", l: "Létalité", f: (v: any) => fmt(v, 2) }, { k: "graves_moy", l: "Graves/100", f: (v: any) => fmt(v, 1) }, { k: "zones", l: "Zones", f: (v: any) => v.join(", ") }]} />
        <p className="muted" style={{ fontSize: 13 }}>{km.clusters_purs_par_zone ? "Les clusters coïncident exactement avec les zones : le clustering confirme deux régimes de risque distincts, il n'en découvre pas de nouveau." : "Les clusters ne coïncident pas exactement avec les zones."}</p></Card>
    </div>
    <Card title="Limites"><ul className="lim">{ml.limites.map((l: string, i: number) => <li key={i}>{l}</li>)}</ul></Card>
  </div>);
}
