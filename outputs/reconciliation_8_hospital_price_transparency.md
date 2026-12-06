# Reconciliation #8: Five-Hospital CMS Price Transparency (`45 CFR §180.50` MRF Audit)

> [!IMPORTANT]
> **Analytical & Compliance Guardrails:** Percentage-of-billed-charges (`%`) payer rows are strictly separated from fixed dollar (`$`) negotiated rates and are never averaged together. Sentinel/outlier values (`<= $1.00` or `>= $500,000`) are excluded from summary averages and counted separately. Hospitals whose public `cms-hpt.txt` returned HTTP `404` or automated bot-challenge/`403` gates were recorded honestly as unavailable without bypassing protections.

## 1. Public MRF Accessibility & CMS Schema Audit (Five Nashville CCNs)

| CCN | Hospital | `cms-hpt.txt` Status | MRF Access | Schema Format | Updated | Streamed (MB) | Retained Rows | Sentinel Prices (`<= $1` / `>= $500k`) | `%` Rows Missing Estimate | Note |
|---|---|---|---|---|---|---:|---:|---:|---:|---|
| `440029` | WILLIAMSON MEDICAL CENTER | `stale_cms_hpt_fallback_to_financial_page` | `streamed_ok` | `cms_v3_wide_csv` | `8/1/2026` | 168.6 | 1,309 | 0 | 598 | Official cms-hpt.txt pointed to a broken URL (broken_link_http_404); financial page linked live file https://williamsonhealth.org/content/uploads/2026/08/621501534_williamson-medical-center_standardcharges.csv. |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `valid_direct_link` | `streamed_ok` | `cms_v3_tall_csv` | `2026-10-01` | 194.1 | 4,521 | 9 | 9 | Streamed directly via cms-hpt.txt (733,800 rows scanned; 4,521 target rows retained; raw file discarded). |
| `440073` | MAURY REGIONAL HOSPITAL | `access_blocked_403` | `access_blocked` | `n/a` | `n/a` | 0.0 | 0 | 0 | 0 | Public GET on https://www.mauryregional.com/cms-hpt.txt returned HTTP 403 bot-challenge/403; automated non-interactive collection did not bypass gate. |
| `440082` | ASCENSION SAINT THOMAS HOSPITAL | `broken_cms_hpt_link_http_404` | `broken_link_http_404` | `n/a` | `n/a` | 0.0 | 0 | 0 | 0 | cms-hpt.txt listed https://healthcare.ascension.org/-/media/project/ascension/healthcare/price-transparency-files/tn-csv/620347580-1629025648_saint-thomas-west-hospital_standardcharges.csv, which returned HTTP 404 (text/html). |
| `440161` | TRISTAR CENTENNIAL MEDICAL CENTER | `access_blocked_bot_challenge` | `access_blocked` | `n/a` | `n/a` | 0.0 | 0 | 0 | 0 | Public GET on https://www.tristarhealth.com/cms-hpt.txt returned HTTP 429 bot-challenge/403; automated non-interactive collection did not bypass gate. |

## 2. Commercial Negotiated MS-DRG Dollar Rates vs. 2024 CMS Medicare FFS Payments

