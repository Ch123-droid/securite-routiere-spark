"use client";
import { memo, useEffect, useRef, useState } from "react";
import { Count, fmt } from "./ui";

// 1 000 carrés = 1 000 accidents ; les carrés rouges = personnes tuées pour 1 000 accidents (dessin canvas, une seule passe)
const N = 1000, COLS = 50;
function order(seed: number) { const a = Array.from({ length: N }, (_, i) => i); let s = seed; for (let i = N - 1; i > 0; i--) { s = (s * 1664525 + 1013904223) >>> 0; const j = s % (i + 1); [a[i], a[j]] = [a[j], a[i]]; } return a; }
const ORDER = order(7);

const Lane = memo(function Lane({ title, color, killed, ratio }: { title: string; color: string; killed: number; ratio: number }) {
  const ref = useRef<HTMLCanvasElement>(null); const shown = useRef(0); const raf = useRef(0);
  useEffect(() => {
    const cv = ref.current!; const ctx = cv.getContext("2d")!;
    const css = getComputedStyle(document.documentElement);
    const draw = (red: number) => {
      const w = cv.clientWidth, cell = w / COLS, h = cell * (N / COLS), dpr = window.devicePixelRatio || 1;
      cv.width = w * dpr; cv.height = h * dpr; cv.style.height = h + "px"; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const base = css.getPropertyValue(color).trim(), bad = css.getPropertyValue("--bad").trim(), pad = Math.max(1, cell * 0.16);
      const isRed = new Uint8Array(N); for (let k = 0; k < Math.round(red); k++) isRed[ORDER[k]] = 1;
      ctx.clearRect(0, 0, w, h);
      for (let i = 0; i < N; i++) { ctx.globalAlpha = isRed[i] ? 1 : 0.34; ctx.fillStyle = isRed[i] ? bad : base;
        ctx.fillRect((i % COLS) * cell + pad, Math.floor(i / COLS) * cell + pad, cell - 2 * pad, cell - 2 * pad); }
    };
    const from = shown.current, to = killed, t0 = performance.now();
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const step = (t: number) => { const p = reduce ? 1 : Math.min(1, (t - t0) / 650); const v = from + (to - from) * (1 - Math.pow(1 - p, 3)); shown.current = v; draw(v); if (p < 1) raf.current = requestAnimationFrame(step); };
    raf.current = requestAnimationFrame(step);
    const ro = new ResizeObserver(() => draw(shown.current)); ro.observe(cv);
    return () => { cancelAnimationFrame(raf.current); ro.disconnect(); };
  }, [killed, color]);
  return (<div className="lane"><h4><span>{title}</span><span className="muted" style={{ fontWeight: 500, fontSize: 13 }}>{ratio === 1 ? "zone de référence" : `${fmt(ratio, 1)} × l’agglomération`}</span></h4>
    <div className="big"><Count value={killed} /> <span style={{ fontSize: 16, fontWeight: 600 }}>tués pour 1 000 accidents</span></div>
    <canvas ref={ref} role="img" aria-label={`${killed} tués pour 1000 accidents, ${title}`} /></div>);
});

export default function Hero({ gold }: { gold: any[] }) {
  const years = [...new Set(gold.map(r => r.annee))].sort(); const [y, setY] = useState(years[years.length - 1]);
  const a = gold.find(r => r.annee === y && r.zone === "Agglomération"), h = gold.find(r => r.annee === y && r.zone === "Hors agglomération");
  if (!a || !h) return null;
  return (<section className="hero" aria-label="Tués pour 1 000 accidents">
    <h2>Un accident hors agglomération tue {fmt(h.letalite_100 / a.letalite_100, 1)} fois plus</h2>
    <p className="lead">Pour 1 000 accidents survenus en {y}, voici combien de personnes ont été tuées selon la zone.</p>
    <div className="years" role="group" aria-label="Choisir l'année">{years.map(v => <button key={v} className={v === y ? "on" : ""} aria-pressed={v === y} onClick={() => setY(v)}>{v}</button>)}</div>
    <div className="lanes"><Lane title="Agglomération" color="--agg" killed={Math.round(a.letalite_100 * 10)} ratio={1} />
      <Lane title="Hors agglomération" color="--hors" killed={Math.round(h.letalite_100 * 10)} ratio={h.letalite_100 / a.letalite_100} /></div>
    <div className="legend"><span><i style={{ background: "var(--ink)", opacity: .34 }} />un accident</span><span><i style={{ background: "var(--bad)" }} />une personne tuée (rapportée à 1 000 accidents)</span></div>
  </section>);
}
