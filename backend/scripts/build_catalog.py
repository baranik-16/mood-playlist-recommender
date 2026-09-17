from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

# Allow execution from repository root or backend directory.
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.services.catalog import catalog_service  # noqa: E402

DATA_DIR = BACKEND_DIR / "data"
SEED_PATH = DATA_DIR / "catalog_seed.csv"
OUTPUT_PATH = DATA_DIR / "catalog_full.csv"
NOTEBOOK_KAGGLE_HANDLE = "maharshipandya/-spotify-tracks-dataset"
MULTILINGUAL_KAGGLE_HANDLE = "gauthamvijayaraj/spotify-tracks-dataset-updated-every-week"
SUPPORTED_LANGUAGES = {"english", "tamil", "telugu", "hindi"}

RAW_REQUIRED = {
    "track_id",
    "track_name",
    "valence",
    "energy",
    "danceability",
    "tempo",
    "loudness",
    "acousticness",
    "liveness",
    "speechiness",
}

OUTPUT_FIELDS = [
    "track_id",
    "spotify_track_id",
    "track_name",
    "artists",
    "language",
    "genre",
    "valence",
    "energy",
    "danceability",
    "acousticness",
    "instrumentalness",
    "liveness",
    "speechiness",
    "tempo",
    "loudness",
    "popularity",
    "familiarity",
    "contexts",
    "feature_source",
    "source_name",
]


