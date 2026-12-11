from dataclasses import dataclass, field


@dataclass(frozen=True)
class Point2D:
    x_m: float
    y_m: float


@dataclass(frozen=True)
class Polygon2D:
    """Closed 2D polygon where first and last vertices must match."""

    vertices: tuple[Point2D, ...]


@dataclass(frozen=True)
class OpeningSpec:
    id: str
    wall_edge_index: int
    width_m: float
    height_m: float
    sill_height_m: float = 0.9
    overhang_depth_m: float = 0.0
    u_value_w_m2k: float = 5.6


@dataclass(frozen=True)
class ZoneGeometrySpec:
    zone_id: str
    name: str
    archetype: str
    footprint: Polygon2D
    floor_level: int
    ceiling_height_m: float
    openings: tuple[OpeningSpec, ...] = ()


@dataclass(frozen=True)
class GeometryProposal:
    """Unconfirmed/proposed geometry before human/pipeline confirmation gate."""

    proposal_id: str
    name: str
    archetype: str
    zones: tuple[ZoneGeometrySpec, ...]
    is_confirmed: bool = False
    confidence_score: float = 0.7
    assumptions: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConfirmedBuildingGeometry:
    """Confirmed building geometry cleared for simulation and optimization."""

    building_id: str
    name: str
    archetype: str
    zones: tuple[ZoneGeometrySpec, ...]
    confidence_score: float
    assumptions: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    is_confirmed: bool = field(default=True, init=False)
