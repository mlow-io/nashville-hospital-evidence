# Nashville Hospital Evidence & Reconciliation Pack

An auditable SQLite, SQL, Python, and 9-tab Excel reporting package built on pinned public CMS datasets across five Middle Tennessee acute-care hospitals (`440029` Williamson Medical Center, `440039` Vanderbilt University Medical Center, `440073` Maury Regional Hospital, `440082` Ascension Saint Thomas Hospital, `440161` TriStar Centennial Medical Center).

## Five-Hospital Snapshot (2024 Medicare FFS Inpatient & 2025 Catchment)

| CCN | Hospital | 2024 Discharges | Weighted Avg Charge | Weighted Total Payment | Weighted Medicare Payment | 2025 Visible Medicare Catchment (TN ZIP3 `370–385`) |
|---|---|---:|---:|---:|---:|---:|
| `440039` | Vanderbilt University Medical Center | 9,486 | $141,091.34 | $31,323.40 | $19,991.46 | 89.5% (`15,722 / 17,563`) |
| `440082` | Ascension Saint Thomas Hospital | 7,289 | $105,567.27 | $19,676.41 | $16,283.58 | 96.4% (`16,652 / 17,271`) |
| `440161` | TriStar Centennial Medical Center | 3,961 | $213,012.41 | $23,022.11 | $18,577.65 | 92.7% (`10,912 / 11,775`) |
| `440073` | Maury Regional Hospital | 2,510 | $52,051.53 | $11,197.73 | $9,783.94 | 99.8% (`6,911 / 6,922`) |
| `440029` | Williamson Medical Center | 1,656 | $36,567.15 | $10,863.43 | $9,086.85 | 100.0% (`3,516 / 3,516`) |

*Figures above cover Medicare Fee-for-Service inpatient stays only (`709` DRG rows in 2024; `4,324` patient-ZIP origin rows in 2025 with CMS `<11` `*` suppression kept as `NULL`). Charge-vs-payment averages are weighted by discharges (`SUM(Tot_Dschrgs * Avg) / SUM(Tot_Dschrgs)`), not unweighted DRG rows.*

## Analyses Included

1. **ED Timely & Effective Care Guardrails:** Uses pinned CMS Hospital Compare datasets (`yv7e-xc69`, `xubh-q36u`, `y9us-9xdf`), flags mixed reporting years (`2025` `OP_18b` minutes vs. `2024` `OP_22` %) inside the same release, and preserves `Not Available` (`Footnote 5` on `440082`) without coercing missingness to zero.
2. **Sparse CMS Archive Monitor (`2026-08-13 → 2026-09-30 → 2026-11-12`):** Selects strictly by dataset ID (`yv7e-xc69`) to reject the similarly named Rural Emergency Hospital CSV (`97xg-v3wv`), preserves hospitals across sparse `2026-09-30` updates by carrying forward `2026-08-13`, classifies 9-month rolling collection-window overlaps (`190 → 193` min at Williamson Medical Center), and exports SQL-tied workbook tabs.
3. **Medicare Inpatient Charge vs. Payment (2024 MS-DRGs):** Computes discharge-weighted hospital averages across `709` Nashville DRG rows, exposes why unweighted averages distort totals (by `$19,995.73` per stay at TriStar Centennial alone), and separates chargemaster list prices from actual Medicare FFS payments.
4. **Hospital Cost Reports (HCRIS `2022–2024`) & CMS CERT Payment Integrity (RY 2025):** Adds 15 all-payer hospital cost-report rows (`calendar_aligned` vs. `fiscal_year_offset` guardrails; gross charges vs. contractual allowances vs. net patient revenue vs. net income) alongside RY 2025 CERT unweighted sample claim lines vs. distinct claims (`163,940` lines across `37,581` distinct claims) and an explicitly illustrative `837 → 835 / EFT / EOB` ledger.
5. **Medicare Hospital Catchment (CMS Hospital Service Area 2025):** Maps `4,324` patient-ZIP origin rows across the 5 Nashville CCNs, preserving `*` (`<11` cases) suppression and blank ZIPs as `NULL`, and using USPS ZIP3 `370–385` (excluding Mississippi `386–389`; rare cross-border ZIPs unresolved by ZIP3) to distinguish regional referral hubs from local community catchment.
6. **Hospital Price Transparency (`45 CFR §180.50` CMS 3.0 MRF Audit):** Probes all 5 Nashville `cms-hpt.txt` manifests, streams `362.7 MB` of public CMS 3.0 Tall (`Vanderbilt`) and Wide (`Williamson`) CSVs into a filtered extract (`5,830` rows across 12 shoppable CPT/HCPCS & MS-DRG codes) without storing raw multi-hundred-MB files on disk, separates percentage-of-charge rows from fixed dollar negotiated rates (`$`), flags sentinel values and broken/gated `cms-hpt.txt` links (`Ascension` HTTP `404`, `TriStar`/`Maury` anti-bot/`403`), and joins inpatient MS-DRG commercial rates against 2024 CMS Medicare FFS payments (`1.86x–2.09x` at Vanderbilt).

