"use client";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { C, Card, Count, Tip, api, fmt } from "./ui";

const Slider = ({ label, v, set, min, max, unit = " %" }: any) => (<div className="sl"><label><span>{label}</span><b>{v > 0 && min < 0 ? "+" : ""}{v}{unit}</b></label>
  <input type="range" min={min} max={max} value={v} onChange={e => set(+e.target.value)} /></div>);

export default function Simulator() {
  const [s, setS] = useState({ delta_acc_agglo: 10, delta_acc_hors: 5, gain_gravite_agglo: 0, gain_gravite_hors: 10 });
  const [r, setR] = useState<any>(null); const [err, setErr] = useState("");
  useEffect(() => { const t = setTimeout(() => api("/simulate", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(s) }).then(setR).catch(e => setErr(e.message)), 250); return () => clearTimeout(t); }, [s]);
  const up = (k: string) => (v: number) => setS(o => ({ ...o, [k]: v }));
  const t = r?.total;
  const bars = r && [{ n: `Réel ${r.annee_reference}`, v: t.tues_actuels, c: C.mute }, { n: "Modèle sans changement", v: t.tues_modele_reference, c: C.acc }, { n: "Scénario", v: t.tues_scenario, c: t.ecart_vs_reference > 0 ? C.bad : C.good }];
  return (<div className="grid g2">
    <Card title="Et si… ?" sub={`Variations par rapport à ${r?.annee_reference ?? "la dernière année"} — le modèle MLlib est interrogé à chaque changement`}>
      <Slider label="Accidents en agglomération" v={s.delta_acc_agglo} set={up("delta_acc_agglo")} min={-30} max={40} />
      <Slider label="Accidents hors agglomération" v={s.delta_acc_hors} set={up("delta_acc_hors")} min={-30} max={40} />
      <hr style={{ border: 0, borderTop: "1px solid var(--line)" }} />
      <Slider label="Mesures de sécurité : réduction de la létalité en agglomération" v={s.gain_gravite_agglo} set={up("gain_gravite_agglo")} min={0} max={30} />
      <Slider label="Mesures de sécurité : réduction de la létalité hors agglomération" v={s.gain_gravite_hors} set={up("gain_gravite_hors")} min={0} max={30} />
      <p className="muted" style={{ fontSize: 13 }}>Le curseur « réduction de la létalité » est un levier d'hypothèse (il applique un facteur multiplicatif à la prédiction), il n'est pas estimé par le modèle.</p>
      {err && <div className="insight warn">{err}</div>}</Card>
    <div className="grid">
      {t && <><div className="grid g4" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <div className="card kpi" style={{ padding: 18 }}><div className="l">Tués (scénario)</div><div className="v"><Count value={t.tues_scenario} /></div><div className="muted" style={{ fontSize: 13 }}>IC 95 % : {fmt(t.bas)} – {fmt(t.haut)}</div></div>
        <div className="card kpi" style={{ padding: 18 }}><div className="l">Écart vs modèle sans changement</div><div className="v" style={{ color: t.ecart_vs_reference > 0 ? C.bad : C.good }}>{t.ecart_vs_reference > 0 ? "+" : ""}<Count value={t.ecart_vs_reference} /></div><div className="muted" style={{ fontSize: 13 }}>vies {t.ecart_vs_reference > 0 ? "perdues" : "épargnées"} / an</div></div></div>
      <Card title="Tués nationaux" sub={`${fmt(t.accidents_scenario)} accidents dans le scénario`}>
        <ResponsiveContainer width="100%" height={240}><BarChart data={bars}><CartesianGrid stroke={C.line} vertical={false} /><XAxis dataKey="n" stroke={C.mute} fontSize={12} /><YAxis stroke={C.mute} domain={[0, "auto"]} />
          <Tooltip {...Tip} formatter={(v: any) => fmt(v)} /><Bar dataKey="v" radius={[8, 8, 0, 0]}>{bars.map((b: any, i: number) => <Cell key={i} fill={b.c} />)}</Bar></BarChart></ResponsiveContainer>
        <div className="muted" style={{ fontSize: 13 }}>{r.zones.map((z: any) => `${z.zone} : ${fmt(z.tues_scenario)} [${fmt(z.bas)}–${fmt(z.haut)}]`).join("  ·  ")}</div></Card></>}
    </div></div>);
}
