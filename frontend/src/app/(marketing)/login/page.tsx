import { notFound } from "next/navigation";
import { AUTH_ENABLED } from "@/lib/site";

// Stub only: no authentication logic exists yet (Track E). Hidden unless NEXT_PUBLIC_AUTH_ENABLED=true.
export default function LoginPage() {
  if (!AUTH_ENABLED) notFound();
  return (
    <div className="mx-auto my-16 max-w-md border border-concrete-200 bg-surface p-8">
      <h1 className="font-display text-2xl font-semibold">Sign in</h1>
      <p className="mt-3 text-sm text-ink-2">
        Accounts are not available yet. Runs in this build are public precomputed demos or anonymous live runs.
      </p>
    </div>
  );
}
