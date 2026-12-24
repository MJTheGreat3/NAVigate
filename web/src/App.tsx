import { formatDate, useData } from "./data";
import { Logo } from "./Logo";
import { href, useRoute } from "./router";
import { Trends } from "./Trends";
import { Compare, FundView, Health, Ranking, Top5 } from "./views";

const VIEWS = [
  { id: "top5", label: "Top 5" },
  { id: "compare", label: "Compare" },
  { id: "ranking", label: "Ranking" },
  { id: "fund", label: "Fund" },
  { id: "trends", label: "Trends" },
  { id: "health", label: "Data health" },
];

export default function App() {
  const load = useData();
  const route = useRoute();
  const view = VIEWS.some((v) => v.id === route.path[0]) ? route.path[0] : "top5";

  return (
    <>
      <header className="bar">
        <div className="container">
          <div className="bar-inner">
            <a className="wordmark" href={href("top5")} aria-label="NAVigate, top five"><Logo size={28} />NAVigate</a>
            <nav className="views" aria-label="Views">
              {VIEWS.map((v) => (
                <a key={v.id} className="view-link" href={href(v.id)} aria-current={v.id === view ? "page" : undefined}>{v.label}</a>
              ))}
            </nav>
            {load.state === "ready" && <span className="asof-bar muted">As of {formatDate(load.data.asOf)}</span>}
          </div>
        </div>
      </header>
      <main className="container main">
        {load.state === "loading" && (
          <div className="skeleton" aria-busy="true" aria-label="Loading scores">
            <div className="sk-line sk-title" />
            <div className="sk-line" />
            <div className="sk-table" />
          </div>
        )}
        {load.state === "error" && (
          <div className="error" role="alert">
            <h1>The scores could not be loaded</h1>
            <p>{load.message}. Reload the page; if it keeps failing, the weekly run may not have published yet.</p>
          </div>
        )}
        {load.state === "ready" && (
          <>
            {view === "top5" && <Top5 data={load.data} route={route} />}
            {view === "compare" && <Compare data={load.data} route={route} />}
            {view === "ranking" && <Ranking data={load.data} route={route} />}
            {view === "fund" && <FundView data={load.data} route={route} />}
            {view === "trends" && <Trends data={load.data} route={route} />}
            {view === "health" && <Health data={load.data} />}
          </>
        )}
      </main>
    </>
  );
}
