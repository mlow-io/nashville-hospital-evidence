"""Stream-discover and filter public CMS Hospital Price Transparency (45 CFR 180.50) MRF files."""
from __future__ import annotations

from collections.abc import Iterable, Iterator
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

TARGET_CPT_CODES = frozenset({"70553", "72148", "45378", "99284", "99285", "71046", "80053", "93306", "27447"})
TARGET_DRG_CODES = frozenset({"291", "460", "470", "871"})

HOSPITAL_MRF_SOURCES: tuple[dict[str, str], ...] = (
    {
        "ccn": "440039",
        "hospital_name": "Vanderbilt University Medical Center",
        "cms_hpt_url": "https://www.vumc.org/cms-hpt.txt",
        "location_match": "Vanderbilt University Medical Center",
        "fallback_url": "",
    },
    {
        "ccn": "440029",
        "hospital_name": "Williamson Medical Center",
        "cms_hpt_url": "https://williamsonhealth.org/cms-hpt.txt",
        "location_match": "Williamson Medical Center",
        "fallback_url": "https://williamsonhealth.org/content/uploads/2026/08/621501534_williamson-medical-center_standardcharges.csv",
    },
    {
        "ccn": "440082",
        "hospital_name": "Ascension Saint Thomas Hospital",
        "cms_hpt_url": "https://healthcare.ascension.org/cms-hpt.txt",
        "location_match": "Ascension Saint Thomas West",
        "fallback_url": "",
    },
    {
        "ccn": "440161",
        "hospital_name": "TriStar Centennial Medical Center",
        "cms_hpt_url": "https://www.tristarhealth.com/cms-hpt.txt",
        "location_match": "TriStar Centennial Medical Center",
        "fallback_url": "",
    },
    {
        "ccn": "440073",
        "hospital_name": "Maury Regional Medical Center",
        "cms_hpt_url": "https://www.mauryregional.com/cms-hpt.txt",
        "location_match": "Maury Regional Medical Center",
        "fallback_url": "",
    },
)


def parse_cms_hpt_txt(text: str) -> list[dict[str, str]]:
    """Parse key:value stanzas from a CMS hospital price transparency cms-hpt.txt file."""
    entries: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            if current:
                entries.append(current)
                current = {}
            continue
        if ":" in line:
            key, val = line.split(":", 1)
            current[key.strip().lower()] = val.strip()
    if current:
        entries.append(current)
    return entries


def _opt_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in {"na", "n/a", "null", "none", "*"}:
        return None
    s = s.replace("$", "").replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _match_target_code(row: dict[str, str], allowed_cpt: frozenset[str], allowed_drg: frozenset[str]) -> tuple[str, str] | None:
    for slot in ("1", "2", "3", "4"):
        raw_code = str(row.get(f"code|{slot}") or "").strip()
        raw_type = str(row.get(f"code|{slot}|type") or "").strip().upper()
        if not raw_code or not raw_type:
            continue
        if raw_type in {"CPT", "HCPCS"}:
            norm = raw_code.upper()
            if norm in allowed_cpt:
                return norm, raw_type
        elif "DRG" in raw_type:
            digits = raw_code.lstrip("0") or "0"
            if digits in allowed_drg:
                return digits, "MS-DRG"
    return None


def _is_sentinel_and_pct_issue(
    negotiated_dollar: float | None,
    gross_charge: float | None,
    discounted_cash: float | None,
    negotiated_percentage: float | None,
    estimated_amount: float | None,
) -> tuple[int, int]:
    is_sentinel = 0
    for val in (negotiated_dollar, gross_charge, discounted_cash):
        if val is not None and (val <= 1.0 or val >= 500_000.0):
            is_sentinel = 1
            break
    missing_est = 1 if (negotiated_percentage is not None and estimated_amount is None) else 0
    return is_sentinel, missing_est


