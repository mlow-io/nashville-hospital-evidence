"""Tests for M2 2025 CMS Hospital Service Area (Catchment) suppression preservation and Excel tie-out."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from openpyxl import load_workbook

from nashville_ed.build_catchment import (
    normalize_hsa_rows,
    parse_suppressed_int,
    run_catchment_build,
)
from nashville_ed.build_pack import _split_named_queries, run_extended_build

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"


def test_hsa_preserves_star_suppression_and_leading_zero_zip():
    rows = normalize_hsa_rows([
        {
            "MEDICARE_PROV_NUM": "440039",
            "ZIP_CD_OF_RESIDENCE": "01730",
            "TOTAL_CASES": "*",
            "TOTAL_DAYS_OF_CARE": "*",
            "TOTAL_CHARGES": "*",
        },
        {
            "MEDICARE_PROV_NUM": "440039",
            "ZIP_CD_OF_RESIDENCE": "37064",
            "TOTAL_CASES": "125",
            "TOTAL_DAYS_OF_CARE": "610",
            "TOTAL_CHARGES": "9500000",
        },
    ])
    assert len(rows) == 2
    assert rows[0]["zip_cd_of_residence"] == "01730"
    assert rows[0]["is_suppressed"] == 1
    assert rows[0]["parsed_total_cases"] is None  # Never coerce '*' to 0 or 5
    assert rows[1]["is_suppressed"] == 0
    assert rows[1]["parsed_total_cases"] == 125
    assert parse_suppressed_int("*") is None


def test_live_catchment_build_and_excel_tab(tmp_path):
    c_raw = RAW_DIR / "catchment" / "hsa_2025_nashville.json"
    if not c_raw.exists() or not (RAW_DIR / "extended_manifest.json").exists():
        pytest.skip("HSA 2025 catchment raw JSON not downloaded locally")

    out = tmp_path / "outputs"
    run_extended_build(ROOT, RAW_DIR, out)
    res = run_catchment_build(ROOT, RAW_DIR, out)
    assert res["hsa_rows"] > 100
    assert res["suppressed_rows"] > 0

    db = sqlite3.connect(out / "nashville_hospital_evidence.sqlite3")
    sup_null = db.execute(
        "SELECT COUNT(*) FROM hospital_service_area_2025 WHERE is_suppressed=1 AND parsed_total_cases IS NOT NULL"
    ).fetchone()[0]
    assert sup_null == 0
    vumc_row = db.execute(
        "SELECT SUM(parsed_total_cases) FROM hospital_service_area_2025 WHERE ccn='440039' AND is_suppressed=0"
    ).fetchone()[0]
    assert vumc_row == 17563

    queries = _split_named_queries(ROOT / "sql" / "reporting_queries.sql")
    rows = db.execute(queries["hsa_2025_hospital_catchment"]).fetchall()
    by_ccn = {r[0]: r for r in rows}
    # Vanderbilt: 15,722 TN ZIP3 (370-385) visible cases (89.5%), excluding MS 386-389, with 1,421 suppressed rows.
    assert by_ccn["440039"][5] == 1421
    assert by_ccn["440039"][6] == 17563
    assert by_ccn["440039"][7] == 15722
    assert by_ccn["440039"][8] == 89.5
    db.close()

    wb = load_workbook(out / "Nashville_Hospital_Evidence_Pack.xlsx", data_only=True)
    assert "Hospital_Catchment_M2" in wb.sheetnames
    md = (out / "reconciliation_7_hospital_catchment.md").read_text(encoding="utf-8")
    assert "Medicare Fee-for-Service inpatient stays only" in md
    assert "never coerced to `0` or `5`" in md
    assert "370–385" in md


def test_hsa_zip3_excludes_mississippi_386_389():
    db = sqlite3.connect(":memory:")
    db.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
    db.execute(
        "INSERT INTO facility_attributes (facility_id, facility_name, address, city_town, state, zip_code, county_parish, hospital_type, hospital_ownership, emergency_services) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("440039", "VANDERBILT UNIVERSITY MEDICAL CENTER", "1211 MEDICAL CENTER DR", "NASHVILLE", "TN", "37232", "DAVIDSON", "Acute Care Hospitals", "Voluntary non-profit - Private", "Yes"),
    )
    sample = [
        ("440039", "37064", "100", 100, "400", 400, "1000000", 1000000.0, 0),  # TN
        ("440039", "38401", "50", 50, "200", 200, "500000", 500000.0, 0),  # TN
        ("440039", "38671", "30", 30, "120", 120, "300000", 300000.0, 0),  # Southaven, MS
        ("440039", "38654", "20", 20, "80", 80, "200000", 200000.0, 0),  # Olive Branch, MS
        ("440039", "38834", "16", 16, "60", 60, "160000", 160000.0, 0),  # Corinth, MS
        ("440039", "37205", "*", None, "*", None, "*", None, 1),  # Suppressed TN
    ]
    db.executemany(
        "INSERT INTO hospital_service_area_2025 VALUES (?,?,?,?,?,?,?,?,?)",
        sample,
    )
    queries = _split_named_queries(ROOT / "sql" / "reporting_queries.sql")
    row = db.execute(queries["hsa_2025_hospital_catchment"]).fetchone()
    db.close()

    assert row[3] == 6  # total_zip_rows
    assert row[4] == 5  # visible_zip_rows
    assert row[5] == 1  # suppressed_zip_rows
    assert row[6] == 216  # visible_medicare_cases
    assert row[7] == 150  # visible_tn_zip_cases (excludes 38671, 38654, 38834)
    assert row[8] == 69.4  # pct_visible_cases_tn_zips
