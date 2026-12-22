// MeshSpec -> merged three.js geometries, one per material bucket, so a building is a handful of draw calls.
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { MeshSpec, PartKind, Prism, Box } from "@/lib/meshSpec";

export type Bucket = "concrete" | "roof" | "roofLayer" | "frame" | "glass" | "fin" | "vent" | "zone";

const BUCKET: Record<PartKind, Bucket> = {
  wall: "concrete", slab: "concrete", parapet: "concrete", core: "concrete", plant: "concrete", plinth: "concrete",
  roof: "roof", roofLayer: "roofLayer", frame: "frame", glass: "glass", fin: "fin", vent: "vent", zone: "zone",
};
const OUTLINED: Bucket[] = ["concrete", "roof", "roofLayer", "frame", "fin", "vent"];

function boxGeometry(b: Box) {
  const g = new THREE.BoxGeometry(...b.size).toNonIndexed();
  g.rotateY(b.rotY);
  g.translate(...b.center);
  return g;
}

function prismGeometry(p: Prism) {
  const shape = new THREE.Shape(p.polygon.map(([x, z]) => new THREE.Vector2(x, -z)));
  const g = new THREE.ExtrudeGeometry(shape, { depth: p.y1 - p.y0, bevelEnabled: false });
  g.rotateX(-Math.PI / 2);
  g.translate(0, p.y0, 0);
  g.deleteAttribute("uv");
  const out = g.index ? g.toNonIndexed() : g;
  return out;
}

export interface Built {
  buckets: Partial<Record<Bucket, THREE.BufferGeometry>>;
  edges: THREE.BufferGeometry;
  dispose: () => void;
}

export function buildGeometries(spec: MeshSpec, offsetX = 0): Built {
  const parts: Partial<Record<Bucket, THREE.BufferGeometry[]>> = {};
  const add = (kind: PartKind, g: THREE.BufferGeometry) => {
    g.deleteAttribute("uv");
    if (offsetX) g.translate(offsetX, 0, 0);
    (parts[BUCKET[kind]] ??= []).push(g);
  };
  spec.boxes.forEach((b) => add(b.kind, boxGeometry(b)));
  spec.prisms.forEach((p) => add(p.kind, prismGeometry(p)));

  const buckets: Built["buckets"] = {};
  for (const [k, list] of Object.entries(parts) as [Bucket, THREE.BufferGeometry[]][]) {
    buckets[k] = mergeGeometries(list, false) ?? undefined;
    list.forEach((g) => g.dispose());
  }
  const edgeParts = OUTLINED.flatMap((k) => (buckets[k] ? [new THREE.EdgesGeometry(buckets[k], 25)] : []));
  const edges = mergeGeometries(edgeParts, false) ?? new THREE.BufferGeometry();
  edgeParts.forEach((g) => g.dispose());
  return {
    buckets,
    edges,
    dispose: () => {
      Object.values(buckets).forEach((g) => g?.dispose());
      edges.dispose();
    },
  };
}
