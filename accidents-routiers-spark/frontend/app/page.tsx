"use client";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import { Skeleton, api } from "./components/ui";

const load = (f: () => Promise<any>): any => dynamic(f, { loading: () => <Skeleton /> });   // découpage du code : chaque onglet est chargé à la demande
const Overview = load(() => import("./components/Overview"));
const Volume = load(() => import("./components/Volume"));
const Model = load(() => import("./components/Model"));
const Projections = load(() => import("./components/Projections"));
const Simulator = load(() => import("./components/Simulator"));
const Pipeline = load(() => import("./components/Pipeline"));
const Conformite = load(() => import("./components/Conformite"));

const TABS: [string, string, string, string, string][] = [
  ["overview", "Vue d'ensemble", "◉", "La route est plus fréquentée, pas plus mortelle", "Les accidents augmentent bien plus vite que les décès. Voici où se concentre le risque."],
  ["volume", "Volume et gravité", "⇅", "Pourquoi les tués ont varié", "Combien de décès supplémentaires viennent du nombre d'accidents, combien sont évités par la baisse de la gravité."],
  ["model", "Modèle ML", "ƒ", "Ce que le modèle sait, et ce qu'il ne sait pas", "Régression et clustering MLlib, évalués sur des données qu'ils n'ont jamais vues."],
  ["proj", "Projections", "↗", "Que peut-on attendre en 2025 et 2026 ?", "Des scénarios d'accidents, avec la marge d'incertitude associée."],
  ["sim", "Simulateur", "⚙", "Testez une décision", "Faites varier les accidents et l'efficacité des mesures : le modèle MLlib recalcule les décès."],
  ["pipe", "Pipeline Spark", "≋", "Le pipeline en direct", "Lancez le flux : les lots arrivent, Spark SQL les valide, puis le modèle est entraîné."],
  ["cdc", "Cahier des charges", "✓", "Conformité au sujet du contrôle", "Chaque exigence, et l'écran où la vérifier."],
];

export default function Home() {
  const [tab, setTab] = useState("overview"); const [d, setD] = useState<any>({}); const [err, setErr] = useState("");
  const [dark, setDark] = useState(false); const [up, setUp] = useState<boolean | null>(null);
  const loadAll = useCallback(async () => {
    try {
      const gold = await api("/gold"); setD((o: any) => ({ ...o, gold: gold.rows })); setErr("");   // le héros s'affiche dès que gold arrive
      const [evo, part, dec, grav, ml] = await Promise.all(["/sql/evolution_annuelle", "/sql/part_hors_agglo", "/sql/decomposition_volume_gravite", "/sql/gravite_blesses", "/ml"].map(p => api(p)));
      setD({ evo, part, dec, grav, gold: gold.rows, ml });
    } catch (e: any) { setErr(e.message); }
  }, []);
  useEffect(() => { api("/health").then(() => setUp(true)).catch(() => setUp(false)); loadAll(); setDark(document.documentElement.dataset.theme === "dark"); }, [loadAll]);
  const toggle = () => { const n = !dark; setDark(n); document.documentElement.dataset.theme = n ? "dark" : "light"; try { localStorage.setItem("theme", n ? "dark" : "light"); } catch {} };
  const ready = d.evo && d.ml, cur = TABS.find(t => t[0] === tab)!;
  const need = !["pipe", "cdc"].includes(tab);
  return (<div className="shell">
    <aside className="rail">
      <div className="brand"><div className="mark">A7</div><div><b>Sécurité routière</b><span>Maroc, 2021-2024</span></div></div>
      <nav aria-label="Sections">{TABS.map(([k, l, ic]) => <button key={k} className={tab === k ? "on" : ""} aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)}><i aria-hidden>{ic}</i>{l}</button>)}</nav>
      <div className="foot"><div className="live"><span className={`dot ${up ? "" : "off"}`} />{up ? "Spark connecté" : "Backend hors ligne"}</div>
        <button className="themebtn" onClick={toggle}>{dark ? "Mode clair" : "Mode sombre"}</button></div>
    </aside>
    <main className="main"><div className="page">
      <header className="pagehead"><h1>{cur[3]}</h1><p>{cur[4]}</p></header>
      <div className="tabin" key={tab}>
        {need && !ready && (err ? <div className="card"><h3>Aucun résultat à afficher</h3><p className="muted">{err}</p>
          <p>Ouvrez « Pipeline Spark » et lancez le flux, ou exécutez <code>python -m src.run_all --fast --inject-bad</code>.</p><button className="btn" onClick={loadAll}>Réessayer</button></div> : <Skeleton />)}
        {ready && tab === "overview" && <Overview {...d} />}
        {ready && tab === "volume" && <Volume dec={d.dec} />}
        {ready && tab === "model" && <Model ml={d.ml} />}
        {ready && tab === "proj" && <Projections ml={d.ml} evo={d.evo} />}
        {tab === "sim" && ready && <Simulator />}
        {tab === "pipe" && <Pipeline onDone={loadAll} />}
        {tab === "cdc" && <Conformite />}
      </div></div></main></div>);
}
