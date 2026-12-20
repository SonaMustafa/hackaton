from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from io_utils import (
    load_handoff,
    load_population,
    load_resources,
    load_strategies,
)
from models import MissionManager, Resource, Strategy, classify_risk


def yuvarlaq_veya_null(deyer: float | None, onluq: int = 2) -> float | None:
    if deyer is None:
        return None
    return round(deyer, onluq)


def standart_tedbirleri_sec(
    kataloq: dict[str, Strategy], resurslar: list[Resource]
) -> list[str]:
    """Ən çox 4 fərqli tədbir seçir; əvvəlcə A5 və A6, sonra ən yüksək qənaət verənlər."""
    if not kataloq:
        return []

    ustunluk_sirasi = ["A5", "A6", "A1", "A2", "A3", "A4"]
    secilen: list[str] = []

    for kod in ustunluk_sirasi:
        if kod in kataloq and len(secilen) < 4:
            secilen.append(kod)

    if len(secilen) < 4:
        for kod in sorted(kataloq.keys()):
            if kod not in secilen:
                secilen.append(kod)
                if len(secilen) == 4:
                    break

    return secilen


def missiya_neticesini_qur(
    komanda: str,
    handoff: dict[str, Any],
    sim: dict[str, Any],
    tedbir_kodlari: list[str],
) -> dict[str, Any]:
    return {
        "team": komanda,
        "valid": handoff.get("valid"),
        "removed": handoff.get("removed"),
        "action_ids": tedbir_kodlari,
        "energy_remaining": yuvarlaq_veya_null(sim.get("new_energy")),
        "energy_percent": yuvarlaq_veya_null(sim.get("new_energy_percent")),
        "consumption": yuvarlaq_veya_null(sim.get("new_consumption")),
        "hours_remaining": yuvarlaq_veya_null(sim.get("new_energy_hours")),
        "colony_hours": yuvarlaq_veya_null(sim.get("colony_hours")),
        "mission_status": sim.get("status", "INSUFFICIENT"),
    }


