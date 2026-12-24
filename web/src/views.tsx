import { type Data, fixed2, formatDate, formatValue, shortName, signed2 } from "./data";
import { useSlidingThumb } from "./motion";
import { href, go, type Route } from "./router";
import { Picker } from "./Picker";
import { Score, ScoreGrid, TABS, TestTabs } from "./ScoreGrid";

const tabOf = (route: Route) => (TABS.some((t) => t.id === route.path[1]) ? route.path[1] : "overview");

export function Top5({ data, route }: { data: Data; route: Route }) {
  const tab = tabOf(route);
  return (
    <section aria-labelledby="top5-title">
      <header className="view-head">
        <h1 id="top5-title">Top 5 {data.kind.label} Funds</h1>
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
        <h1 id="compare-title">Compare With the Top 5</h1>
      </header>
      <div className="pickers">
        {slots.map((id, i) => (
          <Picker key={i} label={`Fund ${i + 1}`} value={id} placeholder="Choose a Fund" clear="Remove"
            options={others.map((f) => ({ value: f.id, label: shortName(f.name), disabled: f.id !== id && picked.includes(f.id) }))}
            onChange={(v) => setPicked(slots.map((s, j) => (j === i ? v : s)))} />
        ))}
      </div>
      <TestTabs base="compare" current={tab} query={picked.length ? { f: picked.join(",") } : undefined} />
      {picked.length === 0 && <p className="empty">Choose a fund above to see it beside the top 5</p>}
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
  { id: "4", label: "Cost & Size" },
  { id: "aum", label: "AUM" },
];

export function Ranking({ data, route }: { data: Data; route: Route }) {
  const showExcluded = route.path[1] === "excluded";
  const sort = COLUMNS.some((c) => c.id === route.query.get("sort")) ? route.query.get("sort")! : "overall";
  const dir = route.query.get("dir") === "asc" ? "asc" : "desc";
  const sorted = [...data.funds].sort((a, b) => {
    const key = (f: typeof a) => (sort === "overall" ? f.overall : sort === "aum" ? f.aum : f.tests[sort]);
    return dir === "asc" ? key(a) - key(b) : key(b) - key(a);
  });
  const pages = Math.ceil(sorted.length / PAGE);
  const page = Math.min(Math.max(1, Number(route.query.get("page")) || 1), pages);
  const rows = sorted.slice((page - 1) * PAGE, page * PAGE);
  const tabsRef = useSlidingThumb<HTMLElement>(showExcluded ? "excluded" : "scored");

  return (
    <section aria-labelledby="ranking-title">
      <header className="view-head">
        <h1 id="ranking-title">All {data.kind.label} Funds</h1>
      </header>
      <nav className="tabs" aria-label="Funds" ref={tabsRef}>
        <span className="thumb" aria-hidden="true" />
        <a className="tab" href={href("ranking")} aria-current={showExcluded ? undefined : "page"}>Scored ({data.funds.length})</a>
        <a className="tab" href={href("ranking/excluded")} aria-current={showExcluded ? "page" : undefined}>Excluded ({data.excluded.length})</a>
      </nav>
      {showExcluded && data.excluded.length > 0 ? (
        <div className="table-wrap">
          <table className="list">
            <thead><tr><th scope="col">Fund</th><th scope="col">Reason</th></tr></thead>
            <tbody>
              {data.excluded.map((e) => <tr key={e.name}><td>{e.name}</td><td className="muted">{e.reason}</td></tr>)}
            </tbody>
          </table>
        </div>
      ) : showExcluded ? (
        <p className="empty">No funds {data.kind.minAum ? `over ${formatValue(data.kind.minAum, "Cr")} ` : ""}are excluded this week</p>
      ) : (
        <>
          <div className="table-wrap">
            <table className="list">
              <thead>
                <tr>
                  <th scope="col" className="num">#</th>
                  <th scope="col">Fund</th>
                  {COLUMNS.map((c) => (
                    <th scope="col" key={c.id} aria-sort={c.id !== sort ? "none" : dir === "asc" ? "ascending" : "descending"}>
                      <a className="sort" href={href("ranking", { sort: c.id, dir: c.id === sort && dir === "desc" ? "asc" : undefined })}
                        aria-current={c.id === sort ? "true" : undefined}>
                        {c.label}
                        <svg className={`sort-arrow ${c.id === sort && dir === "asc" ? "up" : ""}`} width="14" height="14" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"><path d="m6 9 6 6 6-6" /></svg>
                      </a>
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
            <a className="button" href={href("ranking", { sort, dir: dir === "asc" ? dir : undefined, page: page - 1 })} aria-disabled={page === 1} tabIndex={page === 1 ? -1 : undefined}>Previous</a>
            <span className="muted num">Page {page} of {pages}</span>
            <a className="button" href={href("ranking", { sort, dir: dir === "asc" ? dir : undefined, page: page + 1 })} aria-disabled={page === pages} tabIndex={page === pages ? -1 : undefined}>Next</a>
          </nav>
        </>
      )}
    </section>
  );
}

export function FundView({ data, route }: { data: Data; route: Route }) {
  const fund = data.funds.find((f) => f.id === route.path[1]) ?? data.funds[0];
  const rank = [...data.funds].sort((a, b) => b.overall - a.overall).indexOf(fund) + 1;
  const gap = fund.overall - data.category.overall;

  return (
    <section aria-labelledby="fund-title">
      <header className="view-head fund-head">
        <div>
          <h1 id="fund-title">{fund.name}</h1>
          <p className="muted">{fund.benchmark} · {formatValue(fund.aum, "Cr")} · NAV {formatDate(fund.asOf.nav)}</p>
        </div>
        <Picker label="Fund" value={fund.id} options={data.funds.map((f) => ({ value: f.id, label: shortName(f.name) }))}
          onChange={(v) => go(href(`fund/${v}`))} />
      </header>
      <div className="hero">
        <div className="hero-score">
          <span className="label">Overall Score</span>
          <span className="hero-num num">{fixed2(fund.overall)}<span className="hero-max">/ {data.marks}</span></span>
        </div>
        <div className="hero-bar" style={{ "--s": fund.overall / data.marks, "--c": data.category.overall / data.marks } as React.CSSProperties}
          aria-hidden="true"><span className="score-fill" /><span className="hero-cat" /></div>
        <dl className="hero-facts">
          <div><dt>Rank</dt><dd className="num">{rank} of {data.funds.length}</dd></div>
          <div><dt>Category Avg</dt><dd className="num">{fixed2(data.category.overall)}</dd></div>
          <div><dt>vs Category</dt><dd className="num">{signed2(gap)}</dd></div>
        </dl>
      </div>
      <div className="tests">
        {data.tests.map((t) => (
          <article className="test" key={t.id} aria-labelledby={`test-${t.id}`}>
            <header className="test-head">
              <h2 id={`test-${t.id}`}>{t.name}</h2>
              <span className="muted small">{Math.round(t.weight * 100)}%</span>
              <Score value={fund.tests[t.id]} max={data.marks} />
            </header>
            <table className="list">
              <thead><tr><th scope="col">Metric</th><th scope="col">Value</th><th scope="col">Category</th><th scope="col">Score</th></tr></thead>
              <tbody>
                {data.metrics.filter((m) => m.test === t.id).map((m) => (
                  <tr key={m.code}>
                    <td>{m.name}</td>
                    <td className="num">{formatValue(fund.values[m.code], m.unit)}</td>
                    <td className="num muted">{formatValue(data.category.values[m.code], m.unit)}</td>
                    <td><Score value={fund.scores[m.code] ?? 0} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </article>
        ))}
      </div>
    </section>
  );
}

export function Health({ data }: { data: Data }) {
  const { failures, unavailable, caveats } = data.health;
  return (
    <section aria-labelledby="health-title">
      <header className="view-head">
        <h1 id="health-title">Data Health</h1>
        <p className="muted">Last updated {new Date(data.generatedAt).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}</p>
      </header>
      <dl className="asof">
        <div><dt>Scored</dt><dd className="num">{data.funds.length} funds</dd></div>
        <div><dt>Excluded</dt><dd className="num">{data.excluded.length} funds</dd></div>
        <div><dt>Failed Fetches</dt><dd className="num">{failures.length}</dd></div>
        <div><dt>Risk-Free Rate</dt><dd className="num">{data.riskFree === null ? "–" : `${data.riskFree.toFixed(2)}%`}</dd></div>
      </dl>
      <h2>Problems in the Last Run</h2>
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
      <h2>Known Caveats</h2>
      <ul className="caveats">{caveats.map((c) => <li key={c}>{c}</li>)}</ul>
    </section>
  );
}
