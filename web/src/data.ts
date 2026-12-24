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

export interface Data {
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

export const useData = () => useJson<Data>("data.json");
export const useHistory = () => useJson<History>("history.json");

/** "HDFC Large Cap Fund" -> "HDFC". Fund houses are what people say. */
export const shortName = (name: string) =>
  name.replace(/\s*large\s?cap\s*(fund)?/i, "").replace(/\s*fund$/i, "").trim() || name;

const pct = (v: number) => `${v.toFixed(2)}%`;

export function formatValue(v: number | null | undefined, unit: string): string {
  if (v === null || v === undefined) return "–";
  if (unit === "%") return pct(v);
  if (unit === "pp") return `${v > 0 ? "+" : ""}${v.toFixed(2)} pp`;
  if (unit === "Cr") return `₹${Math.round(v).toLocaleString("en-IN")} Cr`;
  return v.toFixed(2);
}

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
