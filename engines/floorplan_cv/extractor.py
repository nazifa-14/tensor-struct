from dataclasses import dataclass


@dataclass(frozen=True)
class FloorplanScaleSpec:
    px_per_m: float | None
    scale_confidence: float
    source: str
    is_valid: bool


@dataclass(frozen=True)
class DetectedRoomBox:
    room_id: str
    label: str
    x_px: float
    y_px: float
    width_px: float
    height_px: float
    width_m: float | None
    height_m: float | None
    area_m2: float | None
    fill_ratio_frac: float
    confidence_score: float
    ambiguity_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class DetectedOpeningCandidate:
    opening_id: str
    room_id: str
    wall_edge_index: int
    width_px: float
    width_m: float | None
    height_m: float | None
    confidence_score: float
    ambiguity_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class FloorplanExtractionResult:
    extraction_id: str
    scale: FloorplanScaleSpec
    rooms: tuple[DetectedRoomBox, ...]
    openings: tuple[DetectedOpeningCandidate, ...]
    overall_confidence_score: float
    ambiguity_flags: tuple[str, ...]
    requires_human_review: bool
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def parse_occupancy_grid_geometry(
    grid: list[list[str]],
    *,
    extraction_id: str = "fp-1",
    px_per_m: float | None = None,
    cell_px: float = 20.0,
    scale_confidence: float = 0.85,
    scale_source: str = "manual_scale_bar",
    opening_hints: list[tuple[str, int, float]] | None = None,
) -> FloorplanExtractionResult:
    """Parse room bounding boxes and opening candidates from a 2D occupancy grid."""
    if not grid or not grid[0]:
        raise ValueError("Floor-plan grid must be non-empty")

    scale_valid = px_per_m is not None and px_per_m > 0.0
    global_flags: list[str] = []
    if not scale_valid:
        global_flags.append("MISSING_OR_INVALID_SCALE")
    if scale_confidence < 0.7:
        global_flags.append("LOW_SCALE_CONFIDENCE")

    # Collect cells per room token (ignore '.', ' ', '#')
    cells_by_token: dict[str, list[tuple[int, int]]] = {}
    n_rows = len(grid)
    for r_idx, row in enumerate(grid):
        for c_idx, raw_tok in enumerate(row):
            tok = raw_tok.strip()
            if not tok or tok in {".", "#"}:
                continue
            cells_by_token.setdefault(tok, []).append((r_idx, c_idx))

    if not cells_by_token:
        raise ValueError("No room regions detected in floor-plan grid")

    rooms: list[DetectedRoomBox] = []
    for tok in sorted(cells_by_token.keys()):
        coords = cells_by_token[tok]
        rows = [r for r, _ in coords]
        cols = [c for _, c in coords]
        min_r, max_r = min(rows), max(rows)
        min_c, max_c = min(cols), max(cols)

        w_cells = max_c - min_c + 1
        h_cells = max_r - min_r + 1
        bbox_cells = w_cells * h_cells
        fill_ratio = len(coords) / bbox_cells if bbox_cells > 0 else 0.0

        x_px = min_c * cell_px
        # Flip y so bottom row is y=0 in CAD coordinates
        y_px = (n_rows - 1 - max_r) * cell_px
        w_px = w_cells * cell_px
        h_px = h_cells * cell_px

        flags: list[str] = []
        conf = 0.90
        if fill_ratio < 0.95:
            flags.append("NON_RECTANGULAR_ROOM_APPROXIMATION")
            conf *= fill_ratio

        w_m = (w_px / px_per_m) if scale_valid and px_per_m else None
        h_m = (h_px / px_per_m) if scale_valid and px_per_m else None
        area_m2 = (w_m * h_m) if (w_m is not None and h_m is not None) else None

        if area_m2 is None:
            flags.append("UNSCALED_DIMENSIONS")
            conf = min(conf, 0.45)
        elif area_m2 < 4.0:
            flags.append("LOW_CONFIDENCE_TINY_ROOM")
            conf = min(conf, 0.60)

        rooms.append(
            DetectedRoomBox(
                room_id=tok,
                label=f"Room_{tok}",
                x_px=x_px,
                y_px=y_px,
                width_px=w_px,
                height_px=h_px,
                width_m=w_m,
                height_m=h_m,
                area_m2=area_m2,
                fill_ratio_frac=fill_ratio,
                confidence_score=max(0.0, min(1.0, conf)),
                ambiguity_flags=tuple(flags),
            )
        )
        global_flags.extend(flags)

    openings: list[DetectedOpeningCandidate] = []
    for idx, (room_id, edge_idx, width_px) in enumerate(opening_hints or []):
        op_flags: list[str] = []
        op_conf = 0.80
        w_m = (width_px / px_per_m) if scale_valid and px_per_m else None
        h_m = 1.2 if scale_valid else None
        if w_m is None:
            op_flags.append("UNSCALED_OPENING")
            op_conf = 0.40
        else:
            op_flags.append("DEFAULT_OPENING_HEIGHT_ASSUMED")
        openings.append(
            DetectedOpeningCandidate(
                opening_id=f"op-{idx + 1}",
                room_id=room_id,
                wall_edge_index=edge_idx,
                width_px=width_px,
                width_m=w_m,
                height_m=h_m,
                confidence_score=op_conf,
                ambiguity_flags=tuple(op_flags),
            )
        )
        global_flags.extend(op_flags)

    dedup_flags = tuple(dict.fromkeys(global_flags))
    overall_conf = min([r.confidence_score for r in rooms] + [scale_confidence])
    return FloorplanExtractionResult(
        extraction_id=extraction_id,
        scale=FloorplanScaleSpec(
            px_per_m=px_per_m,
            scale_confidence=scale_confidence,
            source=scale_source,
            is_valid=scale_valid,
        ),
        rooms=tuple(rooms),
        openings=tuple(openings),
        overall_confidence_score=overall_conf,
        ambiguity_flags=dedup_flags,
        requires_human_review=True,
        assumptions=(
            "Occupancy-grid geometry parser only (no raster image-to-grid CV model)",
            "Axis-aligned bounding-box room approximation from occupancy grid",
            "Human confirmation gate required before promoting to ConfirmedBuildingGeometry",
        ),
        limitations=(
            "Curved or diagonal walls approximated by bounding boxes",
            "Opening heights require human verification",
        ),
    )