| CCN | Hospital | DRG | Service Description | 2024 Medicare Discharges | 2024 Avg Medicare Payment | Avg Commercial Dollar | Min Commercial | Max Commercial | Commercial / Medicare Multiple |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `440029` | WILLIAMSON MEDICAL CENTER | `291` | HEART FAILURE AND SHOCK WITH MCC | 141 | $6,876.89 | $3,279.40 (1 plans) | $3,279.40 | $3,279.40 | 0.48x |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `291` | HEART FAILURE AND SHOCK WITH MCC | 182 | $10,583.36 | $19,834.04 (57 plans) | $4,918.05 | $36,610.12 | 1.87x |
| `440029` | WILLIAMSON MEDICAL CENTER | `460` | SPINAL FUSION EXCEPT CERVICAL WITHOUT MCC | 28 | $21,168.29 | n/a (0 plans) | n/a | n/a | n/a |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `460` | SPINAL FUSION EXCEPT CERVICAL WITHOUT MCC | 60 | $25,488.43 | n/a (0 plans) | n/a | n/a | n/a |
| `440029` | WILLIAMSON MEDICAL CENTER | `470` | MAJOR HIP AND KNEE JOINT REPLACEMENT OR REATTACHMENT OF LOWER EXTREMITY WITHOUT MCC | 23 | $10,419.78 | n/a (0 plans) | n/a | n/a | n/a |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `470` | MAJOR HIP AND KNEE JOINT REPLACEMENT OR REATTACHMENT OF LOWER EXTREMITY WITHOUT MCC | 64 | $14,874.39 | $31,145.08 (57 plans) | $12,427.82 | $68,033.03 | 2.09x |
| `440029` | WILLIAMSON MEDICAL CENTER | `871` | SEPTICEMIA OR SEVERE SEPSIS WITHOUT MV >96 HOURS WITH MCC | 203 | $10,767.00 | n/a (0 plans) | n/a | n/a | n/a |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `871` | SEPTICEMIA OR SEVERE SEPSIS WITHOUT MV >96 HOURS WITH MCC | 423 | $15,877.66 | $29,551.04 (57 plans) | $6,320.82 | $55,394.27 | 1.86x |

## 3. Target Shoppable Services (Billing Class, Setting & Dollar vs. `%` Split)

