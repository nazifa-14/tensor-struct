import Link from "next/link";

export default function NotFound() {
  return (
    <div className="blueprint my-16 border border-concrete-200 p-10 text-center">
      <p className="font-mono text-xs uppercase tracking-widest text-accent">404 · section not found</p>
      <h1 className="mt-2 font-display text-3xl font-semibold">Nothing is drawn here.</h1>
      <Link href="/" className="mt-6 inline-block border border-ink px-4 py-2 text-sm">Back to home</Link>
    </div>
  );
}
