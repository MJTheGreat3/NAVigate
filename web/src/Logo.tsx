/** The zigzag mark: an A whose right leg is shared with a V, the pair reading as an N. */
export function Logo({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" aria-hidden="true">
      <polyline points="12,84 32,16 52,84" fill="none" stroke="var(--color-accent)" strokeWidth="16" strokeLinecap="round" strokeLinejoin="round" />
      <line x1="24" y1="60" x2="40" y2="60" stroke="var(--color-accent)" strokeWidth="10" strokeLinecap="round" />
      <polyline points="52,84 72,16" fill="none" stroke="var(--color-ink)" strokeWidth="16" strokeLinecap="round" />
    </svg>
  );
}
