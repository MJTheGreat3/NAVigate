import { useEffect, useState } from "react";

/** Hash routes keep every view linkable on a static host: #/top5/returns, #/fund/hdfc-large-cap. */
export interface Route {
  path: string[];
  query: URLSearchParams;
}

const parse = (): Route => {
  const [path, query = ""] = window.location.hash.replace(/^#\/?/, "").split("?");
  return { path: path.split("/").filter(Boolean), query: new URLSearchParams(query) };
};

export function useRoute(): Route {
  const [route, setRoute] = useState(parse);
  useEffect(() => {
    const onChange = () => setRoute(parse());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export function href(path: string, query?: Record<string, string | number | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(query ?? {})) if (v !== undefined && v !== "") q.set(k, String(v));
  const s = q.toString();
  return `#/${path}${s ? `?${s}` : ""}`;
}

export const go = (to: string) => {
  window.location.hash = to.slice(1);
};