def parse_cms_mrf_rows(
    lines: Iterable[str],
    *,
    ccn: str,
    target_cpt: frozenset[str] = TARGET_CPT_CODES,
    target_drg: frozenset[str] = TARGET_DRG_CODES,
) -> dict[str, Any]:
    """Stream-parse CMS 2.0/3.0 Tall OR Wide CSV lines into compact filtered charge records."""
    reader = csv.reader(lines)
    meta_keys = next(reader, None)
    meta_vals = next(reader, None)
    headers = next(reader, None)
    if not meta_keys or not meta_vals or not headers:
        raise ValueError("Input CSV ended before CMS v2/v3 metadata and header rows")

    meta_map = {
        k.strip(): meta_vals[i].strip() if i < len(meta_vals) else ""
        for i, k in enumerate(meta_keys)
        if k.strip()
    }
    clean_headers = [h.strip() for h in headers]
    is_tall = "payer_name" in clean_headers

    wide_groups: dict[tuple[str, str], dict[str, int]] = {}
    if not is_tall:
        for idx, h in enumerate(clean_headers):
            if not h.startswith("standard_charge|"):
                continue
            parts = h.split("|")
            if len(parts) == 4:
                _, payer, plan, metric = parts
                wide_groups.setdefault((payer.strip(), plan.strip()), {})[metric.strip()] = idx

    idx_by_name = {h: i for i, h in enumerate(clean_headers)}
    filtered: list[dict[str, Any]] = []
    scanned = 0

    for cells in reader:
        scanned += 1
        row_base: dict[str, str] = {}
        for col in (
            "description",
            "billing_class",
            "setting",
            "modifiers",
            "code|1",
            "code|1|type",
            "code|2",
            "code|2|type",
            "code|3",
            "code|3|type",
            "code|4",
            "code|4|type",
            "standard_charge|gross",
            "standard_charge|discounted_cash",
            "payer_name",
            "plan_name",
            "standard_charge|negotiated_dollar",
            "standard_charge|negotiated_percentage",
            "estimated_amount",
            "standard_charge|methodology",
        ):
            pos = idx_by_name.get(col)
            if pos is not None and pos < len(cells):
                row_base[col] = cells[pos]

        matched = _match_target_code(row_base, target_cpt, target_drg)
        if matched is None:
            continue
        code, code_type = matched
        description = (row_base.get("description") or "").strip()
        billing_class = (row_base.get("billing_class") or "").strip() or "unspecified"
        setting = (row_base.get("setting") or "").strip() or "unspecified"
        modifiers = (row_base.get("modifiers") or "").strip()
        gross = _opt_float(row_base.get("standard_charge|gross"))
        cash = _opt_float(row_base.get("standard_charge|discounted_cash"))

        if is_tall:
            payer = (row_base.get("payer_name") or "").strip() or "(unattributed)"
            plan = (row_base.get("plan_name") or "").strip() or "(all plans)"
            neg_dollar = _opt_float(row_base.get("standard_charge|negotiated_dollar"))
            neg_pct = _opt_float(row_base.get("standard_charge|negotiated_percentage"))
            est = _opt_float(row_base.get("estimated_amount"))
            method = (row_base.get("standard_charge|methodology") or "").strip() or "unspecified"
            sentinel, missing_est = _is_sentinel_and_pct_issue(neg_dollar, gross, cash, neg_pct, est)
            filtered.append(
                {
                    "ccn": ccn,
                    "code": code,
                    "code_type": code_type,
                    "description": description,
                    "billing_class": billing_class,
                    "setting": setting,
                    "modifiers": modifiers,
                    "payer_name": payer,
                    "plan_name": plan,
                    "gross_charge": gross,
                    "discounted_cash": cash,
                    "negotiated_dollar": neg_dollar,
                    "negotiated_percentage": neg_pct,
                    "estimated_amount": est,
                    "methodology": method,
                    "is_sentinel_price": sentinel,
                    "missing_estimate_for_pct": missing_est,
                }
            )
        else:
            # Always emit one baseline row if no payer columns have data for this row
            emitted_payer = False
            for (payer, plan), metric_cols in wide_groups.items():
                neg_dollar = (
                    _opt_float(cells[metric_cols["negotiated_dollar"]])
                    if "negotiated_dollar" in metric_cols and metric_cols["negotiated_dollar"] < len(cells)
                    else None
                )
                neg_pct = (
                    _opt_float(cells[metric_cols["negotiated_percentage"]])
                    if "negotiated_percentage" in metric_cols and metric_cols["negotiated_percentage"] < len(cells)
                    else None
                )
                est = (
                    _opt_float(cells[metric_cols["estimated_amount"]])
                    if "estimated_amount" in metric_cols and metric_cols["estimated_amount"] < len(cells)
                    else None
                )
                method = (
                    cells[metric_cols["methodology"]].strip()
                    if "methodology" in metric_cols and metric_cols["methodology"] < len(cells)
                    else ""
                )
                if neg_dollar is None and neg_pct is None and est is None and not method:
                    continue
                emitted_payer = True
                sentinel, missing_est = _is_sentinel_and_pct_issue(neg_dollar, gross, cash, neg_pct, est)
                filtered.append(
                    {
                        "ccn": ccn,
                        "code": code,
                        "code_type": code_type,
                        "description": description,
                        "billing_class": billing_class,
                        "setting": setting,
                        "modifiers": modifiers,
                        "payer_name": payer,
                        "plan_name": plan,
                        "gross_charge": gross,
                        "discounted_cash": cash,
                        "negotiated_dollar": neg_dollar,
                        "negotiated_percentage": neg_pct,
                        "estimated_amount": est,
                        "methodology": method or "unspecified",
                        "is_sentinel_price": sentinel,
                        "missing_estimate_for_pct": missing_est,
                    }
                )
            if not emitted_payer:
                sentinel, _ = _is_sentinel_and_pct_issue(None, gross, cash, None, None)
                filtered.append(
                    {
                        "ccn": ccn,
                        "code": code,
                        "code_type": code_type,
                        "description": description,
                        "billing_class": billing_class,
                        "setting": setting,
                        "modifiers": modifiers,
                        "payer_name": "(gross_cash_only)",
                        "plan_name": "(none)",
                        "gross_charge": gross,
                        "discounted_cash": cash,
                        "negotiated_dollar": None,
                        "negotiated_percentage": None,
                        "estimated_amount": None,
                        "methodology": "chargemaster_only",
                        "is_sentinel_price": sentinel,
                        "missing_estimate_for_pct": 0,
                    }
                )

    return {
        "schema_format": "cms_v3_tall_csv" if is_tall else "cms_v3_wide_csv",
        "cms_version": meta_map.get("version") or None,
        "last_updated_on": meta_map.get("last_updated_on") or None,
        "rows_scanned": scanned,
        "rows": filtered,
    }


