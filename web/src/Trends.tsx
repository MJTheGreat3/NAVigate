import { useEffect, useRef, useState } from "react";
import { type Data, type History, formatDate, formatValue, shortName, useHistory } from "./data";
import { href, go, type Route } from "./router";

const H = 260;
const PAD = { top: 16, right: 16, bottom: 28, left: 56 };

/** Width of an element, kept current as it resizes. */
function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

type Series = (number | null)[];

/** The fund against the category average over time. One y-axis, a crosshair and tooltip on hover. */
function Chart({ dates, fund, category, label, format, domain }: {
  dates: string[]; fund: Series; category: Series; label: string; format: (v: number | null) => string; domain?: [number, number];
}) {
  const [ref, width] = useWidth();
  const [hover, setHover] = useState<number | null>(null);
  const known = [...fund, ...category].filter((v): v is number => v !== null);
  let [lo, hi] = domain ?? [Math.min(...known), Math.max(...known)];
  if (!domain) {
    const pad = (hi - lo || Math.abs(hi) || 1) * 0.15;
    [lo, hi] = [lo - pad, hi + pad];
  }
  const plotW = Math.max(width - PAD.left - PAD.right, 1);
  const x = (i: number) => PAD.left + (dates.length === 1 ? plotW / 2 : (i / (dates.length - 1)) * plotW);
  const y = (v: number) => PAD.top + (1 - (v - lo) / (hi - lo)) * (H - PAD.top - PAD.bottom);
  const path = (s: Series) => s.map((v, i) => (v === null ? "" : `${i && s[i - 1] !== null ? "L" : "M"}${x(i)},${y(v)}`)).join("");
  const ticks = [lo, (lo + hi) / 2, hi];
  const dots = dates.length <= 26;
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    const i = dates.length === 1 ? 0 : Math.round(((px - PAD.left) / plotW) * (dates.length - 1));
    setHover(Math.min(Math.max(i, 0), dates.length - 1));
  };

  return (
    <div className="chart" ref={ref}>
      <ul className="legend">
        <li><span className="swatch swatch-fund" aria-hidden="true" />{label}</li>
        <li><span className="swatch swatch-cat" aria-hidden="true" />Category average</li>
      </ul>
      <svg width={width} height={H} role="img" aria-label={`${label} and category average by week`}
        onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
        {ticks.map((t) => (
          <g key={t}>
            <line className="gridline" x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} />
            <text className="tick" x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{format(t)}</text>
          </g>
        ))}
        <text className="tick" x={x(0)} y={H - 8} textAnchor={dates.length === 1 ? "middle" : "start"}>{formatDate(dates[0])}</text>
        {dates.length > 1 && <text className="tick" x={x(dates.length - 1)} y={H - 8} textAnchor="end">{formatDate(dates[dates.length - 1])}</text>}
        <path className="line-cat" d={path(category)} />
        <path className="line-fund" d={path(fund)} />
        {dots && category.map((v, i) => v !== null && <circle key={`c${i}`} className="dot-cat" cx={x(i)} cy={y(v)} r={4} />)}
        {dots && fund.map((v, i) => v !== null && <circle key={`f${i}`} className="dot-fund" cx={x(i)} cy={y(v)} r={4} />)}
        {hover !== null && <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={H - PAD.bottom} />}
      </svg>
      {hover !== null && (
        <div className="tooltip" style={{ left: Math.min(x(hover) + 12, width - 180) }} role="status">
          <div className="muted small">{formatDate(dates[hover])}</div>
          <div><span className="swatch swatch-fund" aria-hidden="true" />{label} <span className="num">{format(fund[hover])}</span></div>
          <div><span className="swatch swatch-cat" aria-hidden="true" />Category <span className="num">{format(category[hover])}</span></div>
        </div>
      )}
    </div>
  );
}

const change = (s: Series, back: number) => {
  const now = s[s.length - 1];
  const then = s[s.length - 1 - back];
  return now === null || then === null || then === undefined ? null : now - then;
};

const Delta = ({ v }: { v: number | null }) =>
  v === null ? <span className="muted">–</span> : <span className="num">{v > 0 ? "+" : ""}{v.toFixed(2)}</span>;

