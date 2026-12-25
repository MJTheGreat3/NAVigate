import { useEffect, useState } from "react";

export type Values = Record<string, number | null>;

export interface Fund {
  id: string;
  name: string;
  aum: number;
  benchmark: string;
  values: Values;
  scores: Record<string, number>;
  tests: Record<string, number>;
  overall: number;
  asOf: { nav: string; portfolio: string; amfi: string; fetched: string };
}

export interface Metric {
  code: string;
  test: string;
  name: string;
  description: string;
  weight: number;
  band: string;
  source: string;
  unit: string;
}

export type Category = "large" | "flexi";

export interface Data {
  kind: { id: Category; label: string; minAum: number };
  generatedAt: string;
  asOf: string;
  riskFree: number | null;
  marks: number;
  tests: { id: string; name: string; weight: number }[];
  metrics: Metric[];
  funds: Fund[];
  category: { values: Values; scores: Record<string, number>; tests: Record<string, number>; overall: number; size: number };
  excluded: { name: string; reason: string }[];
  health: {
    unavailable: { name: string; fields: string[] }[];
    failures: { fund: string; source: string; error: string }[];
    caveats: string[];
  };
}

export interface History {
  dates: string[];
  funds: Record<string, Record<string, (number | null)[]>>;
  category: Record<string, (number | null)[]>;
}

export type Load<T = Data> = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; data: T };

function useJson<T>(file: string): Load<T> {
  const [load, setLoad] = useState<Load<T>>({ state: "loading" });
  useEffect(() => {
    setLoad({ state: "loading" });
    fetch(`${import.meta.env.BASE_URL}${file}`, { cache: "no-cache" })
      .then((r) => {
        if (!r.ok) throw new Error(`${file} returned ${r.status}`);
        return r.json() as Promise<T>;
      })
      .then((data) => setLoad({ state: "ready", data }))
      .catch((e: Error) => setLoad({ state: "error", message: e.message }));
  }, [file]);
  return load;
}

export const useData = (category: Category) => useJson<Data>(`data/${category}.json`);
export const useHistory = (category: Category) => useJson<History>(`data/${category}-history.json`);

/** "HDFC Large Cap Fund" or "HDFC Flexi Cap Fund" -> "HDFC". Fund houses are what people say. */
export const shortName = (name: string) =>
  name.replace(/\s*(large|flexi)\s?cap\s*(fund)?/i, "").replace(/\s*fund$/i, "").trim() || name;

/** Two decimals, with anything that rounds to zero shown as 0.00 rather than -0.00. */
export const fixed2 = (v: number) => (Math.abs(v) < 0.005 ? 0 : v).toFixed(2);
/** A change with its sign: +0.18, -0.29, 0.00. */
export const signed2 = (v: number) => `${Math.abs(v) >= 0.005 && v > 0 ? "+" : ""}${fixed2(v)}`;

const pct = (v: number) => `${fixed2(v)}%`;

export function formatValue(v: number | null | undefined, unit: string): string {
  if (v === null || v === undefined) return "–";
  if (unit === "%") return pct(v);
  if (unit === "pp") return `${signed2(v)} pp`;
  if (unit === "Cr") return `₹${Math.round(v).toLocaleString("en-IN")} Cr`;
  return fixed2(v);
}

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