## Quickstart

```sh
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -e ".[dev]"

# 1. Fetch live CMS Timely Care, archives, footnotes, 2024 Inpatient DRG, HCRIS, CERT, and HSA Catchment
PYTHONPATH=src python3 -m nashville_ed.fetch data/raw
PYTHONPATH=src python3 -m nashville_ed.fetch_extended data/raw
PYTHONPATH=src python3 -m nashville_ed.fetch_finance data/raw outputs
PYTHONPATH=src python3 -m nashville_ed.fetch_catchment data/raw outputs
PYTHONPATH=src python3 -m nashville_ed.fetch_mrf data/raw outputs

# 2. Build brief, SQLite warehouse, 10-tab Excel workbook, and Markdown reconciliations
PYTHONPATH=src python3 -m nashville_ed.build_brief data/raw outputs
PYTHONPATH=src python3 -m nashville_ed.build_pack .
PYTHONPATH=src python3 -m nashville_ed.build_finance_pack .
PYTHONPATH=src python3 -m nashville_ed.build_catchment .
PYTHONPATH=src python3 -m nashville_ed.build_mrf_pack .

# 3. Verify reference rows, sparse archives, HCRIS/CERT/HSA guards, SQL-to-Excel parity, and mutation tests
PYTHONPATH=src python3 -m pytest -v
```

## Outputs & Documentation

- [`outputs/Nashville_Hospital_Evidence_Pack.xlsx`](outputs/Nashville_Hospital_Evidence_Pack.xlsx) — 9-tab Excel workbook (`Observations_M1`, `Sparse_Archive_Diffs`, `Charge_vs_Payment_RCM`, `Data_Dictionary`, `Exceptions_and_Caveats`, `Sources_and_Audit`, `HCRIS_5_Hospitals`, `CERT_Error_Categories`, `Hospital_Catchment_M2`)
- [`outputs/reconciliation_4_hospital_releases.md`](outputs/reconciliation_4_hospital_releases.md) — Sparse archive & 9-month period-overlap reconciliation
- [`outputs/reconciliation_5_charge_vs_payment.md`](outputs/reconciliation_5_charge_vs_payment.md) — Discharge-weighted Inpatient Charge vs. Payment report
- [`outputs/reconciliation_6_hospital_costs_and_cert.md`](outputs/reconciliation_6_hospital_costs_and_cert.md) — HCRIS all-payer hospital finance (`2022–2024`), RY 2025 CERT error categories, & illustrative `837/835` math
- [`outputs/reconciliation_7_hospital_catchment.md`](outputs/reconciliation_7_hospital_catchment.md) — 2025 CMS Hospital Service Area Medicare FFS catchment & `<11` suppression report
- [`outputs/reconciliation_8_hospital_price_transparency.md`](outputs/reconciliation_8_hospital_price_transparency.md) — CMS `45 CFR §180.50` MRF accessibility, sentinel audit, & Commercial-to-Medicare multiples
- [`outputs/nashville_ed_brief.md`](outputs/nashville_ed_brief.md) · [`sql/reporting_queries.sql`](sql/reporting_queries.sql) · [`METHODOLOGY.md`](METHODOLOGY.md)
