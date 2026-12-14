"use client";
import { Bar, BarChart, CartesianGrid, Cell, Legend, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { C, Card, Table, Tip, fmt } from "./ui";

export default function Volume({ dec }: any) {
  const rows = dec.rows, t = rows[rows.length - 1];
  return (<div className="grid">
    <div className="insight">Entre {t.annee0} et {t.annee1}, le nombre de tués a varié de <b>{t.delta_tues > 0 ? "+" : ""}{fmt(t.delta_tues)}</b>.
      Le <b>volume</b> d'accidents « aurait » ajouté {fmt(t.effet_volume)} tués ; l'amélioration de la <b>gravité</b> (létalité) en a évité {fmt(-t.effet_gravite)}.
      Sans cette amélioration, le bilan serait <b>{fmt(t.effet_volume / t.delta_tues, 1)} fois</b> plus lourd.</div>
    <div className="grid g2">
      <Card title="Décomposition de la variation des tués" sub="Effet volume = Δaccidents × létalité initiale · Effet gravité = accidents finaux × Δlétalité">
        <ResponsiveContainer width="100%" height={320}><BarChart data={rows}>
          <CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="zone" stroke={C.mute} /><YAxis stroke={C.mute} /><ReferenceLine y={0} stroke={C.mute} />
          <Tooltip {...Tip} formatter={(v: any) => fmt(v)} /><Legend />
          <Bar dataKey="effet_volume" name="Effet volume" fill={C.bad} radius={[6, 6, 0, 0]} />
          <Bar dataKey="effet_gravite" name="Effet gravité" fill={C.good} radius={[6, 6, 0, 0]} />
          <Bar dataKey="delta_tues" name="Variation nette" fill={C.acc} radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></Card>
      <Card title="Tableau (calculé en Spark SQL)" sub="Requête : decomposition_volume_gravite">
        <Table rows={rows} hl={(r: any) => r.zone === "Total"} cols={[{ k: "zone", l: "Zone" }, { k: "delta_tues", l: "Δ tués", f: (v: any) => fmt(v) },
          { k: "effet_volume", l: "Effet volume", f: (v: any) => fmt(v) }, { k: "effet_gravite", l: "Effet gravité", f: (v: any) => fmt(v) }]} />
        <p className="muted" style={{ fontSize: 13 }}>La décomposition est exacte (volume + gravité = variation nette). Elle indique <i>combien</i> compte chaque facteur, pas <i>pourquoi</i> la gravité baisse (véhicules, contrôles, soins… non observés ici).</p></Card>
    </div></div>);
}
