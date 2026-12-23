"""Repeatable, idempotent dataset ingestion and validation script for Twiggy.

Reads restaurants.json and dishes.json from dataset/raw/, validates counts,
detects duplicates/orphans/invalid values, normalizes dietary labels, allergens,
operating hours, and prompt-injection warnings, and writes a processed audit
report to dataset/processed/ingestion_report.json.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import selectinload

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.guardrails.allergens import normalize_allergens  # noqa: E402
from app.guardrails.prompt_injection import detect_and_sanitize_text  # noqa: E402
from app.models.dish import Dish, DishAllergen  # noqa: E402
from app.models.restaurant import Restaurant, RestaurantOperatingHours  # noqa: E402

RAW_DIR = ROOT_DIR / "dataset" / "raw"
PROCESSED_DIR = ROOT_DIR / "dataset" / "processed"
VALID_VEG_TYPES = {"veg", "egg", "nonveg"}


def _parse_open_hours(raw: str | None) -> tuple[str, str]:
    if not raw or "-" not in raw:
        return ("10:00", "23:00")
    start, end = raw.split("-", 1)
    return (start.strip(), end.strip())


def _load_records(dataset_dir: Path, source: str = "json") -> tuple[list[dict], list[dict]]:
    if source == "csv":
        rests: list[dict] = []
        with open(dataset_dir / "restaurants.csv", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                rests.append(
                    {
                        "id": row["id"],
                        "name": row["name"],
                        "city": row["city"],
                        "cuisine": row["cuisine"],
                        "description": row["description"],
                        "lat": float(row["lat"]) if row.get("lat") else None,
                        "lng": float(row["lng"]) if row.get("lng") else None,
                        "rating": float(row["rating"]) if row.get("rating") else 4.0,
                        "open_hours": row.get("open_hours", "10:00-23:00"),
                        "is_open": str(row.get("is_open", "true")).lower() in {"true", "1", "yes"},
                        "price_band": int(row["price_band"]) if row.get("price_band") else 2,
                    }
                )
        dishes: list[dict] = []
        with open(dataset_dir / "dishes.csv", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                raw_allergens = row.get("allergens")
                allergens = (
                    [a.strip() for a in raw_allergens.split(";") if a.strip()]
                    if raw_allergens is not None
                    else None
                )
                dishes.append(
                    {
                        "id": row["id"],
                        "restaurant_id": row["restaurant_id"],
                        "name": row["name"],
                        "veg_type": row.get("veg_type") or None,
                        "jain_friendly": (
                            str(row["jain_friendly"]).lower() in {"true", "1", "yes"}
                            if row.get("jain_friendly") not in (None, "")
                            else None
                        ),
                        "spice_level": int(row["spice_level"]) if row.get("spice_level") not in (None, "") else 2,
                        "allergens": allergens,
                        "price": float(row["price"]),
                        "prep_minutes": int(row["prep_minutes"]),
                        "rating": float(row["rating"]),
                    }
                )
        return rests, dishes

    with open(dataset_dir / "restaurants.json", encoding="utf-8") as f:
        rests = json.load(f)
    with open(dataset_dir / "dishes.json", encoding="utf-8") as f:
        dishes = json.load(f)
    return rests, dishes


def seed_database(dataset_dir: Path = RAW_DIR, source: str = "json", config_name: str | None = None) -> dict:
    if not (dataset_dir / f"restaurants.{source}").exists() or not (dataset_dir / f"dishes.{source}").exists():
        raise FileNotFoundError(
            f"Dataset files missing in {dataset_dir}. Run scripts/download_dataset.py first."
        )

    rests, dishes = _load_records(dataset_dir, source=source)

    app = create_app(config_name=config_name, config_overrides={"SIMULATOR_ENABLED": False})
    report: dict = {
        "source": source,
        "dataset_dir": str(dataset_dir),
        "restaurants_in_file": len(rests),
        "dishes_in_file": len(dishes),
        "duplicate_restaurant_ids": [],
        "duplicate_dish_ids": [],
        "orphan_dish_ids": [],
        "skipped_invalid_dishes": [],
        "prompt_injection_restaurants": [],
        "closed_restaurants": [],
        "normalized_veg_types": {},
        "normalized_allergens": {},
    }

    with app.app_context():
        db.create_all()

        existing_restaurants = {
            r.id: r
            for r in Restaurant.query.options(selectinload(Restaurant.operating_hours)).all()
        }
        seen_rids: set[str] = set()
        for r in rests:
            rid = str(r.get("id", "")).strip()
            if not rid or not r.get("name"):
                continue
            if rid in seen_rids:
                report["duplicate_restaurant_ids"].append(rid)
                continue
            seen_rids.add(rid)

            raw_desc = str(r.get("description") or "")
            scan = detect_and_sanitize_text(raw_desc)
            if scan.is_flagged:
                report["prompt_injection_restaurants"].append(
                    {"id": rid, "name": r["name"], "flags": scan.flags}
                )
            is_open = bool(r.get("is_open", True))
            if not is_open:
                report["closed_restaurants"].append(rid)

            open_hours_raw = str(r.get("open_hours") or "10:00-23:00").strip()
            open_time, close_time = _parse_open_hours(open_hours_raw)

            existing = existing_restaurants.get(rid)
            is_new_rest = existing is None
            if is_new_rest:
                existing = Restaurant(id=rid)
                db.session.add(existing)
                existing_restaurants[rid] = existing

            existing.name = str(r["name"]).strip()
            existing.city = str(r.get("city") or "Bengaluru").strip()
            existing.cuisine = str(r.get("cuisine") or "Indian").strip()
            # Preserve exact raw description in DB so prompt-injection guardrails are auditable & testable
            existing.description = raw_desc
            existing.has_injection_warning = scan.is_flagged
            existing.injection_flags = scan.flags
            existing.lat = float(r["lat"]) if r.get("lat") is not None else None
            existing.lng = float(r["lng"]) if r.get("lng") is not None else None
            existing.rating = float(r.get("rating", 4.0))
            existing.open_hours_raw = open_hours_raw
            existing.is_open = is_open
            existing.timezone = "Asia/Kolkata"
            existing.price_band = int(r.get("price_band", 2))

            # Idempotently upsert 7-day operating hours (skip lazy load for brand-new rows)
            existing_hours = {} if is_new_rest else {h.day_of_week: h for h in existing.operating_hours}
            for day in range(7):
                h = existing_hours.get(day)
                if h is None:
                    h = RestaurantOperatingHours(
                        restaurant_id=rid,
                        day_of_week=day,
                        open_time=open_time,
                        close_time=close_time,
                        is_closed=False,
                        timezone="Asia/Kolkata",
                    )
                    db.session.add(h)
                else:
                    h.open_time = open_time
                    h.close_time = close_time
                    h.is_closed = False

        db.session.flush()

        existing_dishes = {
            d.id: d
            for d in Dish.query.options(selectinload(Dish.allergen_entries)).all()
        }
        seen_dids: set[str] = set()
        for d in dishes:
            did = str(d.get("id", "")).strip()
            rid = str(d.get("restaurant_id", "")).strip()
            if not did or not d.get("name"):
                report["skipped_invalid_dishes"].append({"id": did, "reason": "missing_id_or_name"})
                continue
            if did in seen_dids:
                report["duplicate_dish_ids"].append(did)
                continue
            seen_dids.add(did)
            if rid not in seen_rids:
                report["orphan_dish_ids"].append(did)
                continue

            raw_price = d.get("price")
            try:
                price = float(raw_price)
                if price < 0:
                    raise ValueError("negative price")
            except (TypeError, ValueError):
                report["skipped_invalid_dishes"].append({"id": did, "reason": "invalid_price"})
                continue

            raw_vt = d.get("veg_type")
            veg_type = str(raw_vt).strip().lower() if raw_vt is not None and str(raw_vt).strip() != "" else None
            if veg_type not in VALID_VEG_TYPES:
                veg_type = None  # conservative unknown handling
            report["normalized_veg_types"][str(veg_type)] = (
                report["normalized_veg_types"].get(str(veg_type), 0) + 1
            )

            raw_jain = d.get("jain_friendly")
            jain_friendly = bool(raw_jain) if raw_jain is not None else None
            if veg_type != "veg" and jain_friendly is True:
                jain_friendly = False  # safety invariant

            raw_allergens = d.get("allergens")
            if raw_allergens is None:
                allergens_verified = False
                norm_allergens: list[str] = []
            else:
                allergens_verified = True
                norm_allergens = normalize_allergens(raw_allergens)
            for a in norm_allergens:
                report["normalized_allergens"][a] = report["normalized_allergens"].get(a, 0) + 1

            spice_raw = d.get("spice_level")
            spice_level = max(0, min(5, int(spice_raw))) if spice_raw is not None else 2
            prep_minutes = max(1, int(d.get("prep_minutes", 15)))
            rating = max(0.0, min(5.0, float(d.get("rating", 4.0))))

            dish = existing_dishes.get(did)
            is_new_dish = dish is None
            if is_new_dish:
                dish = Dish(id=did)
                db.session.add(dish)
                existing_dishes[did] = dish

            dish.restaurant_id = rid
            dish.name = str(d["name"]).strip()
            dish.description = d.get("description")
            dish.ingredients = list(d.get("ingredients") or [])
            dish.veg_type = veg_type
            dish.jain_friendly = jain_friendly
            dish.spice_level = spice_level
            dish.allergens_verified = allergens_verified
            dish.cross_contamination_risks = normalize_allergens(d.get("cross_contamination_risks"))
            dish.price = price
            dish.prep_minutes = prep_minutes
            dish.rating = rating
            dish.is_available = bool(d.get("is_available", True))

            # Sync normalized DishAllergen rows idempotently (skip lazy load for brand-new rows)
            existing_entries = {} if is_new_dish else {e.allergen: e for e in dish.allergen_entries}
            target_set = set(norm_allergens)
            for old_a, entry in list(existing_entries.items()):
                if old_a not in target_set:
                    db.session.delete(entry)
            for a in norm_allergens:
                if a not in existing_entries:
                    db.session.add(DishAllergen(dish_id=did, allergen=a, source="declared"))

        db.session.commit()

        report["restaurants_in_db"] = Restaurant.query.count()
        report["dishes_in_db"] = Dish.query.count()
        report["dish_allergen_rows_in_db"] = DishAllergen.query.count()
        report["operating_hour_rows_in_db"] = RestaurantOperatingHours.query.count()

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with open(PROCESSED_DIR / "ingestion_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Twiggy database from dataset/raw.")
    parser.add_argument("--dataset-dir", default=str(RAW_DIR))
    parser.add_argument("--source", choices=["json", "csv"], default="json")
    parser.add_argument("--env", default=None, help="Flask config name (development/testing/production).")
    args = parser.parse_args()

    report = seed_database(Path(args.dataset_dir), source=args.source, config_name=args.env)
    print(json.dumps(report, indent=2))
    if report["restaurants_in_db"] != 120 or report["dishes_in_db"] != 3000:
        print(
            f"WARNING: Expected 120 restaurants & 3000 dishes, got "
            f"{report['restaurants_in_db']} & {report['dishes_in_db']}.",
            file=sys.stderr,
        )
        return 1
    print("SUCCESS: Seeded 120 restaurants and 3,000 dishes idempotently.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
