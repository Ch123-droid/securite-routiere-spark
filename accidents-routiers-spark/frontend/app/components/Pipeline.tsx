"use client";
import { Fragment, useEffect, useState } from "react";
import { Card, Count, Table, api, fmt } from "./ui";

export default function Pipeline({ onDone }: { onDone: () => void }) {
  const [st, setSt] = useState<any>(null); const [busy, setBusy] = useState(false);
  const [cat, setCat] = useState<any[]>([]); const [q, setQ] = useState<any>(null); const [sel, setSel] = useState("evolution_annuelle");
  const load = () => api("/stream").then(setSt).catch(() => {});
  useEffect(() => { load(); api("/sql").then(setCat); }, []);
  useEffect(() => { api(`/sql/${sel}`).then(setQ).catch(() => setQ(null)); }, [sel, st?.state?.etape === "termine"]);
  useEffect(() => { if (!st?.running) return; const t = setInterval(load, 1500); return () => clearInterval(t); }, [st?.running]);
  useEffect(() => { if (st && !st.running && busy) { setBusy(false); onDone(); } }, [st?.running]);
  const run = async () => { setBusy(true); await api("/pipeline/run?delay=2&inject_bad=true", { method: "POST" }).catch(() => {}); setTimeout(load, 800); };
  const t = st?.tables || {}; const labels: any = { collecte: "Collecte XLSX", streaming: "Structured Streaming", machine_learning: "Entraînement MLlib", termine: "Terminé" };
  return (<div className="grid">
    <Card title="Pipeline Spark en direct" sub="Un fichier JSON (année × zone) arrive toutes les 2 s ; Structured Streaming le consomme en micro-lot, Spark SQL le valide, puis recalcule la couche gold.">
      <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginBottom: 16 }}>
        <button className="btn" onClick={run} disabled={st?.running || busy}>{st?.running || busy ? "Pipeline en cours…" : "▶ Lancer le pipeline (flux simulé)"}</button>
        {st?.state?.etape && <span className="badge"><span className={`dot ${st.running ? "" : "off"}`} />{labels[st.state.etape] || st.state.etape}{st.state.duree_s ? ` · ${st.state.duree_s} s` : ""}</span>}
      </div>
      {st?.error && <div className="insight warn" style={{ borderColor: "var(--bad)" }}><b>Le pipeline s'est arrêté (code {st.error.code}).</b><pre>{st.error.log || "Aucun message. Voir outputs/pipeline.log"}</pre></div>}
      {st?.running && !st?.log?.length && <div className="muted" style={{ fontSize: 13, marginBottom: 10 }}>Démarrage de Spark (30 à 60 s au premier lancement)… {st.log_tail && <pre>{st.log_tail}</pre>}</div>}
      <div className="layers">
        {[["Bronze", t.bronze_accidents, "brut, jamais modifié"], ["Silver", t.silver_accidents, "validé, dédupliqué"], ["Gold", t.gold_zone, "indicateurs + fenêtres SQL"]].map(([n, v, d]: any, i) => (
          <Fragment key={n}>{i > 0 && <div className="arrow">→</div>}<div className="layer"><div className="muted">{n}</div><div className="v"><Count value={v || 0} /></div><div className="muted" style={{ fontSize: 12 }}>{d}</div></div></Fragment>))}
        <div className="layer" style={{ borderColor: "var(--bad)" }}><div className="muted">Quarantaine</div><div className="v" style={{ color: "var(--bad)" }}><Count value={t.quarantine_accidents || 0} /></div><div className="muted" style={{ fontSize: 12 }}>rejetés + motif</div></div>
      </div></Card>
    <div className="grid g2">
      <Card title="Micro-lots traités" sub="Journal Structured Streaming (foreachBatch)">
        <div className="tl">{(st?.log || []).map((b: any) => (<div key={b.batch_id} className={`batch ${b.rejetes ? "bad" : ""}`}><div className="n">#{b.batch_id}</div>
          <div style={{ flex: 1, fontSize: 13 }}>{b.fichiers.join(", ")}</div>
          {b.valides > 0 && <span className="tag ok">{b.valides} valide</span>}{b.rejetes > 0 && <span className="tag ko">rejeté : {Object.keys(b.motifs).join(", ")}</span>}
          <span className="tag">silver = {b.silver_total}</span><span className="tag">{b.duree_s} s</span></div>))}
          {!st?.log?.length && <div className="muted">Aucun lot. Cliquez sur « Lancer le pipeline ».</div>}</div></Card>
      <Card title="Qualité des données" sub="Contrôles à la collecte (fusion XLSX) et quarantaine du flux">
        <div style={{ marginBottom: 10 }}><span className={`tag ${st?.quality?.tous_ok ? "ok" : "ko"}`}>{st?.quality?.controles?.filter((c: any) => c.ok).length ?? 0} / {st?.quality?.controles?.length ?? 0} contrôles de cohérence OK</span></div>
        <div className="muted" style={{ fontSize: 13, marginBottom: 8 }}>Enregistrements corrompus injectés volontairement pour la démonstration :</div>
        <Table rows={st?.quarantine || []} cols={[{ k: "annee", l: "Année" }, { k: "zone", l: "Zone" }, { k: "total_accidents", l: "Accidents", f: (v: any) => fmt(v) }, { k: "motif_rejet", l: "Motif" }]} /></Card>
    </div>
    <Card title="Explorateur Spark SQL" sub="Les requêtes ci-dessous sont exécutées par Spark à chaque affichage (couche gold)">
      <div className="chips">{cat.map(c => <button key={c.name} className={`chip ${sel === c.name ? "on" : ""}`} onClick={() => setSel(c.name)}>{c.name}</button>)}</div>
      {q && <><div style={{ fontWeight: 600 }}>{q.title}</div><pre>{q.sql}</pre>
        <Table rows={q.rows} cols={Object.keys(q.rows[0] || {}).map(k => ({ k, l: k, f: (v: any) => typeof v === "number" ? fmt(v, Number.isInteger(v) ? 0 : 2) : v }))} /></>}
    </Card>
  </div>);
}
