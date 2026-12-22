// Extension point for future plan sources. Nothing is registered yet: today a plan enters only through
// assisted tracing over an uploaded image (or the sample). There is no automatic room detection.
//
// To add an importer (for example IFC, DXF, gbXML, or an image-to-plan model):
//   1. implement PlanImporter: accept the file and return a GeometryProposal in metres;
//   2. register it in IMPORTERS;
//   3. the /analyze flow will offer it on the upload step and continue at "Confirm geometry",
//      so the user still reviews and confirms the geometry before any run.
// Automatic detection must report its confidence and must never skip the confirm gate.
import type { Proposal } from "./geometry";

export interface PlanImporter {
  id: string;
  label: string;
  /** File extensions or MIME types this importer accepts. */
  accepts: string[];
  toProposal: (file: File) => Promise<{ proposal: Proposal; warnings: string[] }>;
}

export const IMPORTERS: PlanImporter[] = [];

export const PLANNED_IMPORTERS = ["IFC", "DXF", "gbXML", "automatic plan detection"];