function TrendsReady({ data, history, route }: { data: Data; history: History; route: Route }) {
  const fund = data.funds.find((f) => f.id === route.path[1]) ?? data.funds[0];
  const keys = [
    { key: "overall", label: "Overall score", unit: "score" },
    ...data.tests.map((t) => ({ key: t.id, label: `${t.name} score`, unit: "score" })),
    ...data.metrics.map((m) => ({ key: m.code, label: `${m.code} ${m.name}`, unit: m.unit })),
  ];
  const picked = keys.find((k) => k.key === route.query.get("k")) ?? keys[0];
  const series = history.funds[fund.name]?.[picked.key] ?? history.dates.map(() => null);
  const category = history.category[picked.key] ?? history.dates.map(() => null);
  const isScore = picked.unit === "score";
  const format = (v: number | null) => (isScore ? (v === null ? "–" : v.toFixed(1)) : formatValue(v, picked.unit));
  const show = (id: string, k = picked.key) => go(href(`trends/${id}`, { k }));
  const movers = data.funds
    .map((f) => ({ f, s: history.funds[f.name]?.overall ?? [] }))
    .map(({ f, s }) => ({ f, week: change(s, 1), month: change(s, 4) }))
    .sort((a, b) => (b.week ?? -Infinity) - (a.week ?? -Infinity));
  const weeks = history.dates.length;

  return (
    <section aria-labelledby="trends-title">
      <header className="view-head">
        <h1 id="trends-title">Trends</h1>
        <p className="muted">
          {weeks} weekly {weeks === 1 ? "run" : "runs"} since {formatDate(history.dates[0])}. History starts with the first live run; nothing is backfilled.
        </p>
      </header>
      <div className="pickers pickers-2">
        <label className="picker">
          <span className="label">Fund</span>
          <select value={fund.id} onChange={(e) => show(e.target.value)}>
            {data.funds.map((f) => <option key={f.id} value={f.id}>{shortName(f.name)}</option>)}
          </select>
        </label>
        <label className="picker">
          <span className="label">Measure</span>
          <select value={picked.key} onChange={(e) => show(fund.id, e.target.value)}>
            {keys.map((k) => <option key={k.key} value={k.key}>{k.label}</option>)}
          </select>
        </label>
      </div>
      <Chart dates={history.dates} fund={series} category={category} label={shortName(fund.name)} format={format}
        domain={isScore ? [0, data.marks] : undefined} />
      <details className="weekly">
        <summary>Weekly values</summary>
        <div className="table-wrap">
          <table className="list">
            <thead><tr><th scope="col">Week</th><th scope="col">{shortName(fund.name)}</th><th scope="col">Category</th></tr></thead>
            <tbody>
              {[...history.dates].reverse().map((d, j) => {
                const i = weeks - 1 - j;
                return <tr key={d}><td>{formatDate(d)}</td><td className="num">{format(series[i])}</td><td className="num muted">{format(category[i])}</td></tr>;
              })}
            </tbody>
          </table>
        </div>
      </details>
      <h2>Biggest moves in overall score</h2>
      <div className="table-wrap">
        <table className="list">
          <thead><tr><th scope="col">Fund</th><th scope="col">Overall</th><th scope="col">Last week</th><th scope="col">Last 4 weeks</th></tr></thead>
          <tbody>
            {movers.map(({ f, week, month }) => (
              <tr key={f.id}>
                <td><a href={href(`trends/${f.id}`, { k: picked.key })}>{f.name}</a></td>
                <td className="num">{f.overall.toFixed(2)}</td>
                <td><Delta v={week} /></td>
                <td><Delta v={month} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Trends({ data, route }: { data: Data; route: Route }) {
  const load = useHistory();
  if (load.state === "loading") return <div className="skeleton" aria-busy="true" aria-label="Loading history"><div className="sk-table" /></div>;
  if (load.state === "error") return <div className="error" role="alert"><h1>History could not be loaded</h1><p>{load.message}.</p></div>;
  return <TrendsReady data={data} history={load.data} route={route} />;
}
