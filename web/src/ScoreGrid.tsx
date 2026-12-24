import { type Data, type Fund, formatValue, shortName } from "./data";
import { useSlidingThumb } from "./motion";
import { href } from "./router";

export const TABS = [
  { id: "overview", label: "Overview" },
  { id: "1", label: "Returns" },
  { id: "2", label: "Portfolio" },
  { id: "3", label: "Safety" },
  { id: "4", label: "Cost & size" },
];

/** A 0-1 score as a pressed groove with an ink fill, plus the figure. */
export function Score({ value, max = 1 }: { value: number; max?: number }) {
  return (
    <span className="score" style={{ "--s": value / max } as React.CSSProperties}>
      <span className="score-groove" aria-hidden="true"><span className="score-fill" /></span>
      <span className="score-num num">{max === 1 ? value.toFixed(2) : value.toFixed(1)}</span>
    </span>
  );
}

export function TestTabs({ base, current, query }: { base: string; current: string; query?: Record<string, string> }) {
  const ref = useSlidingThumb<HTMLElement>(current);
  return (
    <nav className="tabs" aria-label="Test" ref={ref}>
      <span className="thumb" aria-hidden="true" />
      {TABS.map((t) => (
        <a key={t.id} href={href(`${base}/${t.id}`, query)} className="tab" aria-current={t.id === current ? "page" : undefined}>
          {t.label}
        </a>
      ))}
    </nav>
  );
}

/** Funds as columns, the category average last; rows are tests (overview) or one test's metrics. */
export function ScoreGrid({ data, funds, tab }: { data: Data; funds: Fund[]; tab: string }) {
  const columns = [...funds.map((f) => ({ key: f.id, fund: f })), { key: "category", fund: null }];
  const head = (
    <thead>
      <tr>
        <th scope="col" className="row-head">{tab === "overview" ? "Test" : "Metric"}</th>
        {columns.map(({ key, fund }) => (
          <th scope="col" key={key} className={fund ? "" : "category"}>
            {fund ? <a href={href(`fund/${fund.id}`)}>{shortName(fund.name)}</a> : "Category avg"}
            <span className="sub num">{fund ? formatValue(fund.aum, "Cr") : `${data.funds.length} funds`}</span>
          </th>
        ))}
      </tr>
    </thead>
  );

  if (tab === "overview") {
    return (
      <div className="table-wrap">
        <table className="grid">
          {head}
          <tbody>
            {data.tests.map((t) => (
              <tr key={t.id}>
                <th scope="row" className="row-head">
                  {t.name}<span className="sub">weight {Math.round(t.weight * 100)}%</span>
                </th>
                {columns.map(({ key, fund }) => (
                  <td key={key} className={fund ? "" : "category"}>
                    <Score value={(fund ?? data.category).tests[t.id]} max={data.marks} />
                  </td>
                ))}
              </tr>
            ))}
            <tr className="total">
              <th scope="row" className="row-head">Overall<span className="sub">out of {data.marks}</span></th>
              {columns.map(({ key, fund }) => (
                <td key={key} className={fund ? "" : "category"}>
                  <Score value={(fund ?? data.category).overall} max={data.marks} />
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    );
  }

  const metrics = data.metrics.filter((m) => m.test === tab);
  return (
    <div className="table-wrap">
      <table className="grid">
        {head}
        <tbody>
          {metrics.map((m) => (
            <tr key={m.code}>
              <th scope="row" className="row-head">
                <span className="code num">{m.code}</span> {m.name}
                <span className="sub">{m.band}</span>
              </th>
              {columns.map(({ key, fund }) => {
                const src = fund ?? data.category;
                return (
                  <td key={key} className={fund ? "" : "category"}>
                    <span className="value num">{formatValue(src.values[m.code], m.unit)}</span>
                    <Score value={src.scores[m.code] ?? 0} />
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
