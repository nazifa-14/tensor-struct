"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { Canvas, useThree, type ThreeEvent } from "@react-three/fiber";
import { CameraControls, ContactShadows, Environment, Grid, Html, Lightformer, Line } from "@react-three/drei";
import { EffectComposer, N8AO, SMAA } from "@react-three/postprocessing";
import { buildingToMeshSpec, polygonCentroid, signedArea, type Facade, type GeometryInput, type MeshSpec, type Pt } from "@/lib/meshSpec";
import { heatColor } from "@/lib/heat";
import { MATERIALS } from "@/lib/tokens";
import { buildGeometries } from "./build";

export interface ViewerGeometry extends GeometryInput {
  facades: { edge: number; facade: Facade; length_m?: number; irradiation_kwh_m2?: number; exposure_class?: string }[];
  rooms?: { name: string; polygon: Pt[] }[];
}

export interface ModelInput {
  id: string;
  label?: string;
  geometry: ViewerGeometry;
  interventions: string[];
  /** Only from a stored run. null means no data, so no overlay. */
  overlay: { tempC: number; range: [number, number]; ach: number | null; achBase: number } | null;
}

export type CameraPreset = "iso" | "plan" | "front";

export interface SceneProps {
  models: ModelInput[];
  xray: number;
  section: number;
  preset: CameraPreset;
  presetNonce: number;
  showDimensions: boolean;
  highContrast: boolean;
  reducedMotion: boolean;
  lowPower: boolean;
  transparent?: boolean;
  interactive?: boolean;
  sun: { alt: number; az: number; path: { alt: number; az: number }[] } | null;
  onApi?: (api: { screenshot: () => string }) => void;
}

const GAP = 7;
const rad = Math.PI / 180;
const sunDir = (alt: number, az: number) =>
  new THREE.Vector3(Math.sin(az * rad) * Math.cos(alt * rad), Math.sin(alt * rad), -Math.cos(az * rad) * Math.cos(alt * rad));

interface Placed { model: ModelInput; spec: MeshSpec; offsetX: number }

function layout(models: ModelInput[]) {
  let cursor = 0;
  const placed: Placed[] = models.map((model) => {
    const has = (id: string) => model.interventions.includes(id);
    const spec = buildingToMeshSpec(model.geometry, {
      shading: has("external_shading"), vents: has("night_ventilation") || has("cross_ventilation"), roofInsulation: has("roof_insulation"),
    });
    const offsetX = cursor - spec.bounds.minX;
    cursor += spec.bounds.maxX - spec.bounds.minX + GAP;
    return { model, spec, offsetX };
  });
  const shift = (cursor - GAP) / 2;
  placed.forEach((p) => (p.offsetX -= shift));
  const minX = Math.min(...placed.map((p) => p.spec.bounds.minX + p.offsetX));
  const maxX = Math.max(...placed.map((p) => p.spec.bounds.maxX + p.offsetX));
  const minZ = Math.min(...placed.map((p) => p.spec.bounds.minZ));
  const maxZ = Math.max(...placed.map((p) => p.spec.bounds.maxZ));
  const height = Math.max(...placed.map((p) => p.spec.height)) + 3;
  const size = Math.max(maxX - minX, maxZ - minZ, height);
  return { placed, bounds: { minX, maxX, minZ, maxZ, height, size, cx: (minX + maxX) / 2, cz: (minZ + maxZ) / 2 } };
}

type Bounds = ReturnType<typeof layout>["bounds"];

/** Shared clipping planes: solid keeps x < c, wireframe keeps x > c, section keeps y < h. */
function usePlanes() {
  return useMemo(() => ({
    solid: new THREE.Plane(new THREE.Vector3(-1, 0, 0), 1e6),
    wire: new THREE.Plane(new THREE.Vector3(1, 0, 0), -1e6),
    section: new THREE.Plane(new THREE.Vector3(0, -1, 0), 1e6),
  }), []);
}

