import { useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

/** A spring with a little overshoot: the "inertia" in tab switches. Mirrors --ease-spring in app.css. */
const SPRING =
  "linear(0, 0.009, 0.035 2.1%, 0.141, 0.281 6.7%, 0.723 12.9%, 0.938 16.7%, 1.017, 1.077, 1.121, 1.149 24.3%, 1.159, 1.163, 1.161, 1.154 29.9%, 1.129 32.8%, 1.051 39.6%, 1.017 43.1%, 0.991, 0.977 51%, 0.974 53.8%, 0.975 57.1%, 0.997 69.8%, 1.003 76.9%, 1)";

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Last thumb position per nav (by aria-label), kept outside React so a nav that remounts with its view still springs from where it was.
const lastPlace = new Map<string, { x: number; w: number }>();

/**
 * Slides a `.thumb` inside the returned nav ref to the link marked aria-current (or button marked aria-pressed), springing from where it was.
 * FLIP: the thumb is placed at its new size at once, then animated from the old position with transform only.
 */
export function useSlidingThumb<T extends HTMLElement>(current: string) {
  const ref = useRef<T>(null);
  useLayoutEffect(() => {
    const nav = ref.current;
    const thumb = nav?.querySelector<HTMLElement>(".thumb");
    if (!nav || !thumb) return;
    const place = (animate: boolean) => {
      const link = nav.querySelector<HTMLElement>('[aria-current="page"], [aria-pressed="true"]');
      thumb.style.opacity = link ? "1" : "0";
      if (!link) return;
      const to = { x: link.offsetLeft, w: link.offsetWidth };
      Object.assign(thumb.style, { width: `${to.w}px`, height: `${link.offsetHeight}px`, top: `${link.offsetTop}px`, transform: `translateX(${to.x}px)` });
      const key = nav.getAttribute("aria-label") ?? "";
      const from = lastPlace.get(key);
      lastPlace.set(key, to);
      if (animate && from && (from.x !== to.x || from.w !== to.w) && !reducedMotion()) {
        thumb.animate(
          [{ transform: `translateX(${from.x}px) scaleX(${from.w / to.w})` }, { transform: `translateX(${to.x}px)` }],
          { duration: 650, easing: SPRING },
        );
      }
    };
    place(true);
    // Re-measure without animating when the nav resizes: window resizes and the web font swapping in.
    const ro = new ResizeObserver(() => place(false));
    for (const el of [nav, ...nav.children]) ro.observe(el);
    return () => ro.disconnect();
  }, [current]);
  return ref;
}

type Mode = "light" | "dark";
const KEY = "navigate-theme";

/** Light or dark, starting from the saved choice or the device setting; the switch spreads out from the toggle. */
export function useTheme() {
  const [mode, setMode] = useState<Mode>(
    () => (document.documentElement.dataset.mode as Mode | undefined) ?? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"),
  );
  const toggle = (button: HTMLElement) => {
    const next: Mode = mode === "dark" ? "light" : "dark";
    const apply = () => {
      document.documentElement.dataset.mode = next;
      flushSync(() => setMode(next));
      try {
        localStorage.setItem(KEY, next);
      } catch {
        // storage blocked (private window): the choice lasts for this visit only
      }
    };
    if (!document.startViewTransition || reducedMotion()) return apply();
    const r = button.getBoundingClientRect();
    const [x, y] = [r.left + r.width / 2, r.top + r.height / 2];
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    document.startViewTransition(apply).ready.then(() =>
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: 650, easing: "cubic-bezier(0.65, 0, 0.35, 1)", pseudoElement: "::view-transition-new(root)" },
      ),
    );
  };
  return { mode, toggle };
}
