"use client";
import { Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Hero from "./Hero";
import { C, Card, Kpi, Tip, fmt } from "./ui";

export default function Overview({ evo, part, gold, grav }: any) {
  const a = evo.rows, f = a[0], l = a[a.length - 1], p = part.rows[part.rows.length - 1];
  const pct = (x: number, y: number) => ((y - x) / x) * 100;
  const zones = [...new Set(gold.map((r: any) => r.annee))].map((y: any) => ({
    annee: y, "Agglomération": gold.find((r: any) => r.annee === y && r.zone === "Agglomération").letalite_100,
    "Hors agglomération": gold.find((r: any) => r.annee === y && r.zone === "Hors agglomération").letalite_100 }));
  const ga = grav.rows.filter((r: any) => r.zone === "Agglomération");
  return (<div className="grid">
    <Hero gold={gold} />
    <div className="strip">
      <Kpi label={`Accidents ${l.annee}`} value={l.accidents} delta={pct(f.accidents, l.accidents)} />
      <Kpi label={`Tués ${l.annee}`} value={l.tues} delta={pct(f.tues, l.tues)} />
      <Kpi label="Tués pour 100 accidents" value={l.letalite_100} decimals={2} delta={pct(f.letalite_100, l.letalite_100)} />
      <Kpi label="Létalité hors agglo. / agglo." value={p.ratio_letalite} decimals={1} suffix=" ×" />
    </div>
    <div className="insight"><b>Lecture décisionnelle.</b> Les accidents ont augmenté de {fmt(pct(f.accidents, l.accidents), 0)} % entre {f.annee} et {l.annee},
      mais les tués de {fmt(pct(f.tues, l.tues), 0)} % seulement : la route est plus fréquentée, pas plus mortelle.
      Pourtant, le hors-agglomération concentre {fmt(p.part_tues_pct, 0)} % des tués pour {fmt(p.part_accidents_pct, 0)} % des accidents.</div>
    <div className="grid g2">
      <Card title="Accidents et tués" sub="National, par année">
        <ResponsiveContainer width="100%" height={280}><ComposedChart data={a}>
          <CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="annee" stroke={C.mute} /><YAxis yAxisId="l" stroke={C.mute} /><YAxis yAxisId="r" orientation="right" stroke={C.mute} domain={[3000, 4400]} />
          <Tooltip {...Tip} formatter={(v: any) => fmt(v)} /><Legend />
          <Bar yAxisId="l" dataKey="accidents" name="Accidents" fill={C.acc} radius={[6, 6, 0, 0]} />
          <Line yAxisId="r" dataKey="tues" name="Tués" stroke={C.bad} strokeWidth={3} dot={{ r: 5 }} /></ComposedChart></ResponsiveContainer></Card>
      <Card title="Létalité par zone" sub="Tués pour 100 accidents">
        <ResponsiveContainer width="100%" height={280}><LineChart data={zones}>
          <CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="annee" stroke={C.mute} /><YAxis stroke={C.mute} domain={[0, 10]} />
          <Tooltip {...Tip} formatter={(v: any) => fmt(v, 2)} /><Legend />
          <Line dataKey="Agglomération" stroke={C.agg} strokeWidth={3} dot={{ r: 5 }} /><Line dataKey="Hors agglomération" stroke={C.hors} strokeWidth={3} dot={{ r: 5 }} /></LineChart></ResponsiveContainer></Card>
      <Card title="Hors agglomération : part des accidents vs part des tués" sub="En % du total national">
        <ResponsiveContainer width="100%" height={280}><BarChart data={part.rows}>
          <CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="annee" stroke={C.mute} /><YAxis stroke={C.mute} unit=" %" domain={[0, 70]} />
          <Tooltip {...Tip} formatter={(v: any) => fmt(v, 1) + " %"} /><Legend />
          <Bar dataKey="part_accidents_pct" name="Part des accidents" fill={C.mute} radius={[6, 6, 0, 0]} />
          <Bar dataKey="part_tues_pct" name="Part des tués" fill={C.hors} radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></Card>
      <Card title="Signal d'alerte : blessés graves en agglomération" sub="Blessés graves pour 100 accidents">
        <ResponsiveContainer width="100%" height={280}><LineChart data={ga}>
          <CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="annee" stroke={C.mute} /><YAxis stroke={C.mute} domain={[7, 11]} />
          <Tooltip {...Tip} formatter={(v: any) => fmt(v, 2)} />
          <Line dataKey="graves_100" name="Graves / 100 accidents" stroke={C.agg} strokeWidth={3} dot={{ r: 5 }} /></LineChart></ResponsiveContainer>
        <div className="muted" style={{ fontSize: 13 }}>Hausse de {fmt(ga[2].graves_100, 1)} à {fmt(ga[3].graves_100, 1)} entre {ga[2].annee} et {ga[3].annee} : la létalité baisse mais la gravité des blessures augmente en ville.</div></Card>
    </div></div>);
}