def _http_probe_text(url: str, timeout: int = 15) -> tuple[int, str, str]:
    proc = subprocess.run(
        [
            "curl",
            "-g",
            "-sSL",
            "--max-time",
            str(timeout),
            "-A",
            "Mozilla/5.0",
            "-w",
            "\n__STATUS__:%{http_code}__CT__:%{content_type}",
            url,
        ],
        capture_output=True,
    )
    raw = proc.stdout.decode("utf-8", errors="replace")
    match = re.search(r"\n__STATUS__:(\d+)__CT__:(.*)$", raw)
    if not match:
        return 0, "", raw
    status = int(match.group(1))
    ct = match.group(2).strip()
    body = raw[: match.start()]
    return status, ct, body


def _head_status(url: str, timeout: int = 12) -> tuple[int, str]:
    proc = subprocess.run(
        [
            "curl",
            "-g",
            "-sSIL",
            "--max-time",
            str(timeout),
            "-A",
            "Mozilla/5.0",
            "-w",
            "__STATUS__:%{http_code}__CT__:%{content_type}",
            url,
        ],
        capture_output=True,
    )
    out = proc.stdout.decode("utf-8", errors="replace")
    match = re.search(r"__STATUS__:(\d+)__CT__:(.*)$", out)
    if not match:
        return 0, ""
    return int(match.group(1)), match.group(2).strip()


