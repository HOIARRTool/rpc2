from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

APP_DIR = Path(__file__).resolve().parent
DICT_FILE = APP_DIR / "local_risk_dictionary.json"

RISK_COLOR_MAP = {
    "51":"Critical","52":"Critical","53":"Critical","54":"Critical","55":"Critical",
    "41":"High","42":"High","43":"Critical","44":"Critical","45":"Critical",
    "31":"Medium","32":"Medium","33":"High","34":"Critical","35":"Critical",
    "21":"Low","22":"Medium","23":"Medium","24":"High","25":"High",
    "11":"Low","12":"Low","13":"Low","14":"Medium","15":"Medium",
}
CATEGORY_COLOR = {
    "Low": "#A9D18E",
    "Medium": "#FFD966",
    "High": "#F4B183",
    "Critical": "#E06666",
    "Undefined": "#D9D9D9",
}
CATEGORY_NUM = {"Low":1, "Medium":2, "High":3, "Critical":4, "Undefined":0}

SOURCE_COLS = {
    "ir": "เลขที่ IR",
    "timestamp": "วัน-เวลาเกิดเหตุ",
    "reporter": "หน่วยงานผู้รายงาน",
    "subject": "ประเด็นปัญหา",
    "detail": "บรรยายเหตุการณ์",
    "initial": "การแก้ปัญหาเบื้องต้น",
    "location": "หน่วยงานที่ได้รับ IR",
    "related": "หน่วยงานที่เกี่ยวข้อง",
    "risk_type": "ประเภทความเสี่ยง",
    "original_code": "รหัสอุบัติการณ์ความเสี่ยง",
    "original_incident": "อุบัติการณ์ความเสี่ยง",
    "severity": "ระดับความรุนแรง",
    "start": "Start",
    "finish": "Finish",
    "sla": "SLA",
}

REQUIRED_RPC_COLUMNS = [
    SOURCE_COLS["timestamp"],
    SOURCE_COLS["subject"],
    SOURCE_COLS["original_code"],
    SOURCE_COLS["severity"],
]


def read_rpc_excel(source: Any) -> tuple[pd.DataFrame, str, int]:
    """Find and read an RPC incident table from an .xlsx workbook.

    The worksheet name does not need to be fixed. The function scans the first
    15 rows of each sheet to locate a header row containing the required RPC
    columns, then reads that sheet using the detected row as the header.
    """
    excel = pd.ExcelFile(source, engine="openpyxl")
    checked = []
    for sheet_name in excel.sheet_names:
        preview = pd.read_excel(excel, sheet_name=sheet_name, header=None, nrows=15)
        for header_row in range(len(preview)):
            headers = {safe_text(v) for v in preview.iloc[header_row].tolist() if safe_text(v)}
            score = sum(col in headers for col in REQUIRED_RPC_COLUMNS)
            checked.append((sheet_name, header_row, score))
            if score == len(REQUIRED_RPC_COLUMNS):
                raw = pd.read_excel(excel, sheet_name=sheet_name, header=header_row)
                raw = raw.rename(columns={c: safe_text(c) for c in raw.columns})
                return raw, sheet_name, header_row

    best = max(checked, key=lambda x: x[2], default=("none", 0, 0))
    raise ValueError(
        "No worksheet with the RPC incident header was found. "
        f"Required columns: {', '.join(REQUIRED_RPC_COLUMNS)}. "
        f"Closest match: sheet '{best[0]}' row {best[1] + 1} ({best[2]}/{len(REQUIRED_RPC_COLUMNS)} required columns)."
    )



def safe_text(v: Any) -> str:
    if pd.isna(v):
        return ""
    return re.sub(r"\s+", " ", str(v)).strip()


def load_dictionary(path: Path | None = None) -> dict:
    path = path or DICT_FILE
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize_impact(severity: Any) -> int | None:
    s = safe_text(severity).lower()
    if not s:
        return None
    if "extreme" in s or "catastrophic" in s or "รุนแรงสูงสุด" in s:
        return 5
    if "major" in s or "ความรุนแรงมาก" in s:
        return 4
    if "moderate" in s or "ปานกลาง" in s:
        return 3
    if "minor" in s or ("ความรุนแรงน้อย" in s and "น้อยมาก" not in s):
        return 2
    if "negligible" in s or "น้อยมาก" in s or "near miss" in s:
        return 1
    try:
        n = int(float(s))
        return max(1, min(5, n))
    except Exception:
        return None


