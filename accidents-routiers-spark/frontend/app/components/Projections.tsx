"use client";
import { useState } from "react";
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { C, Card, Table, Tip, fmt } from "./ui";

export default function Projections({ ml, evo }: any) {
  const p = ml.projections; const [sc, setSc] = useState("tendance");
  const last = evo.rows[evo.rows.length - 1];
  const series = [{ annee: last.annee, reel: last.tues, band: [last.tues, last.tues] },
    ...p.resultats.filter((r: any) => r.scenario === sc).map((r: any) => ({ annee: r.annee, central: r.total.tues, band: [r.total.bas, r.total.haut] }))];
  series[0].central = last.tues;
  const rows = p.resultats.filter((r: any) => r.scenario === sc).flatMap((r: any) => [...r.zones.map((z: any) => ({ annee: r.annee, ...z })), { annee: r.annee, zone: "Total", ...r.total }]);
  return (<div className="grid">
    <div className="insight warn"><b>Scénarios, pas prédictions.</b> Les accidents futurs sont une hypothèse ; le modèle en déduit les tués. Les bandes sont des intervalles de prédiction à 95 %
      (loi de Student, {ml.modele.ddl_residuel} ddl) : ils sont larges parce que les données sont peu nombreuses — c'est l'information utile.</div>
    <div className="chips">{Object.entries(p.libelles).map(([k, l]: any) => <button key={k} className={`chip ${sc === k ? "on" : ""}`} onClick={() => setSc(k)}>{l}</button>)}</div>
    <div className="grid g2">
      <Card title="Tués nationaux : 2025 – 2026" sub={`Croissance annuelle des accidents supposée : agglo ${fmt(p.hypotheses["Agglomération"][sc], 1)} % · hors agglo ${fmt(p.hypotheses["Hors agglomération"][sc], 1)} %`}>
        <ResponsiveContainer width="100%" height={320}><ComposedChart data={series}><CartesianGrid stroke={C.line} vertical={false} />
          <XAxis dataKey="annee" stroke={C.mute} type="number" domain={[last.annee, last.annee + 2]} ticks={[last.annee, last.annee + 1, last.annee + 2]} /><YAxis stroke={C.mute} domain={[3000, 5600]} />
          <Tooltip {...Tip} formatter={(v: any) => Array.isArray(v) ? `${fmt(v[0])} – ${fmt(v[1])}` : fmt(v)} /><Legend />
          <Area dataKey="band" name="Intervalle 95 %" stroke="none" fill={C.acc} fillOpacity={0.18} isAnimationActive />
          <Line dataKey="central" name="Tués (modèle)" stroke={C.acc} strokeWidth={3} dot={{ r: 5 }} /></ComposedChart></ResponsiveContainer></Card>
      <Card title="Détail par zone" sub="Valeur centrale [intervalle 95 %]">
        <Table rows={rows} hl={(r: any) => r.zone === "Total"} cols={[{ k: "annee", l: "Année" }, { k: "zone", l: "Zone" }, { k: "accidents", l: "Accidents", f: (v: any) => fmt(v) },
          { k: "tues", l: "Tués", f: (v: any) => fmt(v) }, { k: "bas", l: "95 %", f: (_: any, r: any) => `${fmt(r.bas)} – ${fmt(r.haut)}` }]} /></Card>
    </div></div>);
}
