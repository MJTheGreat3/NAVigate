import { useEffect, useId, useRef, useState } from "react";

export interface Option {
  value: string;
  label: string;
  disabled?: boolean;
}

/** A dropdown with a search box; options are listed A to Z. `clear` adds an entry that sets the value to "". */
export function Picker({ label, value, options, onChange, placeholder = "Choose", clear }: {
  label: string; value: string; options: Option[]; onChange: (value: string) => void; placeholder?: string; clear?: string;
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);

  const sorted = [...options].sort((a, b) => a.label.localeCompare(b.label));
  const q = query.trim().toLowerCase();
  const shown = [...(clear && value ? [{ value: "", label: clear }] : []), ...sorted.filter((o) => o.label.toLowerCase().includes(q))];
  const current = options.find((o) => o.value === value);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => !root.current?.contains(e.target as Node) && setOpen(false);
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);
  // Braces matter: newer Chrome returns a Promise from scrollIntoView, and React would call it as a cleanup.
  useEffect(() => {
    list.current?.children[active]?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  const show = () => {
    setQuery("");
    setActive(Math.max(0, shown.findIndex((o) => o.value === value)));
    setOpen(true);
  };
  const pick = (o?: Option) => {
    if (!o || o.disabled) return;
    onChange(o.value);
    setOpen(false);
  };
  const onKey = (e: React.KeyboardEvent) => {
    const step = (d: number) => {
      e.preventDefault();
      setActive((a) => (a + d + shown.length) % Math.max(shown.length, 1));
    };
    if (e.key === "ArrowDown") step(1);
    else if (e.key === "ArrowUp") step(-1);
    else if (e.key === "Enter") { e.preventDefault(); pick(shown[active]); }
    else if (e.key === "Escape") setOpen(false);
  };

  return (
    <div className="picker" ref={root}>
      <span className="label" id={`${id}-label`}>{label}</span>
      <button type="button" className="picker-button" aria-haspopup="listbox" aria-expanded={open} aria-labelledby={`${id}-label ${id}-value`}
        onClick={() => (open ? setOpen(false) : show())}>
        <span id={`${id}-value`} className={current ? "" : "muted"}>{current?.label ?? placeholder}</span>
        <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"><path d="m6 9 6 6 6-6" /></svg>
      </button>
      {open && (
        <div className="picker-pop">
          <input className="picker-search" type="search" placeholder="Search" autoFocus value={query} role="combobox"
            aria-expanded="true" aria-controls={`${id}-list`} aria-activedescendant={shown[active] ? `${id}-${active}` : undefined}
            aria-label={`Search ${label}`} onChange={(e) => { setQuery(e.target.value); setActive(0); }} onKeyDown={onKey} />
          <ul className="picker-list" role="listbox" id={`${id}-list`} ref={list} aria-labelledby={`${id}-label`}>
            {shown.map((o, i) => (
              <li key={o.value || "clear"} id={`${id}-${i}`} role="option" aria-selected={o.value === value} aria-disabled={o.disabled || undefined}
                className={`${i === active ? "active" : ""} ${o.value ? "" : "muted"}`} onPointerMove={() => setActive(i)} onClick={() => pick(o)}>
                {o.label}
              </li>
            ))}
            {shown.length === 0 && <li className="muted picker-none">No Matches</li>}
          </ul>
        </div>
      )}
    </div>
  );
}