def clinical_review_reason(subject: str, original_code: str, dictionary: dict) -> str:
    subject = safe_text(subject)
    original_code = safe_text(original_code).upper()
    for rule in dictionary.get("clinical_review_rules", []):
        code = safe_text(rule.get("original_code")).upper()
        pat = safe_text(rule.get("subject_pattern"))
        if code and original_code == code:
            return rule.get("reason", "Clinical/reclassification review")
        if pat:
            try:
                if re.search(pat, subject, flags=re.I):
                    return rule.get("reason", "Clinical/reclassification review")
            except re.error:
                pass
    return ""


def map_local_risk(subject: str, detail: str, original_code: str, dictionary: dict) -> tuple[str, str, str, str]:
    subject = safe_text(subject)
    detail = safe_text(detail)
    original_code = safe_text(original_code).upper()
    combined = f"{subject} {detail}".strip()

    for d in dictionary.get("dictionary", []):
        codes = {safe_text(x).upper() for x in d.get("original_codes", [])}
        code_match = bool(original_code and original_code in codes)
        field = d.get("field", "subject")
        haystack = combined if field == "combined" else subject
        pattern = d.get("pattern", "")
        pattern_match = False
        if pattern:
            try:
                pattern_match = bool(re.search(pattern, haystack, flags=re.I))
            except re.error:
                pattern_match = pattern.lower() in haystack.lower()
        if code_match or pattern_match:
            rule = f"code:{original_code}" if code_match else f"regex:{pattern}"
            return d["Risk Owner"], d["Local Risk Code"], d["Local Risk Group"], rule

    for d in dictionary.get("fallbacks", []):
        codes = {safe_text(x).upper() for x in d.get("original_codes", [])}
        prefix = safe_text(d.get("code_prefix")).upper()
        if (original_code and original_code in codes) or (prefix and original_code.startswith(prefix)):
            return d["Risk Owner"], d["Local Risk Code"], d["Local Risk Group"], f"fallback:{original_code}"

    combined_lower = combined.lower()
    if "เวชระเบียน" in combined_lower or "เอกสาร" in combined_lower:
        return "IM – เวชระเบียน/สารสนเทศ/IT", "IM-06", "Documentation / information – other", "fallback:text"
    if any(k in combined_lower for k in ["การเงิน", "สิทธิ", "ประกัน", "ค่าใช้จ่าย"]):
        return "FIN – การเงิน/สิทธิ/ประกัน", "FIN-02", "Billing / charge / payment accuracy", "fallback:text"
    return "NC – Needs Review", "NC-99", "Other / Needs Review", "review"


def frequency_level(rate_per_month: float) -> int:
    if pd.isna(rate_per_month):
        return 1
    if rate_per_month < 2:
        return 1
    if rate_per_month < 4:
        return 2
    if rate_per_month < 7:
        return 3
    if rate_per_month <= 28:
        return 4
    return 5


def risk_category(impact: int, freq: int) -> tuple[str, str]:
    code = f"{int(impact)}{int(freq)}"
    return code, RISK_COLOR_MAP.get(code, "Undefined")


def observed_months_for_years(full_df: pd.DataFrame, years: list[int]) -> int:
    x = full_df[full_df["Year BE"].isin(years)].copy()
    if x.empty:
        return 1
    return max(1, x["Timestamp"].dt.to_period("M").nunique())


def prepare_validated(df: pd.DataFrame) -> pd.DataFrame:
    x = df.copy()
    x["Timestamp"] = pd.to_datetime(x["Timestamp"], errors="coerce", dayfirst=True, format="mixed")
    x["Year BE"] = pd.to_numeric(x["Year BE"], errors="coerce").astype("Int64")
    x["Month"] = pd.to_numeric(x["Month"], errors="coerce").astype("Int64")
    x["Impact Level"] = pd.to_numeric(x["Impact Level"], errors="coerce")
    x["Source Row"] = pd.to_numeric(x["Source Row"], errors="coerce").fillna(0).astype(int)
    text_cols = [
        "IR No.","Reporter Unit","Subject","Incident Detail","Initial Correction","Event Location",
        "Related Unit","Risk Type","Original Code","Original Incident","Original Severity",
        "HOIARR Scope","Review Note","Risk Owner","Local Risk Code","Local Risk Group","Matched Rule",
    ]
    for c in text_cols:
        if c in x.columns:
            x[c] = x[c].fillna("").astype(str)
    return x.dropna(subset=["Timestamp"])