function Model({ placed, planes, highContrast, onHover, onRoom }: {
  placed: Placed;
  planes: ReturnType<typeof usePlanes>;
  highContrast: boolean;
  onHover: (h: Hover | null) => void;
  onRoom: (r: RoomPick) => void;
}) {
  const { model, spec, offsetX } = placed;
  const built = useMemo(() => buildGeometries(spec, offsetX), [spec, offsetX]);
  useEffect(() => () => built.dispose(), [built]);
  const has = (id: string) => model.interventions.includes(id);
  const coolRoof = has("cool_roof"), lowE = has("low_e_glazing"), film = has("window_film"), render = has("wall_insulation");
  const overlayColor = model.overlay ? heatColor(model.overlay.tempC, model.overlay.range) : null;

  const mats = useMemo(() => {
    const solid = [planes.solid, planes.section];
    const std = (color: string, extra: THREE.MeshStandardMaterialParameters = {}) =>
      new THREE.MeshStandardMaterial({ color, roughness: 0.9, clippingPlanes: solid, ...extra });
    return {
      concrete: std(highContrast ? "#ffffff" : render ? MATERIALS.render : MATERIALS.concrete),
      roof: std(highContrast ? "#ffffff" : coolRoof ? MATERIALS.coolRoof : MATERIALS.roof, { emissive: coolRoof && !highContrast ? "#2a2a26" : "#000000" }),
      roofLayer: std(MATERIALS.insulation),
      frame: std(MATERIALS.frame, { roughness: 0.5, metalness: 0.2 }),
      glass: new THREE.MeshPhysicalMaterial({
        color: lowE ? MATERIALS.glassLowE : film ? MATERIALS.glassFilm : MATERIALS.glass, transparent: true, opacity: 0.35, roughness: 0.08,
        metalness: 0.1, clearcoat: 1, clippingPlanes: solid, depthWrite: false,
      }),
      fin: std(highContrast ? "#ffffff" : MATERIALS.fin),
      vent: std(MATERIALS.vent),
      edges: new THREE.LineBasicMaterial({ color: highContrast ? "#000000" : MATERIALS.edge, transparent: !highContrast, opacity: highContrast ? 1 : 0.55, clippingPlanes: solid }),
      xray: new THREE.LineBasicMaterial({ color: highContrast ? "#000000" : MATERIALS.xray, transparent: true, opacity: 0.85, clippingPlanes: [planes.wire, planes.section] }),
    };
  }, [planes, highContrast, coolRoof, lowE, film, render]);
  useEffect(() => () => Object.values(mats).forEach((m) => m.dispose()), [mats]);

  const zoneMat = useMemo(() => overlayColor
    ? new THREE.MeshStandardMaterial({ color: overlayColor, transparent: true, opacity: 0.85, roughness: 1, clippingPlanes: [planes.section], depthWrite: false })
    : null, [overlayColor, planes]);
  useEffect(() => () => zoneMat?.dispose(), [zoneMat]);

  const hover = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const p: Pt = [e.point.x - offsetX, e.point.z];
    let best = spec.edges[0], bestD = Infinity;
    for (const ed of spec.edges) {
      const [x0, z0] = ed.p0, [x1, z1] = ed.p1;
      const t = Math.max(0, Math.min(1, ((p[0] - x0) * (x1 - x0) + (p[1] - z0) * (z1 - z0)) / (ed.length ** 2)));
      const d = Math.hypot(p[0] - (x0 + t * (x1 - x0)), p[1] - (z0 + t * (z1 - z0)));
      if (d < bestD) { bestD = d; best = ed; }
    }
    onHover({ placed, edge: best.edge, point: [e.point.x, e.point.y, e.point.z] });
  };

  const b = built.buckets;
  return (
    <group>
      {b.concrete && <mesh geometry={b.concrete} material={mats.concrete} castShadow receiveShadow onPointerMove={hover} onPointerOut={() => onHover(null)} />}
      {b.roof && <mesh geometry={b.roof} material={mats.roof} castShadow receiveShadow />}
      {b.roofLayer && <mesh geometry={b.roofLayer} material={mats.roofLayer} castShadow />}
      {b.frame && <mesh geometry={b.frame} material={mats.frame} castShadow />}
      {b.fin && <mesh geometry={b.fin} material={mats.fin} castShadow receiveShadow />}
      {b.vent && <mesh geometry={b.vent} material={mats.vent} />}
      {b.glass && <mesh geometry={b.glass} material={mats.glass} renderOrder={2} />}
      {b.zone && zoneMat && <mesh geometry={b.zone} material={zoneMat} renderOrder={1} />}
      <lineSegments geometry={built.edges} material={mats.edges} />
      <lineSegments geometry={built.edges} material={mats.xray} />
      {(model.geometry.rooms ?? []).map((r) => (
        <RoomShape key={r.name} room={r} offsetX={offsetX} section={planes.section} onPick={onRoom} />
      ))}
      {has("vegetation_shading") && <ShadeTrees spec={spec} offsetX={offsetX} />}
      {model.overlay?.ach != null && model.overlay.ach > model.overlay.achBase + 0.05 && (
        <Airflow spec={spec} offsetX={offsetX} ach={model.overlay.ach} />
      )}
      {model.label && (
        <Html position={[offsetX + (spec.bounds.minX + spec.bounds.maxX) / 2, spec.height + 4.2, (spec.bounds.minZ + spec.bounds.maxZ) / 2]} center>
          <span className="pointer-events-none whitespace-nowrap border border-ink bg-paper px-2 py-0.5 font-mono text-[11px] text-ink">{model.label}</span>
        </Html>
      )}
    </group>
  );
}

