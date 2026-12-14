"use client";
import { useEffect, useRef, useState } from "react";

export async function api(path: string, init?: RequestInit) {
  const r = await fetch(`/api${path}`, init);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || `Erreur ${r.status}`);
  return j;
}
export const fmt = (n: number, d = 0) => (n == null ? "–" : n.toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: d }));
export const C = { agg: "var(--agg)", hors: "var(--hors)", acc: "var(--acc)", mute: "var(--mute)", line: "var(--line)", bad: "var(--bad)", good: "var(--good)" };

export function Count({ value, decimals = 0, suffix = "" }: { value: number; decimals?: number; suffix?: string }) {
  const [v, setV] = useState(0); const from = useRef(0);
  useEffect(() => {
    const start = performance.now(), a = from.current, b = value; let raf = 0;
    const tick = (t: number) => { const p = Math.min(1, (t - start) / 700), e = 1 - Math.pow(1 - p, 3); setV(a + (b - a) * e); if (p < 1) raf = requestAnimationFrame(tick); else from.current = b; };
    raf = requestAnimationFrame(tick); return () => cancelAnimationFrame(raf);
  }, [value]);
  return <>{fmt(v, decimals)}{suffix}</>;
}
export function Kpi({ label, value, decimals = 0, suffix = "", delta, goodWhenDown = true }: any) {
  const cls = delta == null ? "neutral" : (delta > 0) === goodWhenDown ? "up" : "down";
  return (<div className="kpi"><div className="l">{label}</div><div className="v"><Count value={value} decimals={decimals} suffix={suffix} /></div>
    {delta != null && <span className={`pill ${cls}`}>{delta > 0 ? "▲" : "▼"} {fmt(Math.abs(delta), 1)} % <span style={{ fontWeight: 400 }}>vs 2021</span></span>}</div>);
}
export const Card = ({ title, sub, children }: any) => (<div className="card"><h3>{title}</h3>{sub && <div className="sub">{sub}</div>}{children}</div>);
export function Table({ rows, cols, hl }: { rows: any[]; cols: { k: string; l: string; f?: (v: any, r: any) => any }[]; hl?: (r: any) => boolean }) {
  return (<div style={{ overflowX: "auto" }}><table><thead><tr>{cols.map(c => <th key={c.k}>{c.l}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i} className={hl?.(r) ? "sel" : ""}>{cols.map(c => <td key={c.k}>{c.f ? c.f(r[c.k], r) : r[c.k] ?? "–"}</td>)}</tr>)}</tbody></table></div>);
}
export const Skeleton = ({ n = 3 }: { n?: number }) => (<div className="grid" aria-busy="true">{Array.from({ length: n }, (_, i) => <div key={i} className="skel" style={{ height: i ? 260 : 340 }} />)}</div>);
export const Tip = { contentStyle: { background: "var(--panel)", border: "1px solid var(--line)", borderRadius: 6, color: "var(--ink)", fontSize: 13 }, labelStyle: { color: "var(--mute)" } };
