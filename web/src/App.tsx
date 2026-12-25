import { useState } from "react";
import { type Category, formatDate, useData } from "./data";
import { Logo } from "./Logo";
import { useSlidingThumb, useTheme } from "./motion";
import { href, useRoute } from "./router";
import { Trends } from "./Trends";
import { Compare, FundView, Health, Ranking, Top5 } from "./views";

const VIEWS = [
  { id: "top5", label: "Top 5" },
  { id: "compare", label: "Compare" },
  { id: "ranking", label: "Ranking" },
  { id: "fund", label: "Fund" },
  { id: "trends", label: "Trends" },
  { id: "health", label: "Data Health" },
];

// Only categories with an id are scored; the rest are listed as coming.
const CATEGORIES: { id?: Category; label: string }[] = [
  { id: "large", label: "Large Cap" },
  { id: "flexi", label: "Flexi Cap" },
  { label: "Arbitrage" },
  { label: "Equity Savings" },
  { label: "Multi Asset" },
  { label: "Aggressive Hybrid" },
];
const CATEGORY_KEY = "navigate-category";

function savedCategory(): Category {
  try {
    return localStorage.getItem(CATEGORY_KEY) === "flexi" ? "flexi" : "large";
  } catch {
    return "large"; // storage blocked: start on large cap
  }
}

export default function App() {
  const [category, setCategory] = useState(savedCategory);
  const load = useData(category);
  const pick = (c: Category) => {
    setCategory(c);
    try {
      localStorage.setItem(CATEGORY_KEY, c);
    } catch {
      // storage blocked: the choice lasts for this visit only
    }
  };
  const route = useRoute();
  const view = VIEWS.some((v) => v.id === route.path[0]) ? route.path[0] : "top5";
  const viewsRef = useSlidingThumb<HTMLElement>(view);
  const { mode, toggle } = useTheme();
  // Remount (and so replay the entry animation and bar fills) when the view or its tab changes, not on every query change.
  const screen = category + (["top5", "compare", "ranking"].includes(view) ? route.path.slice(0, 2).join("/") || view : view);

  return (
    <>
      <header className="bar">
        <div className="container">
          <div className="bar-inner">
            <a className="wordmark" href={href("top5")} aria-label="NAVigate, top five"><Logo size={28} /><span className="wordmark-text">NAVigate</span></a>
            <nav className="views" aria-label="Views" ref={viewsRef}>
              <span className="thumb" aria-hidden="true" />
              {VIEWS.map((v) => (
                <a key={v.id} className="view-link" href={href(v.id)} aria-current={v.id === view ? "page" : undefined}>{v.label}</a>
              ))}
            </nav>
            {load.state === "ready" && <span className="asof-bar muted">As of {formatDate(load.data.asOf)}</span>}
            <button type="button" className="theme-toggle" onClick={(e) => toggle(e.currentTarget)}
              aria-label={mode === "dark" ? "Switch to light mode" : "Switch to dark mode"}>
              <svg key={mode} className="theme-icon" width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
                {mode === "dark" ? (
                  <><circle cx="12" cy="12" r="4.5" /><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8" /></>
                ) : (
                  <path d="M20.5 14.5A8.5 8.5 0 1 1 9.5 3.5a7 7 0 0 0 11 11z" />
                )}
              </svg>
            </button>
          </div>
        </div>
      </header>
      <div className="container shell">
      <aside className="side">
        <nav aria-label="Fund category">
          {CATEGORIES.map((c) => (
            <button key={c.label} type="button" className="side-item" disabled={!c.id} aria-pressed={c.id ? c.id === category : undefined}
              onClick={() => c.id && pick(c.id)}>
              {c.label}{!c.id && <span className="soon">Soon</span>}
            </button>
          ))}
        </nav>
      </aside>
      <main className="main">
        {load.state === "loading" && (
          <div className="skeleton" aria-busy="true" aria-label="Loading scores">
            <div className="sk-line sk-title" />
            <div className="sk-line" />
            <div className="sk-table" />
          </div>
        )}
        {load.state === "error" && (
          <div className="error" role="alert">
            <h1>Scores Could Not Be Loaded</h1>
            <p>{load.message}. Reload the page; if it keeps failing, the weekly run may not have published yet.</p>
          </div>
        )}
        {load.state === "ready" && (
          <div key={screen} className="view-enter">
            {view === "top5" && <Top5 data={load.data} route={route} />}
            {view === "compare" && <Compare data={load.data} route={route} />}
            {view === "ranking" && <Ranking data={load.data} route={route} />}
            {view === "fund" && <FundView data={load.data} route={route} />}
            {view === "trends" && <Trends data={load.data} route={route} category={category} />}
            {view === "health" && <Health data={load.data} />}
          </div>
        )}
      </main>
      </div>
    </>
  );
}