def html_hesabat_yarat(
    cixis_yolu: Path,
    komanda: str,
    ehali: int,
    handoff: dict[str, Any],
    resurslar: list[Resource],
    kataloq: dict[str, Strategy],
    tedbir_kodlari: list[str],
    sim: dict[str, Any],
    test_neticeleri: list[tuple[str, bool, str]],
) -> None:
    sebebler = handoff.get("reasons", {})
    sektor_statistikasi = handoff.get("sector_summary_exact", {})

    sebeb_setirleri = (
        "\n".join(
            f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
            for k, v in sebebler.items()
        )
        or "<tr><td colspan='2'>Məlumat yoxdur</td></tr>"
    )

    sektor_setirleri_list = []
    for sektor, stat in sektor_statistikasi.items():
        if not stat or stat.get("count", 0) == 0:
            sektor_setirleri_list.append(
                f"<tr><td>{html.escape(sektor)}</td><td colspan='4'>məlumat yoxdur</td></tr>"
            )
        else:
            sektor_setirleri_list.append(
                "<tr>"
                f"<td>{html.escape(sektor)}</td>"
                f"<td>{stat.get('count')}</td>"
                f"<td>{round(float(stat.get('min', 0)), 2)}</td>"
                f"<td>{round(float(stat.get('max', 0)), 2)}</td>"
                f"<td>{round(float(stat.get('mean', 0)), 2)}</td>"
                "</tr>"
            )
    sektor_setirleri = (
        "\n".join(sektor_setirleri_list)
        or "<tr><td colspan='5'>Məlumat yoxdur</td></tr>"
    )

    resurs_setirleri_list = []
    for r in resurslar:
        saat = r.hours_remaining()
        saat_metni = "null (tükənmə yoxdur)" if saat is None else f"{saat:.2f}"
        resurs_setirleri_list.append(
            "<tr>"
            f"<td>{html.escape(r.name)}</td>"
            f"<td>{html.escape(r.sector_id)}</td>"
            f"<td>{r.available:.2f} / {r.capacity:.2f} {html.escape(r.unit)}</td>"
            f"<td>{r.percent():.2f}%</td>"
            f"<td>{r.consumption:.2f}</td>"
            f"<td>{saat_metni}</td>"
            f"<td><strong>{html.escape(r.risk())}</strong></td>"
            "</tr>"
        )
    resurs_setirleri = (
        "\n".join(resurs_setirleri_list)
        or "<tr><td colspan='7'>Məlumat yoxdur</td></tr>"
    )

    tedbir_setirleri_list = []
    for kod in tedbir_kodlari:
        st = kataloq.get(kod)
        if st:
            tedbir_setirleri_list.append(
                "<tr>"
                f"<td>{html.escape(st.code)}</td>"
                f"<td>{html.escape(st.name)}</td>"
                f"<td>+{st.energy_add_kwh:.2f} kWh / -{st.saving_kwh_per_hour:.2f} kWh/saat</td>"
                f"<td>{html.escape(st.tradeoff)}</td>"
                "</tr>"
            )
    tedbir_setirleri = (
        "\n".join(tedbir_setirleri_list)
        or "<tr><td colspan='4'>Tədbir seçilməyib</td></tr>"
    )

    test_setirleri = "\n".join(
        f"<tr><td>{html.escape(ad)}</td><td>{'KEÇDİ' if ugur else 'UĞURSUZ'}</td><td>{html.escape(detal)}</td></tr>"
        for ad, ugur, detal in test_neticeleri
    )

    evvel_saat = sim.get("before_energy_hours")
    sonra_saat = sim.get("new_energy_hours")
    koloni_saat = sim.get("colony_hours")

    html_mezmun = f"""<!DOCTYPE html>
<html lang="az">
<head>
  <meta charset="utf-8" />
  <title>ARES-01 Missiya Hesabatı</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; color: #1f2937; background: #f9fafb; }}
    h1, h2 {{ color: #111827; }}
    .cards {{ display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 20px; }}
    .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 8px; padding: 14px 18px; min-width: 170px; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; margin-bottom: 22px; }}
    th, td {{ border: 1px solid #e5e7eb; padding: 8px 10px; text-align: left; font-size: 14px; }}
    th {{ background: #f3f4f6; }}
  </style>
</head>
<body>
  <h1>ARES-01 Koloniya Bərpa Hesabatı</h1>
  <div class="cards">
    <div class="card"><div>Komanda</div><strong>{html.escape(komanda)}</strong></div>
    <div class="card"><div>Əhali</div><strong>{ehali}</strong></div>
    <div class="card"><div>Etibarlı qeyd</div><strong>{handoff.get("valid", 0)}</strong></div>
    <div class="card"><div>Atılan qeyd</div><strong>{handoff.get("removed", 0)}</strong></div>
    <div class="card"><div>Koloniya müddəti</div><strong>{"null" if koloni_saat is None else f"{koloni_saat:.2f} saat"}</strong></div>
    <div class="card"><div>Status</div><strong>{html.escape(str(sim.get("status", "")))}</strong></div>
  </div>

  <h2>1. Verilənlərin keyfiyyəti və sektor statistikası</h2>
  <table>
    <thead><tr><th>Atılma səbəbi</th><th>Say</th></tr></thead>
    <tbody>{sebeb_setirleri}</tbody>
  </table>
  <table>
    <thead><tr><th>Sektor</th><th>Say</th><th>Min</th><th>Maks</th><th>Orta</th></tr></thead>
    <tbody>{sektor_setirleri}</tbody>
  </table>

  <h2>2. Resurs analizi</h2>
  <table>
    <thead><tr><th>Resurs</th><th>Sektor</th><th>Cari / Tutum</th><th>%</th><th>İstehlak</th><th>Qalan saat</th><th>Risk</th></tr></thead>
    <tbody>{resurs_setirleri}</tbody>
  </table>

  <h2>3. Strategiya və əvvəl / sonra müqayisəsi</h2>
  <p>
    Enerji (Əvvəl → Sonra): <strong>{sim.get("before_energy", 0):.2f} → {sim.get("new_energy", 0):.2f} kWh</strong> |
    İstehlak: <strong>{sim.get("before_consumption", 0):.2f} → {sim.get("new_consumption", 0):.2f} kWh/saat</strong> |
    Enerji saatı: <strong>{"null" if evvel_saat is None else f"{evvel_saat:.2f}"} → {"null" if sonra_saat is None else f"{sonra_saat:.2f}"}</strong>
  </p>
  <table>
    <thead><tr><th>Kod</th><th>Tədbir</th><th>Təsir</th><th>Mənfi tərəf</th></tr></thead>
    <tbody>{tedbir_setirleri}</tbody>
  </table>

  <h2>4. Test nəticələri</h2>
  <table>
    <thead><tr><th>Ssenari</th><th>Status</th><th>Detal</th></tr></thead>
    <tbody>{test_setirleri}</tbody>
  </table>
</body>
</html>
"""
    cixis_yolu.write_text(html_mezmun, encoding="utf-8")


