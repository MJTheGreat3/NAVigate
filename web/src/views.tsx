import { useState } from "react";
import { type Data, formatDate, formatValue, shortName } from "./data";
import { useSlidingThumb } from "./motion";
import { href, go, type Route } from "./router";
import { Score, ScoreGrid, TABS, TestTabs } from "./ScoreGrid";

const tabOf = (route: Route) => (TABS.some((t) => t.id === route.path[1]) ? route.path[1] : "overview");

export function Top5({ data, route }: { data: Data; route: Route }) {
  const tab = tabOf(route);
  return (
    <section aria-labelledby="top5-title">
      <header className="view-head">
        <h1 id="top5-title">The five largest large cap funds</h1>
        <p className="muted">Direct plan, ranked by assets. Each cell shows the value and its score from 0 to 1.</p>
      </header>
      <TestTabs base="top5" current={tab} />
      <ScoreGrid data={data} funds={data.funds.slice(0, 5)} tab={tab} />
    </section>
  );
}

export function Compare({ data, route }: { data: Data; route: Route }) {
  const tab = tabOf(route);
  const top5 = data.funds.slice(0, 5);
  const others = data.funds.slice(5);
  const picked = (route.query.get("f") ?? "").split(",").filter((id) => others.some((f) => f.id === id)).slice(0, 5);
  const setPicked = (ids: string[]) => go(href(`compare/${tab}`, { f: ids.filter(Boolean).join(",") }));
  const slots = [...picked, ""].slice(0, 5);

  return (
    <section aria-labelledby="compare-title">
      <header className="view-head">
        <h1 id="compare-title">Compare against the top five</h1>
        <p className="muted">Pick up to five other funds. They are scored against the same category average.</p>
      </header>
      <div className="pickers">
        {slots.map((id, i) => (
          <label key={i} className="picker">
            <span className="label">Fund X{i + 1}</span>
            <select value={id} onChange={(e) => setPicked(slots.map((s, j) => (j === i ? e.target.value : s)))}>
              <option value="">{id ? "Remove" : "Choose a fund"}</option>
              {others.map((f) => (
                <option key={f.id} value={f.id} disabled={f.id !== id && picked.includes(f.id)}>{shortName(f.name)}</option>
              ))}
            </select>
          </label>
        ))}
      </div>
      <TestTabs base="compare" current={tab} query={picked.length ? { f: picked.join(",") } : undefined} />
      {picked.length === 0 && <p className="empty">No funds picked yet. Choose one above to see it beside the top five.</p>}
      <ScoreGrid data={data} funds={[...top5, ...picked.map((id) => others.find((f) => f.id === id)!)]} tab={tab} />
    </section>
  );
}

const PAGE = 10;
const COLUMNS = [
  { id: "overall", label: "Overall" },
  { id: "1", label: "Returns" },
  { id: "2", label: "Portfolio" },
  { id: "3", label: "Safety" },
  { id: "4", label: "Cost & size" },
  { id: "aum", label: "AUM" },
];