interface Hover { placed: Placed; edge: number; point: [number, number, number] }
interface RoomPick { name: string; area: number; at: [number, number, number] }

function RoomShape({ room, offsetX, section, onPick }: { room: { name: string; polygon: Pt[] }; offsetX: number; section: THREE.Plane; onPick: (r: RoomPick) => void }) {
  const geo = useMemo(() => {
    const g = new THREE.ShapeGeometry(new THREE.Shape(room.polygon.map(([x, z]) => new THREE.Vector2(x + offsetX, -z))));
    g.rotateX(-Math.PI / 2);
    g.translate(0, 0.34, 0);
    return g;
  }, [room, offsetX]);
  useEffect(() => () => geo.dispose(), [geo]);
  const [cx, cz] = polygonCentroid(room.polygon);
  const outline = [...room.polygon, room.polygon[0]].map(([x, z]) => [x + offsetX, 0.36, z] as [number, number, number]);
  return (
    <group>
      <mesh geometry={geo} onClick={(e) => { e.stopPropagation(); onPick({ name: room.name, area: Math.abs(signedArea(room.polygon)), at: [cx + offsetX, 0.6, cz] }); }}>
        <meshBasicMaterial color={MATERIALS.xray} transparent opacity={0.08} clippingPlanes={[section]} side={THREE.DoubleSide} />
      </mesh>
      <Line points={outline} color={MATERIALS.xray} lineWidth={1} dashed dashSize={0.3} gapSize={0.2} />
    </group>
  );
}

/** Intervention visual: shade trees along the east and west facades (the modelled effect is a cut in E/W sun). */
function ShadeTrees({ spec, offsetX }: { spec: MeshSpec; offsetX: number }) {
  const { minX, maxX, minZ, maxZ } = spec.bounds;
  const zs = [0.2, 0.5, 0.8].map((t) => minZ + t * (maxZ - minZ));
  const pos = [...zs.map((z) => [maxX + 2.4, z]), ...zs.map((z) => [minX - 2.4, z])];
  const h = Math.min(spec.height * 0.8, 9);
  return (
    <group>
      {pos.map(([x, z], i) => (
        <group key={i} position={[x + offsetX, 0, z]}>
          <mesh position={[0, h * 0.35, 0]} castShadow><cylinderGeometry args={[0.14, 0.2, h * 0.7, 6]} /><meshStandardMaterial color={MATERIALS.trunk} roughness={1} /></mesh>
          <mesh position={[0, h * 0.8, 0]} castShadow><icosahedronGeometry args={[Math.max(1.4, h * 0.28), 0]} /><meshStandardMaterial color="#8fa37e" roughness={1} flatShading /></mesh>
        </group>
      ))}
    </group>
  );
}