def testleri_islet(kataloq: dict[str, Strategy]) -> list[tuple[str, bool, str]]:
    neticeler: list[tuple[str, bool, str]] = []

    r_sifir = Resource("energy", "PWR-03", 100.0, 50.0, 0.0, "kWh")
    ugur1 = r_sifir.hours_remaining() is None and r_sifir.risk() == "STABLE"
    neticeler.append(
        ("Sıfır istehlak", ugur1, f"saat={r_sifir.hours_remaining()}, risk={r_sifir.risk()}")
    )

    ugur2 = (
        classify_risk(0.0, 0.0) == "CRITICAL"
        and classify_risk(6.0, 10.0) == "WARNING"
    )
    neticeler.append(("Sərhəd dəyərləri", ugur2, "0 -> CRITICAL, 6 -> WARNING"))

    menecer = MissionManager(
        "Test", 240, [Resource("energy", "PWR-03", 500.0, 100.0, 20.0, "kWh")], kataloq
    )
    try:
        menecer.apply_strategies(["A1", "A1"])
        neticeler.append(("Təkrar kod yoxlaması", False, "Xəta verilmədi"))
    except ValueError as exc:
        neticeler.append(("Təkrar kod yoxlaması", True, str(exc)))

    try:
        menecer.apply_strategies(["A99"])
        neticeler.append(("Etibarsız kod yoxlaması", False, "Xəta verilmədi"))
    except ValueError as exc:
        neticeler.append(("Etibarsız kod yoxlaması", True, str(exc)))

    try:
        load_population(Path("__movcud_olmayan_sectors__.csv"))
        neticeler.append(("Çatışmayan fayl yoxlaması", False, "FileNotFoundError gözlənilirdi"))
    except FileNotFoundError:
        neticeler.append(("Çatışmayan fayl yoxlaması", True, "FileNotFoundError tutuldu"))

    return neticeler


def main() -> None:
    esas_qovluq = Path(".")
    komanda = "ARES-01-Komanda"

    try:
        ehali = load_population(esas_qovluq / "sectors.csv")
        resurslar = load_resources(esas_qovluq / "resources.csv")
        kataloq = load_strategies(esas_qovluq / "strategies.csv")
        handoff = load_handoff(esas_qovluq / "member1_handoff.json")
    except FileNotFoundError as exc:
        print(f"Xəta: {exc}")
        return

    menecer = MissionManager(
        team=komanda,
        population=ehali,
        resources=resurslar,
        catalog=kataloq,
    )
    tedbir_kodlari = standart_tedbirleri_sec(kataloq, resurslar)
    sim = menecer.apply_strategies(tedbir_kodlari)
    test_neticeleri = testleri_islet(kataloq)

    missiya_neticesi = missiya_neticesini_qur(komanda, handoff, sim, tedbir_kodlari)
    (esas_qovluq / "mission_result.json").write_text(
        json.dumps(missiya_neticesi, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    html_hesabat_yarat(
        cixis_yolu=esas_qovluq / "report.html",
        komanda=komanda,
        ehali=ehali,
        handoff=handoff,
        resurslar=resurslar,
        kataloq=kataloq,
        tedbir_kodlari=tedbir_kodlari,
        sim=sim,
        test_neticeleri=test_neticeleri,
    )

    print("Tamamlandı -> mission_result.json və report.html yaradıldı.")
    print("Seçilən tədbirlər:", tedbir_kodlari, "| Status:", sim["status"])


if __name__ == "__main__":
    main()