extract_floorplan_from_grid = parse_occupancy_grid_geometry


@dataclass(frozen=True)
class FloorplanEvalResult:
    n_ground_truth_rooms: int
    n_matched_rooms: int
    room_recall_frac: float
    area_mae_m2: float | None
    mean_rel_error_pct: float | None


def evaluate_floorplan_against_ground_truth(
    extraction: FloorplanExtractionResult,
    ground_truth_areas_m2: dict[str, float],
) -> FloorplanEvalResult:
    """Evaluate extracted room areas against held-out ground-truth plan areas."""
    if not ground_truth_areas_m2:
        raise ValueError("ground_truth_areas_m2 must not be empty")
    by_id = {r.room_id: r for r in extraction.rooms}
    abs_errs: list[float] = []
    rel_errs: list[float] = []
    matched = 0
    for rid, gt_area in ground_truth_areas_m2.items():
        if rid in by_id:
            matched += 1
            pred = by_id[rid].area_m2
            if pred is not None and gt_area > 0.0:
                abs_errs.append(abs(pred - gt_area))
                rel_errs.append(abs(pred - gt_area) / gt_area * 100.0)
    return FloorplanEvalResult(
        n_ground_truth_rooms=len(ground_truth_areas_m2),
        n_matched_rooms=matched,
        room_recall_frac=matched / len(ground_truth_areas_m2),
        area_mae_m2=(sum(abs_errs) / len(abs_errs)) if abs_errs else None,
        mean_rel_error_pct=(sum(rel_errs) / len(rel_errs)) if rel_errs else None,
    )