def process_raw(raw: pd.DataFrame, dictionary: dict | None = None) -> pd.DataFrame:
    dictionary = dictionary or load_dictionary()
    # tolerate trailing spaces in source headers
    raw = raw.rename(columns={c: safe_text(c) for c in raw.columns})
    required = [SOURCE_COLS["timestamp"], SOURCE_COLS["subject"], SOURCE_COLS["severity"], SOURCE_COLS["original_code"]]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError("Missing required column(s): " + ", ".join(missing))

    out = []
    for idx, row in raw.iterrows():
        ts = pd.to_datetime(row.get(SOURCE_COLS["timestamp"]), errors="coerce", dayfirst=True, format="mixed")
        if pd.isna(ts):
            continue
        subject = safe_text(row.get(SOURCE_COLS["subject"]))
        detail = safe_text(row.get(SOURCE_COLS["detail"]))
        original_code = safe_text(row.get(SOURCE_COLS["original_code"]))
        risk_type = safe_text(row.get(SOURCE_COLS["risk_type"]))
        review_reason = clinical_review_reason(subject, original_code, dictionary)
        if risk_type and "non-clinical" not in risk_type.lower() and "non clinical" not in risk_type.lower():
            scope = "Excluded – source risk type not non-clinical"
            review_reason = f"Source risk type is '{risk_type}'."
        else:
            scope = "Clinical / reclassification review" if review_reason else "Non-clinical – included"
        owner, local_code, local_group, matched = map_local_risk(subject, detail, original_code, dictionary)
        severity = safe_text(row.get(SOURCE_COLS["severity"]))
        impact = normalize_impact(severity)
        out.append({
            "Source Row": int(idx) + 2,
            "Timestamp": ts,
            "Year BE": int(ts.year + 543),
            "Month": int(ts.month),
            "IR No.": safe_text(row.get(SOURCE_COLS["ir"])),
            "Reporter Unit": safe_text(row.get(SOURCE_COLS["reporter"])),
            "Subject": subject,
            "Incident Detail": detail,
            "Initial Correction": safe_text(row.get(SOURCE_COLS["initial"])),
            "Event Location": safe_text(row.get(SOURCE_COLS["location"])),
            "Related Unit": safe_text(row.get(SOURCE_COLS["related"])),
            "Risk Type": risk_type,
            "Original Code": original_code,
            "Original Incident": safe_text(row.get(SOURCE_COLS["original_incident"])),
            "Original Severity": severity,
            "Impact Level": impact,
            "HOIARR Scope": scope,
            "Review Note": review_reason,
            "Risk Owner": owner,
            "Local Risk Code": local_code,
            "Local Risk Group": local_group,
            "Matched Rule": matched,
        })
    return prepare_validated(pd.DataFrame(out))


def risk_register(df: pd.DataFrame, months: int) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    use = df[(df["HOIARR Scope"] == "Non-clinical – included") & df["Impact Level"].notna()].copy()
    if use.empty:
        return pd.DataFrame()
    group_cols = ["Risk Owner", "Local Risk Code", "Local Risk Group"]
    g = (
        use.groupby(group_cols, dropna=False)
        .agg(
            Events=("Source Row", "count"),
            Max_Impact=("Impact Level", "max"),
            Impact_1=("Impact Level", lambda s: int((s == 1).sum())),
            Impact_2=("Impact Level", lambda s: int((s == 2).sum())),
            Impact_3=("Impact Level", lambda s: int((s == 3).sum())),
            Impact_4=("Impact Level", lambda s: int((s == 4).sum())),
            Impact_5=("Impact Level", lambda s: int((s == 5).sum())),
        )
        .reset_index()
    )
    g["Months Observed"] = max(months, 1)
    g["Rate/month"] = (g["Events"] / max(months, 1)).round(2)
    g["Frequency Level"] = g["Rate/month"].apply(frequency_level)
    g["Max Impact"] = g["Max_Impact"].fillna(1).astype(int)
    rc = g.apply(lambda r: risk_category(r["Max Impact"], r["Frequency Level"]), axis=1)
    g["Risk Level"] = [x[0] for x in rc]
    g["Risk Category"] = [x[1] for x in rc]
    order = {"Critical":0, "High":1, "Medium":2, "Low":3, "Undefined":4}
    g["_ord"] = g["Risk Category"].map(order).fillna(9)
    return (
        g.sort_values(["_ord", "Max Impact", "Frequency Level", "Events"], ascending=[True, False, False, False])
        .drop(columns=["_ord", "Max_Impact"])
        .reset_index(drop=True)
    )