def _stream_csv_url(url: str, *, ccn: str, timeout: int = 180) -> dict[str, Any]:
    """Stream CSV over HTTP and discard raw bytes after filtering target shoppable codes."""
    proc = subprocess.Popen(
        ["curl", "-g", "-fsSL", "--max-time", str(timeout), "-A", "Mozilla/5.0", url],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None
    hasher = hashlib.sha256()
    byte_count = 0

    def _byte_chunks() -> Iterator[bytes]:
        nonlocal byte_count
        while True:
            chunk = proc.stdout.read(65536)
            if not chunk:
                break
            byte_count += len(chunk)
            hasher.update(chunk)
            yield chunk

    class _ChunkReader(io.RawIOBase):
        def __init__(self, gen: Iterator[bytes]) -> None:
            self._gen = gen
            self._buf = b""

        def readable(self) -> bool:
            return True

        def readinto(self, b: bytearray | memoryview) -> int:  # type: ignore[override]
            while not self._buf:
                try:
                    self._buf = next(self._gen)
                except StopIteration:
                    return 0
            n = min(len(b), len(self._buf))
            b[:n] = self._buf[:n]
            self._buf = self._buf[n:]
            return n

    text_stream = io.TextIOWrapper(_ChunkReader(_byte_chunks()), encoding="utf-8", errors="replace", newline="")
    parsed = parse_cms_mrf_rows(text_stream, ccn=ccn)
    rc = proc.wait()
    if rc != 0:
        err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        raise RuntimeError(f"curl stream failed ({rc}) for {url}: {err}")
    return {
        **parsed,
        "streamed_bytes": byte_count,
        "streamed_sha256": hasher.hexdigest(),
    }


def fetch_nashville_mrf(raw_dir: Path, out_dir: Path | None = None) -> dict[str, Any]:
    raw_dir = Path(raw_dir)
    mrf_dir = raw_dir / "mrf"
    mrf_dir.mkdir(parents=True, exist_ok=True)
    retrieved_at = datetime.now(timezone.utc).isoformat()

    audits: list[dict[str, Any]] = []
    all_rows: list[dict[str, Any]] = []

    for spec in HOSPITAL_MRF_SOURCES:
        ccn = spec["ccn"]
        hname = spec["hospital_name"]
        hpt_url = spec["cms_hpt_url"]
        status, ct, body = _http_probe_text(hpt_url)

        cms_hpt_status = "missing_or_404"
        resolved_url: str | None = None
        mrf_access_status = "unavailable"
        compliance_note = ""
        parsed_meta: dict[str, Any] = {
            "schema_format": None,
            "cms_version": None,
            "last_updated_on": None,
            "streamed_bytes": 0,
            "streamed_sha256": None,
            "rows_scanned": 0,
            "rows": [],
        }

        lower_body = body.lower()
        if "messagechannel" in lower_body or "challenge" in lower_body or status in {403, 429}:
            cms_hpt_status = "access_blocked_403" if status == 403 else "access_blocked_bot_challenge"
            mrf_access_status = "access_blocked"
            compliance_note = (
                f"Public GET on {hpt_url} returned HTTP {status} bot-challenge/403; "
                "automated non-interactive collection did not bypass gate."
            )
        elif "mrf-url:" in lower_body:
            stanzas = parse_cms_hpt_txt(body)
            chosen = next(
                (s for s in stanzas if spec["location_match"].lower() in (s.get("location-name") or "").lower()),
                None,
            )
            if chosen and chosen.get("mrf-url"):
                candidate_url = chosen["mrf-url"]
                head_code, head_ct = _head_status(candidate_url)
                if head_code == 200 and "text/html" not in head_ct.lower():
                    cms_hpt_status = "valid_direct_link"
                    resolved_url = candidate_url
                else:
                    cms_hpt_status = f"broken_cms_hpt_link_http_{head_code}"
                    resolved_url = candidate_url
                    mrf_access_status = f"broken_link_http_{head_code}"
                    compliance_note = (
                        f"cms-hpt.txt listed {candidate_url}, which returned HTTP {head_code} ({head_ct})."
                    )
        elif spec["fallback_url"]:
            cms_hpt_status = "cms_hpt_404_using_financial_page"
            resolved_url = spec["fallback_url"]

        if resolved_url and mrf_access_status.startswith("broken_link") and spec["fallback_url"] and "broken" in cms_hpt_status:
            # Hospital cms-hpt.txt pointed to stale URL, test documented public financial page fallback
            fb_code, fb_ct = _head_status(spec["fallback_url"])
            if fb_code == 200 and "text/html" not in fb_ct.lower():
                cms_hpt_status = "stale_cms_hpt_fallback_to_financial_page"
                resolved_url = spec["fallback_url"]
                compliance_note = (
                    f"Official cms-hpt.txt pointed to a broken URL ({mrf_access_status}); "
                    f"financial page linked live file {resolved_url}."
                )
                mrf_access_status = "unavailable"

        if resolved_url and mrf_access_status == "unavailable":
            parsed_meta = _stream_csv_url(resolved_url, ccn=ccn)
            mrf_access_status = "streamed_ok"
            if not compliance_note:
                compliance_note = (
                    f"Streamed directly via cms-hpt.txt ({parsed_meta['rows_scanned']:,} rows scanned; "
                    f"{len(parsed_meta['rows']):,} target rows retained; raw file discarded)."
                )
            all_rows.extend(parsed_meta["rows"])

        audits.append(
            {
                "ccn": ccn,
                "hospital_name": hname,
                "cms_hpt_url": hpt_url,
                "cms_hpt_status": cms_hpt_status,
                "resolved_mrf_url": resolved_url,
                "mrf_access_status": mrf_access_status,
                "schema_format": parsed_meta["schema_format"],
                "cms_version": parsed_meta["cms_version"],
                "last_updated_on": parsed_meta["last_updated_on"],
                "streamed_bytes": parsed_meta["streamed_bytes"],
                "streamed_sha256": parsed_meta["streamed_sha256"],
                "rows_scanned": parsed_meta["rows_scanned"],
                "retained_rows": len(parsed_meta["rows"]),
                "compliance_note": compliance_note,
            }
        )

    rows_path = mrf_dir / "mrf_nashville_filtered.json"
    rows_bytes = (json.dumps(all_rows, indent=2) + "\n").encode("utf-8")
    rows_path.write_bytes(rows_bytes)

    manifest = {
        "retrieved_at": retrieved_at,
        "target_cpt_codes": sorted(TARGET_CPT_CODES),
        "target_drg_codes": sorted(TARGET_DRG_CODES),
        "total_retained_rows": len(all_rows),
        "filtered_file": str(rows_path.relative_to(raw_dir)),
        "filtered_sha256": hashlib.sha256(rows_bytes).hexdigest(),
        "hospitals": audits,
    }
    (mrf_dir / "mrf_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "mrf_receipt.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    raw_dir = Path(argv[0]) if argv else Path("data/raw")
    out_dir = Path(argv[1]) if argv and len(argv) > 1 else Path("outputs")
    manifest = fetch_nashville_mrf(raw_dir, out_dir=out_dir)
    print(f"MRF fetch complete: total_retained_rows={manifest['total_retained_rows']:,}")
    for h in manifest["hospitals"]:
        print(
            f"  {h['ccn']} {h['hospital_name']}: "
            f"cms_hpt={h['cms_hpt_status']} mrf={h['mrf_access_status']} "
            f"rows={h['retained_rows']:,} mb={h['streamed_bytes']/1048576:.1f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
