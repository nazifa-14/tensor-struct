"use client";
import { useState } from "react";
import { Table } from "@/components/ui/Table";
import { Dialog, Drawer, Stepper, Tabs, Tooltip } from "@/components/ui/interactive";
import {
  Badge, Button, Card, DimensionLine, EmptyState, ErrorState, IllustrativeBadge, MetricTile, PageHeader,
  SectionDivider, Skeleton, StatusBadge, StatusChip,
} from "@/components/ui/primitives";
import { HEAT_GRADIENT } from "@/lib/tokens";

const COLORS = [
  ["paper", "Base"], ["paper-2", "Raised base"], ["concrete-100", "Concrete 100"], ["concrete-200", "Hairline"],
  ["concrete-400", "Concrete 400"], ["concrete-600", "Muted text"], ["ink", "Ink / graphite"], ["ink-2", "Secondary text"],
  ["accent", "Accent (terracotta)"], ["accent-soft", "Accent tint"], ["steel", "Info / data"], ["blueprint", "X-ray lines"],
];
const STATUSES = ["passed", "partial", "pending", "unverified", "failed"] as const;
const TYPE = [
  ["text-hero font-display font-semibold", "Display 52 / Space Grotesk"],
  ["text-2xl font-display font-semibold", "Heading 32 / Space Grotesk"],
  ["text-lg font-display font-semibold", "Subheading 20 / Space Grotesk"],
  ["text-base", "Body 16 / Inter"],
  ["text-xs font-mono", "Data 13 / JetBrains Mono · run 14ec7e99bb49"],
];

export default function DesignPage() {
  const [tab, setTab] = useState<"a" | "b" | "c">("a");
  const [dialog, setDialog] = useState(false);
  const [drawer, setDrawer] = useState(false);

  return (
    <div className="flex flex-col gap-10">
      <PageHeader eyebrow="Design system" title="Tokens and components">
        Reference for every screen. Sample values on this page are placeholders and carry the Illustrative badge.
      </PageHeader>

      <Card title="Colour" eyebrow="Tokens">
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {COLORS.map(([token, name]) => (
            <li key={token} className="flex items-center gap-3">
              <span className="h-10 w-10 border border-concrete-200" style={{ background: `var(--color-${token})` }} />
              <span className="text-sm">{name}<br /><code className="font-mono text-[11px] text-ink-2">--color-{token}</code></span>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-sm">Heat scale (data overlays only):</p>
        <div className="mt-1 h-3 w-64" style={{ background: HEAT_GRADIENT }} />
        <p className="mt-4 text-sm">Status set (symbol + word + colour):</p>
        <div className="mt-1 flex flex-wrap gap-2">
          {STATUSES.map((s) => <StatusBadge key={s} status={s} />)}
          <IllustrativeBadge />
        </div>
      </Card>

      <Card title="Type scale" eyebrow="Tokens">
        <div className="flex flex-col gap-3">
          {TYPE.map(([cls, label]) => <p key={label} className={cls}>{label}</p>)}
        </div>
      </Card>

      <Card title="Space and structure" eyebrow="Tokens">
        <div className="flex items-end gap-3">
          {[4, 8, 16, 24, 32, 48, 64].map((s) => (
            <div key={s} className="flex flex-col items-center gap-1">
              <span className="bg-accent" style={{ width: 12, height: s }} />
              <span className="font-mono text-[10px]">{s}</span>
            </div>
          ))}
        </div>
        <p className="mt-4 text-sm text-ink-2">12-column grid, 1200 px content width, hairline borders, sharp or chamfered corners.</p>
        <div className="mt-4 grid grid-cols-12 gap-2">
          {Array.from({ length: 12 }, (_, i) => <div key={i} className="h-8 bg-accent-soft" />)}
        </div>
      </Card>

      <Card title="Motifs" eyebrow="Use sparingly">
        <div className="grid gap-4 md:grid-cols-4">
          <div className="blueprint h-24 border border-concrete-200" title="Blueprint grid" />
          <div className="hatch-concrete h-24 border border-concrete-200" title="Concrete hatch" />
          <div className="hatch-insulation h-24 border border-concrete-200" title="Insulation hatch" />
          <div className="hatch-glazing h-24 border border-concrete-200" title="Glazing hatch" />
        </div>
        <div className="mt-4 flex flex-col gap-3">
          <SectionDivider variant="truss" />
          <SectionDivider variant="cubes" />
          <SectionDivider variant="cut" />
          <DimensionLine label="Dimension line" />
        </div>
      </Card>

      <Card title="Controls" eyebrow="Components">
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="primary">Primary</Button>
          <Button variant="accent">Accent</Button>
          <Button>Secondary</Button>
          <Button variant="ghost">Ghost</Button>
          <Button disabled>Disabled</Button>
          <Tooltip content="Tooltips open on hover and keyboard focus"><Button size="sm">Hover or focus me</Button></Tooltip>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Badge>Neutral</Badge><Badge tone="accent">Accent</Badge><Badge tone="steel">Steel</Badge><Badge tone="warn">Warning</Badge>
          <StatusChip label="Demo" value="precomputed runs" />
        </div>
        <div className="mt-4"><Tabs label="Example tabs" value={tab} onChange={setTab} tabs={[{ id: "a", label: "Solid" }, { id: "b", label: "X-ray" }, { id: "c", label: "Split" }]} /></div>
        <div className="mt-4 flex gap-3">
          <Button onClick={() => setDialog(true)}>Open dialog</Button>
          <Button onClick={() => setDrawer(true)}>Open drawer</Button>
        </div>
        <Dialog open={dialog} onClose={() => setDialog(false)} title="Dialog">Native dialog: Esc closes it and focus returns.</Dialog>
        <Drawer open={drawer} onClose={() => setDrawer(false)} title="Drawer">Side panel for package details.</Drawer>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <Card title="Metric tile and stepper" eyebrow="Components" actions={<IllustrativeBadge />}>
          <div className="grid grid-cols-2 gap-3">
            <MetricTile label="Metric" value="0.0" unit="unit" note="Placeholder value" />
            <MetricTile label="Range" value="0 – 0" note="Placeholder range" />
          </div>
          <div className="mt-4">
            <Stepper steps={[
              { id: "1", label: "Upload", state: "complete" },
              { id: "2", label: "Scale", state: "current", hint: "Click two points" },
              { id: "3", label: "Trace", state: "upcoming" },
              { id: "4", label: "Run", state: "blocked", hint: "Confirm geometry first" },
            ]} />
          </div>
        </Card>
        <Card title="Table" eyebrow="Components" actions={<IllustrativeBadge />}>
          <Table minWidth={320} rowKey={(r) => r.id} highlight={(r) => r.id === "B"} rows={[{ id: "A", v: "–" }, { id: "B", v: "–" }]}
            columns={[{ key: "id", header: "Row", cell: (r) => r.id }, { key: "v", header: "Value", cell: (r) => r.v, mono: true, align: "right" }]} />
        </Card>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <Skeleton label="Skeleton" />
        <EmptyState title="Empty state">Nothing stored yet.</EmptyState>
        <ErrorState message="Error state with a plain explanation." offline={false} />
      </div>
    </div>
  );
}