| CCN | Hospital | Code | Type | Class | Setting | Avg Gross | Discounted Cash | Dollar Plans | Min–Max Commercial (`$`) | `%`-of-Charge Plans (Mean `%`) |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|
| `440029` | WILLIAMSON MEDICAL CENTER | `27447` | `CPT` | `facility` | `outpatient` | n/a | n/a | 32 | $1,482.89 – $34,746.61 | 1 (80.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `27447` | `CPT` | `professional` | `outpatient` | n/a | n/a | 58 | $199.11 – $1,866.65 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `27447` | `CPT` | `professional` | `both` | n/a | n/a | 412 | $9.73 – $4,790.20 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `45378` | `CPT` | `facility` | `outpatient` | n/a | n/a | 32 | $662.97 – $2,886.00 | 1 (80.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `45378` | `CPT` | `professional` | `outpatient` | n/a | n/a | 42 | $163.38 – $327.06 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `45378` | `CPT` | `professional` | `both` | n/a | n/a | 872 | $6.90 – $1,464.00 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `70553` | `CPT` | `facility` | `inpatient` | $5,488.50 | $3,094.58 | 33 | $2,036.23 – $5,214.08 | 33 (74.9%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `70553` | `CPT` | `facility` | `outpatient` | $5,488.50 | $3,094.58 | 98 | $246.46 – $5,214.08 | 66 (62.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `70553` | `CPT` | `professional` | `outpatient` | n/a | n/a | 50 | $107.16 – $317.95 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `70553` | `CPT` | `professional` | `both` | n/a | n/a | 662 | $6.90 – $3,020.00 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `71046` | `CPT` | `facility` | `inpatient` | $524.70 | $295.84 | 33 | $194.66 – $498.46 | 33 (74.9%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `71046` | `CPT` | `facility` | `outpatient` | $524.70 | $295.84 | 97 | $14.38 – $498.46 | 66 (62.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `71046` | `CPT` | `professional` | `outpatient` | n/a | n/a | 50 | $10.26 – $32.20 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `71046` | `CPT` | `professional` | `both` | n/a | n/a | 514 | $1.38 – $157.73 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `72148` | `CPT` | `facility` | `inpatient` | $2,721.60 | $1,534.52 | 33 | $1,009.71 – $2,585.52 | 33 (74.9%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `72148` | `CPT` | `facility` | `outpatient` | $2,721.60 | $1,534.52 | 98 | $147.39 – $2,585.52 | 66 (62.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `72148` | `CPT` | `professional` | `outpatient` | n/a | n/a | 50 | $69.44 – $190.53 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `72148` | `CPT` | `professional` | `both` | n/a | n/a | 318 | $2.84 – $2,639.74 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `80053` | `CPT` | `facility` | `inpatient` | $93.60 | $52.77 | 11 | $34.73 – $88.92 | 11 (74.9%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `80053` | `CPT` | `facility` | `outpatient` | $93.60 | $52.77 | 54 | $7.21 – $88.92 | 22 (62.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `80053` | `CPT` | `professional` | `outpatient` | n/a | n/a | 42 | $10.56 – $10.56 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `93306` | `CPT` | `facility` | `inpatient` | $3,143.20 | $1,772.23 | 22 | $1,166.13 – $2,986.04 | 22 (74.9%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `93306` | `CPT` | `facility` | `outpatient` | $3,143.20 | $1,772.23 | 70 | $148.77 – $2,986.04 | 44 (62.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `93306` | `CPT` | `professional` | `outpatient` | n/a | n/a | 50 | $66.65 – $187.38 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `93306` | `CPT` | `professional` | `both` | n/a | n/a | 401 | $3.16 – $1,900.08 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `99284` | `CPT` | `facility` | `inpatient` | $2,165.10 | $1,220.75 | 33 | $474.47 – $2,477.79 | 33 (74.9%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `99284` | `CPT` | `facility` | `outpatient` | $2,165.10 | $1,220.75 | 100 | $115.01 – $2,477.79 | 66 (62.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `99284` | `CPT` | `professional` | `outpatient` | n/a | n/a | 42 | $118.65 – $118.65 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `99284` | `CPT` | `professional` | `both` | n/a | n/a | 342 | $5.58 – $523.00 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `99285` | `CPT` | `facility` | `inpatient` | $3,299.43 | $1,860.32 | 33 | $677.19 – $3,834.68 | 33 (74.9%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `99285` | `CPT` | `facility` | `outpatient` | $3,299.43 | $1,860.32 | 99 | $216.48 – $3,834.68 | 66 (62.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `99285` | `CPT` | `professional` | `outpatient` | n/a | n/a | 42 | $172.65 – $172.65 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `99285` | `CPT` | `professional` | `both` | n/a | n/a | 378 | $5.67 – $759.00 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `27447` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 29 | $2,155.00 – $28,356.40 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `45378` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 31 | $759.12 – $4,614.00 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `70553` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 19 | $284.79 – $1,087.41 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `71046` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 19 | $19.66 – $192.21 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `72148` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 19 | $194.77 – $543.61 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `80053` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 25 | $10.56 – $23.76 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `93306` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 15 | $203.37 – $1,206.85 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `99284` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 15 | $157.22 – $921.59 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `99285` | `HCPCS` | `facility` | `outpatient` | n/a | n/a | 15 | $295.93 – $1,315.33 | 0 |
| `440029` | WILLIAMSON MEDICAL CENTER | `291` | `MS-DRG` | `facility` | `inpatient` | n/a | n/a | 1 | $3,279.40 – $3,279.40 | 0 |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `291` | `MS-DRG` | `facility` | `inpatient` | n/a | n/a | 57 | $4,918.05 – $36,610.12 | 3 (80.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `460` | `MS-DRG` | `facility` | `inpatient` | n/a | n/a | 0 | n/a | 1 (65.0%) |
| `440029` | WILLIAMSON MEDICAL CENTER | `470` | `MS-DRG` | `facility` | `inpatient` | n/a | n/a | 0 | n/a | 1 (65.0%) |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `470` | `MS-DRG` | `facility` | `inpatient` | n/a | n/a | 57 | $12,427.82 – $68,033.03 | 3 (80.0%) |
| `440039` | VANDERBILT UNIVERSITY MEDICAL CENTER | `871` | `MS-DRG` | `facility` | `inpatient` | n/a | n/a | 57 | $6,320.82 – $55,394.27 | 3 (80.0%) |
