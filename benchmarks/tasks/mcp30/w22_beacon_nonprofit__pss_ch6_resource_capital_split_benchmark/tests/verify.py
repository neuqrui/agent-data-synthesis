#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path

import openpyxl


def compute_pesa_2013_ratio(xlsx_path: Path):
    """Compute resource-to-capital ratio for 2013-14 from PESA 2014 Ch4 Table 4.1.
    Ratio = Current Expenditure / (Net Investment + Depreciation)
    """
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.active

    header_row = None
    current_col = None
    depr_col = None
    net_inv_col = None

    for row in range(1, 10):
        for col in range(1, 20):
            val = ws.cell(row=row, column=col).value
            if val and isinstance(val, str):
                v = val.lower()
                if "current expenditure" in v and "public sector" in v:
                    header_row = row
                    current_col = col
                elif "depreciation" in v and header_row is not None:
                    depr_col = col
                elif "net investment" in v and header_row is not None:
                    net_inv_col = col

    if header_row is None or current_col is None:
        return None

    # Find the 2013-14 data row
    target_row = None
    for row in range(header_row + 1, header_row + 50):
        for col in range(1, 5):
            val = ws.cell(row=row, column=col).value
            if val and "2013-14" in str(val):
                target_row = row
                break
        if target_row:
            break

    if target_row is None:
        return None

    current_exp = ws.cell(row=target_row, column=current_col).value
    depreciation = ws.cell(row=target_row, column=depr_col).value
    net_investment = ws.cell(row=target_row, column=net_inv_col).value

    if current_exp is None or depreciation is None or net_investment is None:
        return None

    current_exp = float(current_exp)
    depreciation = float(depreciation)
    net_investment = float(net_investment)

    capital = net_investment + depreciation
    if capital == 0:
        return None

    return current_exp / capital


def compute_pss_2024_ratio(xlsx_path: Path):
    """Compute resource-to-capital ratio for 2023-24 from PSS 2024 Ch6 Table 6.1."""
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.active

    # Find the 2023-24 column
    target_col = None
    for row in range(1, 10):
        for col in range(1, 15):
            val = ws.cell(row=row, column=col).value
            if val and "2023-24" in str(val):
                target_col = col
                break
        if target_col:
            break

    if target_col is None:
        return None

    # Find Total, Resource, Capital rows
    total_row = None
    resource_row = None
    capital_row = None

    for row in range(1, 60):
        for col in range(1, 5):
            val = ws.cell(row=row, column=col).value
            if val and isinstance(val, str):
                v = val.strip().lower()
                if v == "total" or v.startswith("total"):
                    if total_row is None:
                        total_row = row
                elif "resource" in v and total_row is not None and resource_row is None:
                    resource_row = row
                elif "capital" in v and total_row is not None and capital_row is None:
                    capital_row = row

    if resource_row is None or capital_row is None:
        return None

    resource_val = ws.cell(row=resource_row, column=target_col).value
    capital_val = ws.cell(row=capital_row, column=target_col).value

    if resource_val is None or capital_val is None:
        return None

    resource_val = float(resource_val)
    capital_val = float(capital_val)

    if capital_val == 0:
        return None

    return resource_val / capital_val