/** Double-headed arrows at ground-floor windows: magnitude from the run's ACH, direction not modelled. */
function Airflow({ spec, offsetX, ach }: { spec: MeshSpec; offsetX: number; ach: number }) {
  const len = Math.min(1.6, 0.25 + ach * 0.12);
  return (
    <group>
      {spec.windows.filter((w) => w.floor === 0).map((w, i) => {
        const e = spec.edges[w.edge];
        const ux = (e.p1[0] - e.p0[0]) / e.length, uz = (e.p1[1] - e.p0[1]) / e.length;
        const x = e.p0[0] + ux * w.offset + offsetX, z = e.p0[1] + uz * w.offset, y = w.sill + w.height / 2;
        const a: [number, number, number] = [x + e.normal[0] * (len + 0.2), y, z + e.normal[1] * (len + 0.2)];
        const b: [number, number, number] = [x - e.normal[0] * 0.6, y, z - e.normal[1] * 0.6];
        return <Line key={i} points={[a, b]} color={MATERIALS.xray} lineWidth={2} />;
      })}
    </group>
  );
}

function Dimensions({ bounds }: { bounds: Bounds }) {
  const { minX, maxX, minZ, maxZ, height } = bounds;
  const h = height - 3;
  const z = maxZ + 1.4, x = maxX + 1.4;
  const tick = (p: [number, number, number], d: [number, number, number]) =>
    [[p[0] - d[0], p[1] - d[1], p[2] - d[2]], [p[0] + d[0], p[1] + d[1], p[2] + d[2]]] as [number, number, number][];
  const label = (text: string, pos: [number, number, number]) => (
    <Html position={pos} center><span className="pointer-events-none bg-paper/90 px-1 font-mono text-[11px] text-ink">{text}</span></Html>
  );
  return (
    <group>
      <Line points={[[minX, 0.05, z], [maxX, 0.05, z]]} color={MATERIALS.edge} lineWidth={1} />
      <Line points={tick([minX, 0.05, z], [0, 0, 0.3])} color={MATERIALS.edge} lineWidth={1} />
      <Line points={tick([maxX, 0.05, z], [0, 0, 0.3])} color={MATERIALS.edge} lineWidth={1} />
      {label(`${(maxX - minX).toFixed(1)} m`, [(minX + maxX) / 2, 0.4, z])}
      <Line points={[[x, 0.05, minZ], [x, 0.05, maxZ]]} color={MATERIALS.edge} lineWidth={1} />
      <Line points={tick([x, 0.05, minZ], [0.3, 0, 0])} color={MATERIALS.edge} lineWidth={1} />
      <Line points={tick([x, 0.05, maxZ], [0.3, 0, 0])} color={MATERIALS.edge} lineWidth={1} />
      {label(`${(maxZ - minZ).toFixed(1)} m`, [x, 0.4, (minZ + maxZ) / 2])}
      <Line points={[[x, 0, z], [x, h, z]]} color={MATERIALS.edge} lineWidth={1} />
      <Line points={tick([x, h, z], [0.3, 0, 0])} color={MATERIALS.edge} lineWidth={1} />
      {label(`${h.toFixed(1)} m`, [x + 0.6, h / 2, z])}
    </group>
  );
}

function ScaleCues({ bounds }: { bounds: Bounds }) {
  const { minX, maxX, minZ, maxZ } = bounds;
  const trees: [number, number, number][] = [[minX - 3.2, maxZ + 1.5, 1], [maxX + 4, minZ + 1.5, 1.25], [minX - 2.6, minZ - 2, 0.85]];
  return (
    <group>
      <group position={[maxX + 1.6, 0, maxZ + 2.4]}>
        <mesh position={[0, 0.78, 0]} castShadow><capsuleGeometry args={[0.2, 1.05, 4, 8]} /><meshStandardMaterial color={MATERIALS.person} roughness={1} /></mesh>
        <mesh position={[0, 1.6, 0]} castShadow><sphereGeometry args={[0.13, 12, 8]} /><meshStandardMaterial color={MATERIALS.person} roughness={1} /></mesh>
      </group>
      {trees.map(([x, z, s], i) => (
        <group key={i} position={[x, 0, z]} scale={s}>
          <mesh position={[0, 1, 0]} castShadow><cylinderGeometry args={[0.12, 0.16, 2, 6]} /><meshStandardMaterial color={MATERIALS.trunk} roughness={1} /></mesh>
          <mesh position={[0, 3.2, 0]} castShadow><icosahedronGeometry args={[1.5, 0]} /><meshStandardMaterial color={MATERIALS.tree} roughness={1} flatShading /></mesh>
        </group>
      ))}
    </group>
  );
}