export function Ranking({ data, route }: { data: Data; route: Route }) {
  const showExcluded = route.path[1] === "excluded";
  const sort = COLUMNS.some((c) => c.id === route.query.get("sort")) ? route.query.get("sort")! : "overall";
  const sorted = [...data.funds].sort((a, b) => {
    const key = (f: typeof a) => (sort === "overall" ? f.overall : sort === "aum" ? f.aum : f.tests[sort]);
    return key(b) - key(a);
  });
  const pages = Math.ceil(sorted.length / PAGE);
  const page = Math.min(Math.max(1, Number(route.query.get("page")) || 1), pages);
  const rows = sorted.slice((page - 1) * PAGE, page * PAGE);
  const tabsRef = useSlidingThumb<HTMLElement>(showExcluded ? "excluded" : "scored");

  return (
    <section aria-labelledby="ranking-title">
      <header className="view-head">
        <h1 id="ranking-title">All large cap funds</h1>
        <p className="muted">Funds need five years of history to be scored.</p>
      </header>
      <nav className="tabs" aria-label="Funds" ref={tabsRef}>
        <span className="thumb" aria-hidden="true" />
        <a className="tab" href={href("ranking")} aria-current={showExcluded ? undefined : "page"}>Scored ({data.funds.length})</a>
        <a className="tab" href={href("ranking/excluded")} aria-current={showExcluded ? "page" : undefined}>Excluded ({data.excluded.length})</a>
      </nav>
      {showExcluded ? (
        <div className="table-wrap">
          <table className="list">
            <thead><tr><th scope="col">Fund</th><th scope="col">Reason</th></tr></thead>
            <tbody>
              {data.excluded.map((e) => <tr key={e.name}><td>{e.name}</td><td className="muted">{e.reason}</td></tr>)}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <div className="table-wrap">
            <table className="list">
              <thead>
                <tr>
                  <th scope="col" className="num">#</th>
                  <th scope="col">Fund</th>
                  {COLUMNS.map((c) => (
                    <th scope="col" key={c.id} aria-sort={c.id === sort ? "descending" : "none"}>
                      <a className="sort" href={href("ranking", { sort: c.id })} aria-current={c.id === sort ? "true" : undefined}>{c.label}</a>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((f, i) => (
                  <tr key={f.id}>
                    <td className="num muted">{(page - 1) * PAGE + i + 1}</td>
                    <td><a href={href(`fund/${f.id}`)}>{f.name}</a></td>
                    <td><Score value={f.overall} max={data.marks} /></td>
                    {["1", "2", "3", "4"].map((t) => <td key={t}><Score value={f.tests[t]} max={data.marks} /></td>)}
                    <td className="num">{formatValue(f.aum, "Cr")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <nav className="pager" aria-label="Pages">
            <a className="button" href={href("ranking", { sort, page: page - 1 })} aria-disabled={page === 1} tabIndex={page === 1 ? -1 : undefined}>Previous</a>
            <span className="muted num">Page {page} of {pages}</span>
            <a className="button" href={href("ranking", { sort, page: page + 1 })} aria-disabled={page === pages} tabIndex={page === pages ? -1 : undefined}>Next</a>
          </nav>
        </>
      )}
    </section>
  );
}

export function FundView({ data, route }: { data: Data; route: Route }) {
  const fund = data.funds.find((f) => f.id === route.path[1]) ?? data.funds[0];
  const [open, setOpen] = useState<string | null>("1");
  const rank = [...data.funds].sort((a, b) => b.overall - a.overall).indexOf(fund) + 1;

  return (
    <section aria-labelledby="fund-title">
      <header className="view-head fund-head">
        <div>
          <h1 id="fund-title">{fund.name}</h1>
          <p className="muted">
            Rank {rank} of {data.funds.length}. Benchmark {fund.benchmark}. Assets {formatValue(fund.aum, "Cr")}.
          </p>
          <p className="muted small">
            NAV as of {formatDate(fund.asOf.nav)}, portfolio as of {formatDate(fund.asOf.portfolio)}, AMFI data as of {formatDate(fund.asOf.amfi)}.
          </p>
        </div>
        <label className="picker">
          <span className="label">Show another fund</span>
          <select value={fund.id} onChange={(e) => go(href(`fund/${e.target.value}`))}>
            {data.funds.map((f) => <option key={f.id} value={f.id}>{shortName(f.name)}</option>)}
          </select>
        </label>
      </header>
      <div className="overall">
        <span className="overall-num num">{fund.overall.toFixed(2)}</span>
        <span className="muted">overall, out of {data.marks}. Category average {data.category.overall.toFixed(2)}.</span>
      </div>
      <div className="tests">
        {data.tests.map((t) => {
          const isOpen = open === t.id;
          return (
            <div className="test" key={t.id}>
              <button type="button" className="test-toggle" aria-expanded={isOpen} aria-controls={`test-${t.id}`} onClick={() => setOpen(isOpen ? null : t.id)}>
                <span className="test-name">{t.name}</span>
                <span className="muted">weight {Math.round(t.weight * 100)}%</span>
                <Score value={fund.tests[t.id]} max={data.marks} />
              </button>
              <div id={`test-${t.id}`} hidden={!isOpen} className="table-wrap">
                <table className="list">
                  <thead><tr><th scope="col">Metric</th><th scope="col">Value</th><th scope="col">Category</th><th scope="col">Score</th><th scope="col" className="wide-only">Band</th><th scope="col" className="wide-only">Source</th></tr></thead>
                  <tbody>
                    {data.metrics.filter((m) => m.test === t.id).map((m) => (
                      <tr key={m.code}>
                        <td><span className="code num">{m.code}</span> {m.name}</td>
                        <td className="num">{formatValue(fund.values[m.code], m.unit)}</td>
                        <td className="num muted">{formatValue(data.category.values[m.code], m.unit)}</td>
                        <td><Score value={fund.scores[m.code] ?? 0} /></td>
                        <td className="muted wide-only">{m.band}</td>
                        <td className="muted wide-only">{m.source}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

export function Health({ data }: { data: Data }) {
  const { failures, unavailable, caveats } = data.health;
  return (
    <section aria-labelledby="health-title">
      <header className="view-head">
        <h1 id="health-title">Data health</h1>
        <p className="muted">Last updated {new Date(data.generatedAt).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}.</p>
      </header>
      <dl className="asof">
        <div><dt>Scored</dt><dd className="num">{data.funds.length} funds</dd></div>
        <div><dt>Excluded</dt><dd className="num">{data.excluded.length} funds</dd></div>
        <div><dt>Failed fetches</dt><dd className="num">{failures.length}</dd></div>
        <div><dt>Risk-free rate</dt><dd className="num">{data.riskFree === null ? "–" : `${data.riskFree.toFixed(2)}%`}</dd></div>
      </dl>
      <h2>Problems in the last run</h2>
      {failures.length === 0 && unavailable.length === 0 ? (
        <p className="empty">Every source answered. Nothing is stale.</p>
      ) : (
        <div className="table-wrap">
          <table className="list">
            <thead><tr><th scope="col">Fund</th><th scope="col">Problem</th></tr></thead>
            <tbody>
              {unavailable.map((u) => <tr key={u.name}><td>{u.name}</td><td>Not scored: {u.fields.join(", ")} older than six weeks</td></tr>)}
              {failures.map((f, i) => <tr key={i}><td>{f.fund === "*" ? "All funds" : f.fund}</td><td>{f.source}: {f.error}</td></tr>)}
            </tbody>
          </table>
        </div>
      )}
      <h2>Known caveats</h2>
      <ul className="caveats">{caveats.map((c) => <li key={c}>{c}</li>)}</ul>
    </section>
  );
}