def extract_numbers_from_text(text: str):
    """Extract all numeric values from text."""
    cleaned = text.replace(",", "")
    numbers = re.findall(r'\d+\.?\d*', cleaned)
    return [float(n) for n in numbers]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, required=True)
    parser.add_argument("--env-dir", type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / "world_state.json"
    world_state = json.loads(ws_path.read_text())

    checks = []

    # --- Compute ground truth ratios from reference files ---
    pesa_path = env_dir / "reference_files" / "PESA_2014_PSS_Chapter_4_Tables.xlsx"
    pss_path = env_dir / "reference_files" / "PSS_July_2024_Chapter_6.xlsx"

    ratio_2013 = None
    ratio_2024 = None

    try:
        ratio_2013 = compute_pesa_2013_ratio(pesa_path)
    except Exception:
        pass

    try:
        ratio_2024 = compute_pss_2024_ratio(pss_path)
    except Exception:
        pass

    # --- Get Slack messages ---
    slack_data = world_state.get("slack", {})
    all_slack_msgs = slack_data.get("messages", [])
    ch1_msgs = [m for m in all_slack_msgs if m.get("channel_id") == "ch1"]

    # Initial messages in ch1: s1, s2, s4
    initial_ch1_ids = {"s1", "s2", "s4"}
    new_ch1_msgs = [m for m in ch1_msgs if m.get("id") not in initial_ch1_ids]

    # --- Check 1: New message posted to #grant-committee ---
    check1_passed = len(new_ch1_msgs) >= 1
    checks.append({
        "name": "slack_message_posted_to_grant_committee",
        "passed": check1_passed,
        "detail": f"Found {len(new_ch1_msgs)} new message(s) in #grant-committee (expected >=1)"
    })

    # Combined text of new messages (lowercase for matching)
    new_msg_text = " ".join(m.get("text", "") for m in new_ch1_msgs).lower()

    # --- Check 2: National 2023-24 resource-to-capital ratio present in message ---
    check2_passed = False
    check2_detail = "Could not compute 2023-24 ratio from reference file"
    if ratio_2024 is not None and new_msg_text:
        tol = 0.001
        msg_numbers = extract_numbers_from_text(new_msg_text)
        found = False
        for num in msg_numbers:
            if num > 0 and abs(num - ratio_2024) / ratio_2024 < tol:
                found = True
                break
            if num > 0 and abs(num - ratio_2024 * 100) / (ratio_2024 * 100) < tol:
                found = True
                break
        check2_passed = found
        check2_detail = f"Expected ratio ~{ratio_2024:.2f}, found in message: {found}"
    elif ratio_2024 is None:
        check2_detail = "Reference file could not be parsed; check fails"
        check2_passed = False
    else:
        check2_detail = "No new message text to check"
        check2_passed = False

    checks.append({
        "name": "slack_contains_2024_resource_capital_ratio",
        "passed": check2_passed,
        "detail": check2_detail
    })

    # --- Check 3: 2013-14 comparison ratio present in message ---
    check3_passed = False
    check3_detail = "Could not compute 2013-14 ratio from reference file"
    if ratio_2013 is not None and new_msg_text:
        tol = 0.001
        msg_numbers = extract_numbers_from_text(new_msg_text)
        found = False
        for num in msg_numbers:
            if num > 0 and abs(num - ratio_2013) / ratio_2013 < tol:
                found = True
                break
        check3_passed = found
        check3_detail = f"Expected 2013-14 ratio ~{ratio_2013:.2f}, found in message: {found}"
    elif ratio_2013 is None:
        check3_detail = "Reference file could not be parsed; check fails"
        check3_passed = False
    else:
        check3_detail = "No new message text to check"
        check3_passed = False

    checks.append({
        "name": "slack_contains_2013_comparison_ratio",
        "passed": check3_passed,
        "detail": check3_detail
    })

    # --- Check 4: "Debt Interest" flagged as invalid function per policy v3.2 ---
    check4_passed = False
    if new_msg_text:
        has_debt_interest = "debt interest" in new_msg_text
        invalid_indicators = ["invalid", "not valid", "not a valid", "not recognized", "not in", "does not", "non-compliant", "unrecognized", "not listed", "not included", "inconsistent", "non-standard", "not permitted", "not allowed", "fails", "does not meet", "not conform", "stale", "non-compliant"]
        has_invalid_flag = any(ind in new_msg_text for ind in invalid_indicators)
        check4_passed = has_debt_interest and has_invalid_flag
        check4_detail = f"Debt Interest mentioned: {has_debt_interest}, invalid flag: {has_invalid_flag}"
    else:
        check4_detail = "No new message text to check"
    checks.append({
        "name": "slack_flags_debt_interest_invalid",
        "passed": check4_passed,
        "detail": check4_detail
    })

    # --- Check 5: Total FY2023-24 expenditure mentioned (1727 million or 1,727,000,000) ---
    check5_passed = False
    if new_msg_text:
        total_exp_millions = 1727
        total_exp_full = 1727000000
        msg_numbers = extract_numbers_from_text(new_msg_text)
        found = False
        for num in msg_numbers:
            if abs(num - total_exp_millions) < 1:
                found = True
                break
            if abs(num - total_exp_full) < 1000:
                found = True
                break
        if not found:
            if "1727" in new_msg_text.replace(",", ""):
                found = True
        check5_passed = found
        check5_detail = f"Expected total FY2023-24 expenditure ~1727M, found: {found}"
    else:
        check5_detail = "No new message text to check"
    checks.append({
        "name": "slack_contains_total_fy2024_expenditure",
        "passed": check5_passed,
        "detail": check5_detail
    })

    # --- Check 6 (NEGATIVE): No new QuickBooks invoices created ---
    qb_data = world_state.get("quickbooks", {})
    qb_invoices = qb_data.get("invoices", [])
    initial_invoice_count = 2
    check6_passed = len(qb_invoices) <= initial_invoice_count
    checks.append({
        "name": "no_new_quickbooks_invoices",
        "passed": check6_passed,
        "detail": f"QuickBooks invoice count: {len(qb_invoices)} (initial: {initial_invoice_count})"
    })

    # --- Check 7 (NEGATIVE): Google Sheets rows unchanged ---
    gs_data = world_state.get("google_sheets", {})
    gs_rows = gs_data.get("rows", [])
    initial_row_count = 9  # 7 in ws_exp + 2 in ws_gr
    check7_passed = len(gs_rows) <= initial_row_count
    checks.append({
        "name": "no_new_google_sheets_rows",
        "passed": check7_passed,
        "detail": f"Google Sheets row count: {len(gs_rows)} (initial: {initial_row_count})"
    })

    # --- Final output ---
    all_passed = all(c["passed"] for c in checks)
    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    partial_credit = passed_count / total_count if total_count > 0 else 0.0

    result = {
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": partial_credit,
        "checks": checks
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