function Rig({ bounds, preset, presetNonce, reducedMotion, onApi }: Pick<SceneProps, "preset" | "presetNonce" | "reducedMotion" | "onApi"> & { bounds: Bounds }) {
  const controls = useRef<CameraControls>(null);
  const { gl, invalidate } = useThree();
  useEffect(() => {
    const c = controls.current;
    if (!c) return;
    const { cx, cz, size, height } = bounds;
    const d = size * 2.1, ty = (height - 3) / 2;
    const pos = preset === "plan" ? [cx, d * 1.7, cz + 0.01] : preset === "front" ? [cx, ty, cz + d * 1.35] : [cx + d * 0.8, ty + d * 0.6, cz + d * 0.95];
    c.setLookAt(pos[0], pos[1], pos[2], cx, preset === "plan" ? 0 : ty, cz, !reducedMotion);
    invalidate();
  }, [bounds, preset, presetNonce, reducedMotion, invalidate]);
  useEffect(() => {
    onApi?.({ screenshot: () => gl.domElement.toDataURL("image/png") });
  }, [gl, onApi]);
  return (
    <CameraControls ref={controls} makeDefault smoothTime={reducedMotion ? 0 : 0.35} minPolarAngle={0}
      maxPolarAngle={Math.PI / 2 - 0.04} minDistance={bounds.size * 0.6} maxDistance={bounds.size * 6} />
  );
}

function ClipUpdater({ planes, bounds, xray, section }: { planes: ReturnType<typeof usePlanes>; bounds: Bounds; xray: number; section: number }) {
  const { invalidate } = useThree();
  useEffect(() => {
    const m = 1;
    const c = bounds.maxX + m - xray * (bounds.maxX - bounds.minX + 2 * m);
    planes.solid.constant = xray <= 0 ? 1e6 : c;
    planes.wire.constant = xray <= 0 ? -1e6 : -c;
    planes.section.constant = section >= 1 ? 1e6 : section * (bounds.height - 3) + 0.05;
    invalidate();
  }, [planes, bounds, xray, section, invalidate]);
  return null;
}

