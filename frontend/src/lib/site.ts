import type { IconName } from "@/components/shell/icons";

type NavItem = { href: string; label: string; group: "workspace" | "evidence" | "learn"; icon: IconName; desc: string; primary?: boolean };

export const NAV: NavItem[] = [
  { href: "/analyze", label: "Analyze", group: "workspace", icon: "plus", desc: "Trace a plan or enter dimensions, then run" },
  { href: "/runs", label: "Runs", group: "workspace", icon: "runs", desc: "Stored analyses and their findings", primary: true },
  { href: "/compare", label: "Compare", group: "workspace", icon: "compare", desc: "Runs and packages side by side", primary: true },
  { href: "/viewer", label: "3D Viewer", group: "workspace", icon: "cube", desc: "Solid, X-ray and section views", primary: true },
  { href: "/reports", label: "Reports", group: "workspace", icon: "report", desc: "Printable reports and action plans", primary: true },
  { href: "/validation", label: "Validation", group: "evidence", icon: "shield", desc: "Gates G1–G4 and their evidence" },
  { href: "/methodology", label: "Methodology", group: "learn", icon: "book", desc: "How the engines work, with equations" },
  { href: "/catalog", label: "Catalog", group: "evidence", icon: "layers", desc: "Interventions, effects and cost ranges" },
  { href: "/about", label: "About", group: "learn", icon: "info", desc: "Positioning, data and licenses" },
];

export const GITHUB_URL = process.env.NEXT_PUBLIC_GITHUB_URL || null;
export const AUTH_ENABLED = process.env.NEXT_PUBLIC_AUTH_ENABLED === "true";
export const VERSION = "0.3.0";

export const POSITIONING =
  "Decision support, not certified engineering advice. Results come from a simplified model that is not yet independently validated.";

export const isActive = (path: string, href: string) => path === href || path.startsWith(`${href}/`);
