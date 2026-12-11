from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from .epw import EPWDataset, parse_epw_file


class WeatherCache:
    """Pure filesystem cache for EPW weather files and provenance sidecars."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _paths(self, key: str) -> tuple[Path, Path]:
        safe_key = "".join(c if c.isalnum() or c in "-_" else "_" for c in key)
        return self.cache_dir / f"{safe_key}.epw", self.cache_dir / f"{safe_key}.meta.json"

    def put_epw_file(
        self,
        key: str,
        source_path: Path,
        *,
        source: str,
        period: str | None = None,
        license: str | None = None,
    ) -> EPWDataset:
        epw_path, meta_path = self._paths(key)
        raw = source_path.read_text(encoding="utf-8")
        retrieved_at = datetime.now(timezone.utc).isoformat()
        dataset = parse_epw_file(
            source_path,
            source=source,
            period=period,
            retrieved_at=retrieved_at,
            license=license,
        )
        epw_path.write_text(raw, encoding="utf-8")
        meta = {
            **asdict(dataset.provenance),
            "cache_key": key,
            "missingness_frac": dataset.missingness_frac,
            "missing_counts": dataset.missing_counts,
        }
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return dataset

    def get(self, key: str) -> EPWDataset | None:
        epw_path, meta_path = self._paths(key)
        if not epw_path.exists() or not meta_path.exists():
            return None
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        dataset = parse_epw_file(
            epw_path,
            source=meta.get("source"),
            period=meta.get("period"),
            retrieved_at=meta.get("retrieved_at"),
            license=meta.get("license"),
        )
        expected_sha = meta.get("weather_sha256")
        if expected_sha and dataset.provenance.weather_sha256 != expected_sha:
            raise ValueError(f"Cache integrity mismatch for {key}")
        return dataset

    @staticmethod
    def sha256_file(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()
