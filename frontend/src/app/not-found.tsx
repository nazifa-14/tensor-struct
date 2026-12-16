import { ButtonLink } from "@/components/ui/primitives";

export default function NotFound() {
  return (
    <main id="main" className="mx-auto max-w-page px-4">
      <div className="blueprint my-16 flex flex-col items-center gap-3 border border-concrete-200 p-12 text-center">
        <p className="font-mono text-xs uppercase tracking-widest text-accent">404 · section not found</p>
        <h1 className="font-display text-2xl font-semibold">Nothing is drawn here.</h1>
        <p className="text-sm text-ink-2">The page may have moved, or the run id is not in this data set.</p>
        <div className="mt-2 flex gap-3">
          <ButtonLink href="/" variant="primary">Home</ButtonLink>
          <ButtonLink href="/runs">Stored runs</ButtonLink>
        </div>
      </div>
    </main>
  );
}
