"use client";
import { useMemo } from "react";
import { Canvas } from "@react-three/fiber";
import { Grid, Html, OrbitControls } from "@react-three/drei";
import { buildingToMeshSpec, type BuildingGeom } from "@/lib/meshSpec";
import { tempColor } from "@/lib/tempColor";

export interface MassingProps {
  building: BuildingGeom;
  interventions: string[];
  /** Indoor temperature driving the facade colour; null means no run data, so neutral concrete. */
  tempC: number | null;
  tempRange: [number, number];
  sun: { alt: number; az: number } | null;
}

export default function Massing({ building, interventions, tempC, tempRange, sun }: MassingProps) {
  const has = (id: string) => interventions.includes(id);
  const shading = has("external_shading");
  const boxes = useMemo(() => buildingToMeshSpec(building, { shading }), [building, shading]);
  const H = building.floors * building.floor_height_m;
  const size = Math.max(building.width_m, building.depth_m, H);
  const up = sun && sun.alt > 0;
  const rad = Math.PI / 180;
  const sunPos: [number, number, number] = up
    ? [Math.sin(sun.az * rad) * Math.cos(sun.alt * rad) * size * 3, Math.sin(sun.alt * rad) * size * 3, -Math.cos(sun.az * rad) * Math.cos(sun.alt * rad) * size * 3]
    : [0, size * 3, 0];
  const colors = {
    mass: tempC === null ? "#cfcac0" : tempColor(tempC, tempRange),
    slab: "#9c978d",
    roof: has("cool_roof") ? "#f4f1ea" : "#5e5a53",
    window: has("low_e_glazing") ? "#3e6e73" : "#2b3440",
    fin: "#d3cdc1",
  };

  return (
    <Canvas shadows dpr={[1, 1.75]} camera={{ position: [size * 1.7, size * 1.2, size * 2.1], fov: 35 }}>
      <color attach="background" args={["#f7f3eb"]} />
      <hemisphereLight args={["#ffffff", "#d8d2c4", 0.9]} />
      <directionalLight castShadow position={sunPos} intensity={up ? 2.2 : 0.25}
        shadow-mapSize={[1024, 1024]} shadow-camera-left={-size * 2} shadow-camera-right={size * 2}
        shadow-camera-top={size * 2} shadow-camera-bottom={-size * 2} />
      {boxes.map((b, i) => (
        <mesh key={i} position={b.position} castShadow receiveShadow>
          <boxGeometry args={b.size} />
          <meshStandardMaterial color={colors[b.kind]} roughness={b.kind === "window" ? 0.25 : 0.9}
            metalness={b.kind === "window" ? 0.3 : 0} />
        </mesh>
      ))}
      <mesh rotation-x={-Math.PI / 2} position-y={0.002} receiveShadow>
        <planeGeometry args={[size * 10, size * 10]} />
        <shadowMaterial opacity={0.2} />
      </mesh>
      <Grid infiniteGrid cellSize={1} sectionSize={5} cellColor="#d3cdc1" sectionColor="#a09a8f" fadeDistance={size * 7} />
      <Html position={[0, 0.05, -(building.depth_m / 2 + size * 0.5)]} center>
        <span className="pointer-events-none font-mono text-xs font-bold text-accent">N</span>
      </Html>
      <OrbitControls makeDefault enableDamping target={[0, H / 2, 0]} maxPolarAngle={Math.PI / 2.05} />
    </Canvas>
  );
}
