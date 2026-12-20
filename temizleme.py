import csv
import json
import math
from datetime import datetime
from pathlib import Path

SECTOR_SPECS = {
    "OXY-02": ("oxygen", "%", 0.0, 100.0),
    "PWR-03": ("energy", "%", 0.0, 100.0),
    "H2O-04": ("water", "%", 0.0, 100.0),
    "AGR-05": ("food", "%", 0.0, 100.0),
    "HAB-01": ("temperature", "C", -50.0, 60.0),
}
DATE_FORMATS = ("%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M", "%d/%m/%Y %H:%M")


def parse_timestamp(raw: str) -> datetime | None:
    val = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(val, fmt)
        except ValueError:
            continue
    return None


def parse_value(raw: str) -> float | None:
    val = raw.strip()
    if val.endswith("%"):
        val = val[:-1].strip()
    val = val.replace(",", ".")
    if not val:
        return None
    try:
        num = float(val)
    except ValueError:
        return None
    return num if math.isfinite(num) else None


def clean_sensors(src_path: Path, dst_path: Path) -> tuple[list[dict], int, dict[str, int]]:
    src_path = Path(src_path)
    dst_path = Path(dst_path)

    with src_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))

    if not rows:
        return [], 0, {"empty_file": 1}

    data_rows = rows[1:]
    seen: set[tuple[str, ...]] = set()
    valid: list[dict] = []
    reasons = {
        "empty_or_col_mismatch": 0,
        "duplicate": 0,
        "missing_id": 0,
        "bad_timestamp": 0,
        "bad_value": 0,
        "unknown_sector": 0,
        "metric_unit_mismatch": 0,
        "out_of_range": 0,
    }

    for row in data_rows:
        if not row or all(c.strip() == "" for c in row) or len(row) != 7:
            reasons["empty_or_col_mismatch"] += 1
            continue

        key = tuple(c.strip() for c in row)
        if key in seen:
            reasons["duplicate"] += 1
            continue
        seen.add(key)

        rec_id, ts_raw, sensor_id, sector_raw, metric_raw, val_raw, unit_raw = [
            c.strip() for c in row
        ]
        sector = sector_raw.upper()
        metric = metric_raw.lower()
        unit = unit_raw.strip()

        if not rec_id:
            reasons["missing_id"] += 1
            continue

        ts = parse_timestamp(ts_raw)
        if ts is None:
            reasons["bad_timestamp"] += 1
            continue

        val = parse_value(val_raw)
        if val is None:
            reasons["bad_value"] += 1
            continue

        if sector not in SECTOR_SPECS:
            reasons["unknown_sector"] += 1
            continue

        exp_metric, exp_unit, lo, hi = SECTOR_SPECS[sector]
        if metric != exp_metric or unit != exp_unit:
            reasons["metric_unit_mismatch"] += 1
            continue

        if not (lo <= val <= hi):
            reasons["out_of_range"] += 1
            continue

        valid.append(
            {
                "record_id": rec_id,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M"),
                "sensor_id": sensor_id,
                "sector_id": sector,
                "metric": metric,
                "value": val,
                "unit": unit,
            }
        )

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with dst_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "record_id",
                "timestamp",
                "sensor_id",
                "sector_id",
                "metric",
                "value",
                "unit",
            ],
        )
        writer.writeheader()
        writer.writerows(valid)

    removed = sum(reasons.values())
    return valid, removed, reasons


def summarize_by_sector(valid_rows: list[dict]) -> dict:
    grouped = {code: [] for code in SECTOR_SPECS}
    for item in valid_rows:
        grouped[item["sector_id"]].append(item["value"])

    summary = {}
    for code, vals in grouped.items():
        if not vals:
            summary[code] = "məlumat yoxdur"
        else:
            summary[code] = {
                "count": len(vals),
                "min": min(vals),
                "max": max(vals),
                "mean": sum(vals) / len(vals),
            }
    return summary


if __name__ == "__main__":
    src_path = Path("sensors_dirty.csv")
    dst_path = Path("output_sensors_clean.csv")

    valid_rows, removed, reasons = clean_sensors(src_path, dst_path)
    summary = summarize_by_sector(valid_rows)

    display_summary = {}
    for sector, stats in summary.items():
        if isinstance(stats, dict):
            display_summary[sector] = {
                "count": stats["count"],
                "min": stats["min"],
                "max": stats["max"],
                "mean": round(stats["mean"], 2),
            }
        else:
            display_summary[sector] = stats

    payload = {
        "valid": len(valid_rows),
        "removed": removed,
        "reasons": reasons,
        "sector_summary_exact": summary,
        "sector_summary_display": display_summary,
    }

    Path("member1_handoff.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"valid: {len(valid_rows)} | removed: {removed}")
    print("reasons:", reasons)
    for sector, stats in display_summary.items():
        print(sector, "->", stats)