export default function Scene(props: SceneProps) {
  const { models, xray, section, highContrast, lowPower, sun, transparent, interactive = true } = props;
  const { placed, bounds } = useMemo(() => layout(models), [models]);
  const planes = usePlanes();
  const [hover, setHover] = useState<Hover | null>(null);
  const [room, setRoom] = useState<RoomPick | null>(null);
  const R = bounds.size * 1.8;
  const light = sun && sun.alt > 0 ? sunDir(sun.alt, sun.az) : sunDir(42, 140);
  const lightPos = light.clone().multiplyScalar(R).add(new THREE.Vector3(bounds.cx, 0, bounds.cz));
  const path = sun?.path.filter((s) => s.alt > 0).map((s) => sunDir(s.alt, s.az).multiplyScalar(R).add(new THREE.Vector3(bounds.cx, 0, bounds.cz)).toArray() as [number, number, number]);
  const hovered = hover && hover.placed.spec.edges[hover.edge];
  const hoveredFacade = hover && hover.placed.model.geometry.facades.find((f) => f.edge === hover.edge);

  return (
    <Canvas shadows frameloop="demand" dpr={lowPower ? [1, 1.25] : [1, 1.75]}
      gl={{ preserveDrawingBuffer: true, alpha: Boolean(transparent), antialias: highContrast || lowPower }}
      camera={{ fov: 32, near: 0.1, far: 2000, position: [bounds.size * 2, bounds.size * 1.4, bounds.size * 2.4] }}
      onCreated={({ gl }) => { gl.localClippingEnabled = true; }}
      onPointerMissed={() => setRoom(null)}
      style={{ touchAction: "none" }}>
      {!transparent && <color attach="background" args={[highContrast ? "#ffffff" : MATERIALS.ground]} />}
      <ClipUpdater planes={planes} bounds={bounds} xray={xray} section={section} />
      <Rig bounds={bounds} preset={props.preset} presetNonce={props.presetNonce} reducedMotion={props.reducedMotion} onApi={props.onApi} />

      <hemisphereLight args={["#ffffff", "#d9d2c3", highContrast ? 1.6 : 0.55]} />
      <directionalLight castShadow position={lightPos.toArray()} intensity={highContrast ? 0.6 : sun && sun.alt <= 0 ? 0.3 : 2.2}
        shadow-mapSize={[2048, 2048]} shadow-bias={-0.0004} shadow-normalBias={0.02}
        shadow-camera-left={-bounds.size} shadow-camera-right={bounds.size} shadow-camera-top={bounds.size}
        shadow-camera-bottom={-bounds.size} shadow-camera-far={R * 3} />
      {!highContrast && (
        <Environment resolution={128} frames={1}>
          <Lightformer intensity={1.6} position={[0, 10, 0]} rotation-x={Math.PI / 2} scale={[20, 20, 1]} />
          <Lightformer intensity={0.8} position={[-12, 3, 6]} rotation-y={Math.PI / 2} scale={[10, 6, 1]} color="#f2e8ff" />
          <Lightformer intensity={0.6} position={[12, 3, -6]} rotation-y={-Math.PI / 2} scale={[10, 6, 1]} />
        </Environment>
      )}

      {placed.map((p) => (
        <Model key={p.model.id} placed={p} planes={planes} highContrast={highContrast}
          onHover={interactive ? setHover : () => undefined} onRoom={setRoom} />
      ))}

      <mesh rotation-x={-Math.PI / 2} position-y={0.001} receiveShadow>
        <planeGeometry args={[bounds.size * 12, bounds.size * 12]} />
        <shadowMaterial opacity={highContrast ? 0.1 : 0.16} />
      </mesh>
      {!highContrast && <ContactShadows position={[bounds.cx, 0.002, bounds.cz]} scale={bounds.size * 3} opacity={0.35} blur={2.4} far={8} resolution={512} frames={1} />}
      {!transparent && <Grid infiniteGrid position={[0, -0.01, 0]} cellSize={1} sectionSize={5} cellThickness={0.6} sectionThickness={1}
        cellColor={highContrast ? "#cccccc" : "#d6d0c4"} sectionColor={highContrast ? "#888888" : "#a09a8f"} fadeDistance={bounds.size * 5} fadeStrength={1.5} />}
      <ScaleCues bounds={bounds} />
      {props.showDimensions && <Dimensions bounds={bounds} />}

      {path && path.length > 1 && <Line points={path} color="#c08a3e" lineWidth={1} dashed dashSize={0.6} gapSize={0.4} />}
      {sun && sun.alt > 0 && (
        <mesh position={lightPos.toArray()}><sphereGeometry args={[bounds.size * 0.04, 16, 12]} /><meshBasicMaterial color="#e0a061" /></mesh>
      )}
      <Html position={[bounds.cx, 0.05, bounds.minZ - bounds.size * 0.45]} center>
        <span className="pointer-events-none font-mono text-xs font-bold text-accent">N</span>
      </Html>

      {hover && hovered && (
        <group>
          <Line points={[[hovered.p0[0] + hover.placed.offsetX, 0.08, hovered.p0[1]], [hovered.p1[0] + hover.placed.offsetX, 0.08, hovered.p1[1]]]} color="#a6461f" lineWidth={2} />
          <Html position={hover.point} style={{ pointerEvents: "none" }}>
            <div className="ml-3 w-max border border-ink bg-paper px-2 py-1 font-mono text-[11px] leading-snug text-ink">
              {hovered.facade} facade · {hovered.length.toFixed(1)} m · WWR {(hover.placed.model.geometry.wwr[hovered.facade] * 100).toFixed(0)}%
              {hoveredFacade?.exposure_class && <><br />exposure {hoveredFacade.exposure_class} · {hoveredFacade.irradiation_kwh_m2?.toFixed(0)} kWh/m² (run)</>}
            </div>
          </Html>
        </group>
      )}
      {room && (
        <Html position={room.at} center>
          <div className="w-max border border-ink bg-paper px-2 py-1 font-mono text-[11px] text-ink">{room.name} · {room.area.toFixed(1)} m² (traced)</div>
        </Html>
      )}

      {/* postprocessing does not preserve a transparent background, so the hero (transparent) skips it */}
      {!highContrast && !lowPower && !transparent && (
        <EffectComposer multisampling={0} enableNormalPass={false}>
          <N8AO halfRes aoRadius={1.6} intensity={2.2} distanceFalloff={0.8} />
          <SMAA />
        </EffectComposer>
      )}
    </Canvas>
  );
}