def normalize(value: str) -> str:
    value = value.lower().replace("&", " and ")
    value = re.sub(r"\([^)]*\)|\[[^]]*\]", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def primary_artist(value: str) -> str:
    return re.split(r"[;,/]", value or "")[0].strip()


def as_float(value: str | None, default: float = 0.0) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def derive_contexts(row: dict[str, str]) -> str:
    energy = clamp(as_float(row.get("energy"), 0.5))
    dance = clamp(as_float(row.get("danceability"), 0.5))
    acoustic = clamp(as_float(row.get("acousticness"), 0.0))
    instrumental = clamp(as_float(row.get("instrumentalness"), 0.0))
    speech = clamp(as_float(row.get("speechiness"), 0.0))
    valence = clamp(as_float(row.get("valence"), 0.5))

    contexts = {"general"}
    if energy >= 0.72:
        contexts.update({"gym", "driving"})
    if energy >= 0.68 and dance >= 0.62:
        contexts.add("party")
    if 0.35 <= energy <= 0.82:
        contexts.update({"walking", "commute"})
    if energy <= 0.50:
        contexts.add("relaxing")
    if energy <= 0.42 and (acoustic >= 0.35 or instrumental >= 0.12 or speech <= 0.07):
        contexts.update({"studying", "working"})
    if energy <= 0.30 and valence <= 0.70:
        contexts.add("sleeping")
    return "|".join(sorted(contexts))


def load_seed() -> list[dict[str, str]]:
    with SEED_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def download_dataset(source: str) -> tuple[Path, str]:
    try:
        import kagglehub
    except ImportError as exc:
        raise RuntimeError(
            "kagglehub is not installed. Run scripts/setup-catalog.ps1 first or pass --dataset PATH."
        ) from exc

    if source == "multilingual":
        handle = MULTILINGUAL_KAGGLE_HANDLE
        filename = "spotify_tracks.csv"
    else:
        handle = NOTEBOOK_KAGGLE_HANDLE
        filename = "dataset.csv"

    download_dir = DATA_DIR / f"raw_kaggle_{source}"
    download_dir.mkdir(parents=True, exist_ok=True)
    print(f"Downloading public Kaggle dataset {handle} …")
    try:
        result = Path(
            kagglehub.dataset_download(
                handle,
                path=filename,
                output_dir=str(download_dir),
            )
        )
    except Exception:
        result = Path(
            kagglehub.dataset_download(
                handle,
                output_dir=str(download_dir),
            )
        )

    if result.is_file() and result.name.lower().endswith(".csv"):
        return result, handle
    candidates = list(result.rglob(filename)) if result.exists() else []
    if not candidates:
        candidates = list(download_dir.rglob(filename))
    if not candidates:
        raise FileNotFoundError(f"Kaggle download completed but {filename} was not found")
    return candidates[0], handle


def load_raw(path: Path, source_name: str) -> tuple[list[dict[str, str]], dict[str, list[int]]]:
    print(f"Reading source dataset: {path}")
    rows: list[dict[str, str]] = []
    title_index: dict[str, list[int]] = defaultdict(list)
    seen_ids: set[str] = set()

    with path.open("r", encoding="utf-8-sig", newline="", errors="replace") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        missing = sorted(RAW_REQUIRED - columns)
        if missing:
            raise ValueError(f"Dataset is missing required columns: {missing}")
        artist_column = "artists" if "artists" in columns else "artist_name" if "artist_name" in columns else None
        if not artist_column:
            raise ValueError("Dataset must contain either 'artists' or 'artist_name'")

        for raw in reader:
            track_id = (raw.get("track_id") or "").strip()
            name = (raw.get("track_name") or "").strip()
            artists = (raw.get(artist_column) or "").strip()
            if not track_id or track_id in seen_ids or not name or not artists:
                continue
            if any(raw.get(key) in (None, "") for key in ("valence", "energy", "danceability")):
                continue
            core_values = [as_float(raw.get(key), -1.0) for key in ("valence", "energy", "danceability")]
            if any(value < 0.0 or value > 1.0 for value in core_values):
                continue
            seen_ids.add(track_id)
            raw_language = (raw.get("language") or "unknown").strip().lower()
            if raw_language != "unknown" and raw_language not in SUPPORTED_LANGUAGES:
                continue
            popularity = clamp(as_float(raw.get("popularity"), 50.0) / 100.0)
            row = {
                "track_id": track_id,
                "spotify_track_id": track_id,
                "track_name": name,
                "artists": artists,
                "language": raw_language,
                "genre": (raw.get("track_genre") or "general").strip().lower(),
                "valence": raw.get("valence") or "0.5",
                "energy": raw.get("energy") or "0.5",
                "danceability": raw.get("danceability") or "0.5",
                "acousticness": raw.get("acousticness") or "0",
                "instrumentalness": raw.get("instrumentalness") or "0",
                "liveness": raw.get("liveness") or "0",
                "speechiness": raw.get("speechiness") or "0",
                "tempo": raw.get("tempo") or "0",
                "loudness": raw.get("loudness") or "0",
                "popularity": str(as_float(raw.get("popularity"), 50.0)),
                "familiarity": f"{popularity:.4f}",
                "contexts": derive_contexts(raw),
                "feature_source": "kaggle_audio_features",
                "source_name": source_name,
            }
            idx = len(rows)
            rows.append(row)
            title_index[normalize(name)].append(idx)
    print(f"Loaded {len(rows):,} unique tracks with usable features.")
    return rows, title_index


def overlay_regional_metadata(
    rows: list[dict[str, str]],
    title_index: dict[str, list[int]],
    seed: list[dict[str, str]],
) -> tuple[int, int]:
    matched = 0
    added_proxy = 0
    existing_ids = {row["track_id"] for row in rows}

    for overlay in seed:
        title_key = normalize(overlay.get("track_name", ""))
        artist_key = normalize(primary_artist(overlay.get("artists", "")))
        best_idx = None
        best_score = 0.0
        for idx in title_index.get(title_key, []):
            candidate_artist = normalize(primary_artist(rows[idx].get("artists", "")))
            score = SequenceMatcher(None, artist_key, candidate_artist).ratio()
            if artist_key and candidate_artist and (
                artist_key in candidate_artist or candidate_artist in artist_key
            ):
                score = max(score, 0.94)
            if score > best_score:
                best_idx, best_score = idx, score

        if best_idx is not None and best_score >= 0.58:
            row = rows[best_idx]
            # Preserve the long-lived internal seed id so historical feedback
            # from v0.2/v0.3 keeps joining after a full-catalogue upgrade. The
            # canonical Spotify id is stored separately for exact resolution.
            row["track_id"] = overlay.get("track_id") or row["track_id"]
            row["language"] = overlay.get("language", "unknown").lower()
            row["genre"] = overlay.get("genre") or row["genre"]
            row["contexts"] = overlay.get("contexts") or row["contexts"]
            matched += 1
            continue

        # Keep unmatched curated entries so explicit Tamil/Telugu/Hindi/English
        # requests remain complete. Their feature_source remains transparent.
        if overlay.get("track_id") in existing_ids:
            continue
        proxy = {field: overlay.get(field, "") for field in OUTPUT_FIELDS}
        rows.append(proxy)
        existing_ids.add(proxy["track_id"])
        added_proxy += 1

    return matched, added_proxy


def write_output(rows: list[dict[str, str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows):,} tracks to {OUTPUT_PATH}")


def import_database() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        count = catalog_service.import_csv(db, OUTPUT_PATH, replace=True)
        status = catalog_service.status(db)
    print(f"Imported {count:,} catalogue rows into the configured database.")
    print(f"Languages: {status.languages}")
    print(f"Feature sources: {status.feature_sources}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build v0.4 multilingual track catalogue")
    parser.add_argument("--dataset", type=Path, help="Path to a compatible Spotify tracks CSV")
    parser.add_argument("--source", choices=["multilingual", "notebook"], default="multilingual", help="Kaggle source to download when --download is used")
    parser.add_argument("--download", action="store_true", help="Download public dataset with kagglehub")
    parser.add_argument("--import-db", action="store_true", help="Replace track_catalog in DATABASE_URL")
    args = parser.parse_args()

    dataset = args.dataset
    source_name = "local_csv"
    if dataset is None and args.download:
        dataset, source_name = download_dataset(args.source)

    seed = load_seed()
    if dataset is None:
        print("No external dataset supplied; building from bundled multilingual seed only.")
        rows = seed
        matched = 0
        proxies = len(seed)
    else:
        dataset = dataset.expanduser().resolve()
        if not dataset.exists():
            raise FileNotFoundError(dataset)
        rows, title_index = load_raw(dataset, source_name)
        matched, proxies = overlay_regional_metadata(rows, title_index, seed)

    write_output(rows)
    print(f"Regional/curated overlay matched to dataset features: {matched}")
    print(f"Curated proxy tracks retained because no dataset match was found: {proxies}")
    if args.import_db:
        import_database()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
