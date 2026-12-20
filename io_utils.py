from __future__ import annotations

import csv
import json
from pathlib import Path

from models import Resource, Strategy


def _oxu_float(deyer: str | None, default: float = 0.0) -> float:
    if deyer is None:
        return default
    metn = deyer.strip().replace(",", ".")
    if not metn:
        return default
    return float(metn)


def load_population(sectors_path: Path) -> int:
    """sectors.csv faylından ümumi əhalini hesablayır."""
    umumi_ehali = 0
    try:
        with sectors_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ehali_metni = (
                    row.get("population")
                    or row.get("ehali")
                    or row.get("pop")
                    or ""
                ).strip()
                if ehali_metni:
                    umumi_ehali += int(float(ehali_metni.replace(",", ".")))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Sektor faylı tapılmadı: {sectors_path}") from exc
    return umumi_ehali


def load_resources(resources_path: Path) -> list[Resource]:
    """resources.csv faylından Resource obyektləri yaradır."""
    resurslar: list[Resource] = []
    try:
        with resources_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ad = (row.get("resource") or row.get("name") or "").strip()
                sektor_id = (row.get("sector_id") or row.get("sector") or "").strip()
                tutum = _oxu_float(row.get("capacity"), 0.0)
                movcud = _oxu_float(row.get("available"), 0.0)
                istehlak = _oxu_float(
                    row.get("consumption") or row.get("net_consumption"), 0.0
                )
                vahid = (row.get("unit") or "").strip()
                if not ad and not sektor_id:
                    continue
                resurslar.append(
                    Resource(
                        name=ad or sektor_id,
                        sector_id=sektor_id,
                        capacity=tutum,
                        available=movcud,
                        consumption=istehlak,
                        unit=vahid,
                    )
                )
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Resurs faylı tapılmadı: {resources_path}") from exc
    return resurslar


def load_strategies(strategies_path: Path) -> dict[str, Strategy]:
    """strategies.csv faylından A1-A6 kataloqunu qurur."""
    kataloq: dict[str, Strategy] = {}
    try:
        with strategies_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                kod = (
                    row.get("action_id")
                    or row.get("code")
                    or row.get("id")
                    or ""
                ).strip().upper()
                if not kod:
                    continue
                ad = (row.get("name") or row.get("action") or kod).strip()
                elave_enerji = _oxu_float(
                    row.get("energy_add_kwh") or row.get("bonus_kwh"), 0.0
                )
                qenaet = _oxu_float(
                    row.get("saving_kwh_per_hour") or row.get("saving"), 0.0
                )
                menfi_teref = (row.get("tradeoff") or row.get("drawback") or "").strip()
                sektor_id = (row.get("sector_id") or row.get("sector") or "PWR-03").strip()
                kataloq[kod] = Strategy(
                    code=kod,
                    name=ad,
                    energy_add_kwh=elave_enerji,
                    saving_kwh_per_hour=qenaet,
                    tradeoff=menfi_teref,
                    sector_id=sektor_id,
                )
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Strategiya faylı tapılmadı: {strategies_path}") from exc
    return kataloq


def load_handoff(handoff_path: Path) -> dict:
    """member1_handoff.json statistikasını oxuyur."""
    try:
        return json.loads(handoff_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Handoff faylı tapılmadı: {handoff_path}") from exc