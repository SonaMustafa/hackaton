import json
from dataclasses import dataclass
from pathlib import Path


def classify_risk(hours: float | None, available: float) -> str:
    if available <= 0:
        return "CRITICAL"
    if hours is None:
        return "STABLE"
    if hours < 6:
        return "CRITICAL"
    if hours < 12:
        return "WARNING"
    if hours < 24:
        return "MONITOR"
    return "STABLE"


@dataclass
class Resource:
    name: str
    sector_id: str
    capacity: float
    available: float
    consumption: float
    unit: str = ""

    def percent(self) -> float:
        return (self.available / self.capacity * 100.0) if self.capacity else 0.0

    def hours_remaining(self) -> float | None:
        if self.available <= 0:
            return 0.0
        if self.consumption <= 0:
            return None
        return self.available / self.consumption

    def risk(self) -> str:
        return classify_risk(self.hours_remaining(), self.available)


@dataclass
class Strategy:
    code: str
    name: str
    energy_add_kwh: float
    saving_kwh_per_hour: float
    tradeoff: str
    sector_id: str


class MissionManager:
    def __init__(self, team: str, population: int, resources: list[Resource], catalog: dict[str, Strategy]):
        self.team = team
        self.population = population
        self.resources = resources
        self.catalog = catalog

    def apply_strategies(self, action_ids: list[str]) -> dict:
        if len(action_ids) > 4 or len(set(action_ids)) != len(action_ids):
            raise ValueError("Maksimum 4 fərqli tədbir seçilə bilər.")
        for code in action_ids:
            if code not in self.catalog:
                raise ValueError(f"Etibarsız tədbir kodu: {code}")

        energy_res = next(r for r in self.resources if r.name.lower() == "energy")
        before_hours = energy_res.hours_remaining()

        bonus = sum(self.catalog[c].energy_add_kwh for c in action_ids)
        saving = sum(self.catalog[c].saving_kwh_per_hour for c in action_ids)

        new_energy = energy_res.available + bonus
        new_consumption = max(0.0, energy_res.consumption - saving)
        new_energy_percent = (new_energy / energy_res.capacity * 100.0) if energy_res.capacity else 0.0
        new_energy_hours = (
            None if (new_consumption == 0 and new_energy > 0)
            else (0.0 if new_energy <= 0 else new_energy / new_consumption)
        )

        other_hours = [
            r.hours_remaining() for r in self.resources
            if r is not energy_res and r.hours_remaining() is not None
        ]
        candidates = [h for h in ([new_energy_hours] + other_hours) if h is not None]
        colony_hours = min(candidates) if candidates else None

        stabilized = colony_hours is not None and colony_hours >= 10.0
        return {
            "before_energy": energy_res.available,
            "before_consumption": energy_res.consumption,
            "before_energy_hours": before_hours,
            "new_energy": new_energy,
            "new_energy_percent": new_energy_percent,
            "new_consumption": new_consumption,
            "new_energy_hours": new_energy_hours,
            "colony_hours": colony_hours,
            "status": "STABILIZED" if stabilized else "INSUFFICIENT",
        }


if __name__ == "__main__":
    data = json.loads(Path("member1_handoff.json").read_text(encoding="utf-8"))
    sectors = data["sector_summary_exact"]

    resources = [
        Resource("oxygen", "OXY-02", 100.0, sectors["OXY-02"]["mean"], 2.5, "%"),
        Resource("energy", "PWR-03", 100.0, sectors["PWR-03"]["mean"], 4.0, "%"),
        Resource("water", "H2O-04", 100.0, sectors["H2O-04"]["mean"], 3.0, "%"),
        Resource("food", "AGR-05", 100.0, sectors["AGR-05"]["mean"], 2.0, "%"),
        Resource("temperature", "HAB-01", 60.0, sectors["HAB-01"]["mean"], 0.0, "C"),
    ]

    catalog = {
        "S1": Strategy("S1", "Panel artımı", 15.0, 0.5, "Qısa müddətli xərc", "PWR-03"),
        "S2": Strategy("S2", "Yük balansı", 5.0, 1.0, "Azaldılmış istehlak", "PWR-03"),
    }

    manager = MissionManager(team="Team1", population=100, resources=resources, catalog=catalog)
    result = manager.apply_strategies(["S1", "S2"])

    for r in resources:
        print(r.name, r.sector_id, round(r.percent(), 2), r.hours_remaining(), r.risk())
    print("Simulyasiya:", result)