"""Tests for CMS 45 CFR 180.50 Price Transparency MRF streaming parser, compliance flags, and Excel parity."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from openpyxl import load_workbook
import pytest

from nashville_ed.build_mrf_pack import run_mrf_build
from nashville_ed.build_pack import run_extended_build
from nashville_ed.fetch_mrf import parse_cms_hpt_txt, parse_cms_mrf_rows

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"


def test_parse_cms_hpt_and_tall_wide_mrf_guardrails():
    stanzas = parse_cms_hpt_txt(
        "location-name: Hospital A\n"
        "mrf-url: https://example.org/a.csv\n\n"
        "location-name: Hospital B\n"
        "mrf-url: https://example.org/b.csv\n"
    )
    assert len(stanzas) == 2
    assert stanzas[1]["mrf-url"] == "https://example.org/b.csv"

    tall_csv = [
        "hospital_name,last_updated_on,version",
        "Vanderbilt University Medical Center,2026-10-01,3.0.0",
        "description,code|1,code|1|type,billing_class,setting,standard_charge|gross,standard_charge|discounted_cash,payer_name,plan_name,standard_charge|negotiated_dollar,standard_charge|negotiated_percentage,estimated_amount,standard_charge|methodology",
        "Brain MRI,70553,CPT,facility,outpatient,4000.00,2200.00,Aetna,Commercial,1800.00,,,fee schedule",
        "Brain MRI,70553,CPT,facility,outpatient,4000.00,2200.00,Cigna,Open Access,,75.0,,percent of total billed charges",
        "Brain MRI,70553,CPT,facility,outpatient,4000.00,2200.00,BadRow,Placeholder,0.01,,,other",
    ]
    tall_parsed = parse_cms_mrf_rows(tall_csv, ccn="440039")
    assert tall_parsed["schema_format"] == "cms_v3_tall_csv"
    assert tall_parsed["cms_version"] == "3.0.0"
    assert len(tall_parsed["rows"]) == 3
    assert tall_parsed["rows"][1]["missing_estimate_for_pct"] == 1
    assert tall_parsed["rows"][2]["is_sentinel_price"] == 1

    wide_csv = [
        "hospital_name,last_updated_on,version",
        "Williamson Medical Center,8/1/2026,3.0.0",
        "description,code|1,code|1|type,billing_class,setting,standard_charge|gross,standard_charge|discounted_cash,standard_charge|Aetna|PPO|negotiated_dollar,standard_charge|Aetna|PPO|negotiated_percentage,standard_charge|Aetna|PPO|methodology",
        "Joint Replacement,0470,MS-DRG,facility,inpatient,71000,40000,,65.0,percent of total billed charges",
        "Heart Failure,291,MS-DRG,facility,inpatient,26000,15000,3279.40,,case rate",
    ]
    wide_parsed = parse_cms_mrf_rows(wide_csv, ccn="440029")
    assert wide_parsed["schema_format"] == "cms_v3_wide_csv"
    assert len(wide_parsed["rows"]) == 2
    assert wide_parsed["rows"][0]["code"] == "470"
    assert wide_parsed["rows"][0]["negotiated_percentage"] == 65.0
    assert wide_parsed["rows"][1]["negotiated_dollar"] == 3279.40


def test_mrf_sql_percentage_vs_dollar_separation_and_live_tab(tmp_path):
    if not (RAW_DIR / "mrf" / "mrf_manifest.json").exists() or not (
        RAW_DIR / "extended_manifest.json"
    ).exists():
        pytest.skip("MRF / extended raw extracts not downloaded locally")

    out = tmp_path / "outputs"
    run_extended_build(ROOT, RAW_DIR, out)
    res = run_mrf_build(ROOT, RAW_DIR, out)
    assert res["hospitals_audited"] == 5
    assert res["retained_charge_rows"] > 1000
    assert res["drg_comparison_rows"] >= 4

    db = sqlite3.connect(out / "nashville_hospital_evidence.sqlite3")
    vumc_470 = db.execute(
        """
        SELECT ROUND(AVG(CASE WHEN c.negotiated_dollar > 1.0 THEN c.negotiated_dollar END) / NULLIF(d.avg_mdcr_pymt_amt, 0), 2)
        FROM inpatient_drg_2024 d
        JOIN mrf_standard_charges c ON c.ccn = d.ccn AND c.code_type = 'MS-DRG' AND c.code = '470'
        WHERE d.ccn = '440039' AND d.drg_cd = '470'
        """
    ).fetchone()[0]
    assert vumc_470 is not None and 1.2 < vumc_470 < 5.0

    wb = load_workbook(out / "Nashville_Hospital_Evidence_Pack.xlsx")
    assert "Price_Transparency_MRF" in wb.sheetnames
    ws = wb["Price_Transparency_MRF"]
    assert ws.max_row > 20
