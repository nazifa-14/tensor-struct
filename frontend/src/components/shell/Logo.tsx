import Link from "next/link";

/** Cement droplet inside a section-cut square: the brand mark. */
export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex shrink-0 items-center gap-2 font-display text-lg font-semibold tracking-tight" aria-label="tensor-struct home">
      <svg width={compact ? 22 : 26} height={compact ? 22 : 26} viewBox="0 0 26 26" aria-hidden>
        <rect x="1" y="1" width="24" height="24" fill="none" stroke="var(--color-ink)" />
        <path d="M1 18H6M20 18H25" stroke="var(--color-ink)" />
        <path d="M13 5C13 5 7.5 12 7.5 15.5a5.5 5.5 0 0 0 11 0C18.5 12 13 5 13 5Z" fill="var(--color-accent)" />
      </svg>
      <span>tensor-struct</span>
    </Link>
  );
}
