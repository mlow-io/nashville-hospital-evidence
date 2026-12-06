"""Build MRF Hospital Price Transparency SQLite tables, Excel Tab 10, and reconciliation brief."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from .build_pack import _query_rows, _split_named_queries


def _write_mrf_sheet(xlsx_path: Path, db: sqlite3.Connection, queries: dict[str, str]) -> None:
    wb = load_workbook(xlsx_path) if xlsx_path.exists() else Workbook()
    if "Sheet" in wb.sheetnames and len(wb.sheetnames) == 1:
        wb.remove(wb.active)

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    title = "Price_Transparency_MRF"
    if title in wb.sheetnames:
        del wb[title]
    ws = wb.create_sheet(title=title)
    ws.append(
        [
            "CMS 45 CFR 180.50 Standard Charge MRF Audit — 5 Nashville Hospitals "
            "(Dollar vs. % Rates Separated; Medicare Multiples Joined on 2024 CMS FFS DRGs)"
        ]
    )
    ws["A1"].font = Font(bold=True, size=11)

    acols, arows = _query_rows(db, queries["mrf_access_and_compliance_audit"])
    ws.append(acols)
    for idx in range(1, len(acols) + 1):
        c = ws.cell(row=2, column=idx)
        c.font = header_font
        c.fill = header_fill
    for r in arows:
        ws.append(list(r))

    ws.append([])
    ws.append(["Commercial Negotiated MS-DRG Dollar Rates vs. 2024 Medicare FFS Inpatient Payments"])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True, size=11)
    dcols, drows = _query_rows(db, queries["mrf_commercial_vs_medicare_drg"])
    dhdr = ws.max_row + 1
    ws.append(dcols)
    for idx in range(1, len(dcols) + 1):
        c = ws.cell(row=dhdr, column=idx)
        c.font = header_font
        c.fill = header_fill
    for r in drows:
        ws.append(list(r))

    ws.append([])
    ws.append(["Shoppable CPT / HCPCS / MS-DRG Standard Charge Summary (Setting & Methodology Split)"])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True, size=11)
    scols, srows = _query_rows(db, queries["mrf_shoppable_summary"])
    shdr = ws.max_row + 1
    ws.append(scols)
    for idx in range(1, len(scols) + 1):
        c = ws.cell(row=shdr, column=idx)
        c.font = header_font
        c.fill = header_fill
    for r in srows:
        ws.append(list(r))

    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 36
    ws.column_dimensions["C"].width = 24
    ws.column_dimensions["D"].width = 38
    ws.freeze_panes = "A3"
    wb.save(xlsx_path)


def run_mrf_build(root: Path, raw_dir: Path, out_dir: Path) -> dict[str, Any]:
    root = Path(root)
    raw_dir = Path(raw_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((raw_dir / "mrf" / "mrf_manifest.json").read_text(encoding="utf-8"))
    charges = json.loads((raw_dir / "mrf" / "mrf_nashville_filtered.json").read_text(encoding="utf-8"))

    db_path = out_dir / "nashville_hospital_evidence.sqlite3"
    db = sqlite3.connect(db_path)
    db.executescript((root / "sql" / "schema.sql").read_text(encoding="utf-8"))
    db.execute("DELETE FROM mrf_standard_charges")
    db.execute("DELETE FROM mrf_access_audit")

    for h in manifest["hospitals"]:
        db.execute(
            "INSERT INTO mrf_access_audit VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                h["ccn"],
                h["hospital_name"],
                h["cms_hpt_url"],
                h["cms_hpt_status"],
                h["resolved_mrf_url"],
                h["mrf_access_status"],
                h["schema_format"],
                h["cms_version"],
                h["last_updated_on"],
                h["streamed_bytes"],
                h["streamed_sha256"],
                h["rows_scanned"],
                h["retained_rows"],
                h["compliance_note"],
            ),
        )

    for r in charges:
        db.execute(
            """
            INSERT INTO mrf_standard_charges (
                ccn, code, code_type, description, billing_class, setting, modifiers,
                payer_name, plan_name, gross_charge, discounted_cash,
                negotiated_dollar, negotiated_percentage, estimated_amount,
                methodology, is_sentinel_price, missing_estimate_for_pct
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                r["ccn"],
                r["code"],
                r["code_type"],
                r["description"],
                r["billing_class"],
                r["setting"],
                r["modifiers"],
                r["payer_name"],
                r["plan_name"],
                r["gross_charge"],
                r["discounted_cash"],
                r["negotiated_dollar"],
                r["negotiated_percentage"],
                r["estimated_amount"],
                r["methodology"],
                r["is_sentinel_price"],
                r["missing_estimate_for_pct"],
            ),
        )
    db.commit()

    queries = _split_named_queries(root / "sql" / "reporting_queries.sql")
    _, audit_rows = _query_rows(db, queries["mrf_access_and_compliance_audit"])
    _, drg_rows = _query_rows(db, queries["mrf_commercial_vs_medicare_drg"])
    _, shop_rows = _query_rows(db, queries["mrf_shoppable_summary"])

    xlsx_path = out_dir / "Nashville_Hospital_Evidence_Pack.xlsx"
    _write_mrf_sheet(xlsx_path, db, queries)

    def _fmt_usd(val: float | None) -> str:
        return f"${val:,.2f}" if val is not None else "n/a"

    lines = [
        "# Reconciliation #8: Five-Hospital CMS Price Transparency (`45 CFR §180.50` MRF Audit)",
        "",
        "> [!IMPORTANT]",
        "> **Analytical & Compliance Guardrails:** Percentage-of-billed-charges (`%`) payer rows are strictly separated from fixed dollar (`$`) negotiated rates and are never averaged together. Sentinel/outlier values (`<= $1.00` or `>= $500,000`) are excluded from summary averages and counted separately. Hospitals whose public `cms-hpt.txt` returned HTTP `404` or automated bot-challenge/`403` gates were recorded honestly as unavailable without bypassing protections.",
        "",
        "## 1. Public MRF Accessibility & CMS Schema Audit (Five Nashville CCNs)",
        "",
        "| CCN | Hospital | `cms-hpt.txt` Status | MRF Access | Schema Format | Updated | Streamed (MB) | Retained Rows | Sentinel Prices (`<= $1` / `>= $500k`) | `%` Rows Missing Estimate | Note |",
        "|---|---|---|---|---|---|---:|---:|---:|---:|---|",
    ]
    for (
        ccn,
        fname,
        hpt_stat,
        mrf_stat,
        sfmt,
        ver,
        updated,
        mb,
        ret,
        sent,
        pct_miss,
        note,
    ) in audit_rows:
        lines.append(
            f"| `{ccn}` | {fname} | `{hpt_stat}` | `{mrf_stat}` | `{sfmt or 'n/a'}` | `{updated or 'n/a'}` | {mb or 0:.1f} | {ret:,} | {sent:,} | {pct_miss:,} | {note} |"
        )

    lines.extend(
        [
            "",
            "## 2. Commercial Negotiated MS-DRG Dollar Rates vs. 2024 CMS Medicare FFS Payments",
            "",
            "| CCN | Hospital | DRG | Service Description | 2024 Medicare Discharges | 2024 Avg Medicare Payment | Avg Commercial Dollar | Min Commercial | Max Commercial | Commercial / Medicare Multiple |",
            "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for (
        ccn,
        fname,
        drg_cd,
        drg_desc,
        dschrgs,
        mdcr_pmt,
        _tot_pmt,
        _chg,
        c_cnt,
        c_min,
        c_avg,
        c_max,
        mult,
    ) in drg_rows:
        mult_s = f"{mult:.2f}x" if mult is not None else "n/a"
        lines.append(
            f"| `{ccn}` | {fname} | `{drg_cd}` | {drg_desc} | {dschrgs:,} | {_fmt_usd(mdcr_pmt)} | {_fmt_usd(c_avg)} ({c_cnt} plans) | {_fmt_usd(c_min)} | {_fmt_usd(c_max)} | {mult_s} |"
        )

    lines.extend(
        [
            "",
            "## 3. Target Shoppable Services (Billing Class, Setting & Dollar vs. `%` Split)",
            "",
            "| CCN | Hospital | Code | Type | Class | Setting | Avg Gross | Discounted Cash | Dollar Plans | Min–Max Commercial (`$`) | `%`-of-Charge Plans (Mean `%`) |",
            "|---|---|---|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for (
        ccn,
        fname,
        code,
        ctype,
        bclass,
        _desc,
        setting,
        gross,
        cash,
        d_cnt,
        d_min,
        _d_mean,
        d_max,
        p_cnt,
        p_mean,
        _sent,
    ) in shop_rows:
        rng = f"{_fmt_usd(d_min)} – {_fmt_usd(d_max)}" if d_cnt else "n/a"
        pct_s = f"{p_cnt} ({p_mean:.1f}%)" if p_cnt and p_mean is not None else "0"
        lines.append(
            f"| `{ccn}` | {fname} | `{code}` | `{ctype}` | `{bclass}` | `{setting}` | {_fmt_usd(gross)} | {_fmt_usd(cash)} | {d_cnt:,} | {rng} | {pct_s} |"
        )

    lines.append("")
    md_path = out_dir / "reconciliation_8_hospital_price_transparency.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    db.close()

    return {
        "hospitals_audited": len(audit_rows),
        "retained_charge_rows": len(charges),
        "drg_comparison_rows": len(drg_rows),
        "shoppable_summary_rows": len(shop_rows),
        "markdown_report": str(md_path),
    }


def main(argv: list[str] | None = None) -> int:
    root = Path(argv[0]) if argv else Path(".")
    res = run_mrf_build(root, root / "data" / "raw", root / "outputs")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
