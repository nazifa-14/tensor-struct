export const NAV = [
  { href: "/analyze", label: "Analyze", group: "workspace" },
  { href: "/runs", label: "Runs", group: "workspace" },
  { href: "/compare", label: "Compare", group: "workspace" },
  { href: "/viewer", label: "3D Viewer", group: "workspace" },
  { href: "/reports", label: "Reports", group: "workspace" },
  { href: "/validation", label: "Validation", group: "evidence" },
  { href: "/methodology", label: "Methodology", group: "learn" },
  { href: "/catalog", label: "Catalog", group: "evidence" },
  { href: "/about", label: "About", group: "learn" },
] as const;

export const GITHUB_URL = process.env.NEXT_PUBLIC_GITHUB_URL || null;
export const AUTH_ENABLED = process.env.NEXT_PUBLIC_AUTH_ENABLED === "true";
export const VERSION = "0.2.0";

export const POSITIONING =
  "Decision support, not certified engineering advice. Results come from a simplified model that is not yet independently validated.";

export const isActive = (path: string, href: string) => path === href || path.startsWith(`${href}/`);
