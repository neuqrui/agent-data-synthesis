#!/usr/bin/env python3
"""Deterministic verifier for pf2_irr_2021_pfi_2019_erp_regional_capital_exposure."""
import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

try:
    import openpyxl
except ImportError:
    print(json.dumps({"all_passed": False, "passed_count": 0, "total_count": 6,
                      "partial_credit": 0.0,
                      "checks": [{"name": "openpyxl_available", "passed": False,
                                  "detail": "openpyxl not installed"}]}))
    sys.exit(1)


def normalize_region(name):
    """Normalize region name to canonical PSBP key."""
    if name is None:
        return None
    n = str(name).strip().lower().replace("&", "and").replace("-", " ")
    if "north east" in n or n == "ne":
        return "NE"
    if "humber" in n or "lincolnshire" in n or "hlr" in n:
        return "HLR"
    if "north west" in n or n == "nw":
        return "NW"
    if "yorkshire" in n or "yorks" in n:
        return "YORKS"
    if "midlands" in n:
        return "MIDLANDS"
    return None


def extract_irr_from_info_sheet(ws):
    """Extract IRR percentage from a PSBP Info sheet."""
    irr_value = None
    irr_label_found = False
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=ws.max_column):
        for cell in row:
            v = str(cell.value).strip() if cell.value is not None else ""
            if "irr" in v.lower() and ("equity" in v.lower() or "project" in v.lower() or v.lower().strip() == "irr"):
                irr_label_found = True
                # Look at cells in the same row to the right
                row_cells = [c for c in ws[cell.row] if c.column > cell.column]
                for rc in row_cells:
                    if rc.value is not None:
                        try:
                            num = float(rc.value)
                            if 0.03 < num < 0.30:
                                irr_value = num
                                break
                            elif 3.0 < num < 30.0:
                                irr_value = num / 100.0
                                break
                        except (ValueError, TypeError):
                            continue
                if irr_value is not None:
                    break
        if irr_value is not None:
            break
    # Fallback: search for any percentage-like value in the sheet
    if irr_value is None:
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=ws.max_column):
            for cell in row:
                if cell.value is not None:
                    try:
                        num = float(cell.value)
                        if 0.05 < num < 0.25:
                            irr_value = num
                            break
                        elif 5.0 < num < 25.0:
                            irr_value = num / 100.0
                            break
                    except (ValueError, TypeError):
                        continue
            if irr_value is not None:
                break
    return irr_value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, default=".")
    parser.add_argument("--env-dir", type=str, default=".")
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ref_dir = env_dir / "reference_files"
    checks = []

    # --- Parse 2021 PF2 IRR file ---
    irr_file = ref_dir / "PF2_Equity_IRR_Data_as_at_31_March_2021.xlsx"
    psbp_irrs = {}
    if irr_file.exists():
        wb = openpyxl.load_workbook(str(irr_file), data_only=True)
        region_tab_map = {
            "NE": "PSBP NE Info",
            "HLR": "PSBP HLR Info",
            "NW": "PSBP NW Info",
            "YORKS": "PSBP Yorks Info",
            "MIDLANDS": "PSBP Midlands Info",
        }
        for region, tab_name in region_tab_map.items():
            # Try exact match, then fuzzy
            sheet = None
            for sn in wb.sheetnames:
                if sn.strip().lower() == tab_name.strip().lower():
                    sheet = wb[sn]
                    break
            if sheet is None:
                for sn in wb.sheetnames:
                    if region.lower() in sn.lower() and "info" in sn.lower():
                        sheet = wb[sn]
                        break
            if sheet is not None:
                val = extract_irr_from_info_sheet(sheet)
                if val is not None:
                    psbp_irrs[region] = val
        wb.close()
    else:
        checks.append({"name": "irr_file_exists", "passed": False,
                       "detail": f"File not found: {irr_file}"})

    # --- Parse 2019 PFI register ---
    reg_file = ref_dir / "Current-PFI-PF2-projects-as-at-31-March-2019-1.xlsx"
    region_counts = {"NE": 0, "HLR": 0, "NW": 0, "YORKS": 0, "MIDLANDS": 0}
    if reg_file.exists():
        wb2 = openpyxl.load_workbook(str(reg_file), data_only=True)
        ws2 = wb2.active
        # Find Region column (should be column F = 6, but verify from header)
        region_col = 6
        for col in range(1, ws2.max_column + 1):
            h = str(ws2.cell(row=1, column=col).value or "").strip().lower()
            if h == "region":
                region_col = col
                break
        for row in range(2, ws2.max_row + 1):
            raw_region = ws2.cell(row=row, column=region_col).value
            if raw_region is None:
                continue
            canon = normalize_region(str(raw_region))
            if canon in region_counts:
                region_counts[canon] += 1
        wb2.close()
    else:
        checks.append({"name": "register_file_exists", "passed": False,
                       "detail": f"File not found: {reg_file}"})

    # --- Determine top-2 regions by 2019 PFI count ---
    sorted_regions = sorted(region_counts.items(), key=lambda x: (-x[1], x[0]))
    top2_regions = [sorted_regions[0][0], sorted_regions[1][0]]
    top2_set = set(top2_regions)

    # --- Query ERP for capital sum ---
    db_path = env_dir / "erp.sqlite"
    capital_sum = 0.0
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        cur = conn.cursor()
        # Map PSBP keys to ERP region strings
        erp_region_map = {
            "NE": "North East",
            "HLR": "Humber & Lincolnshire",
            "NW": "North West",
            "YORKS": "Yorkshire",
            "MIDLANDS": "Midlands",
        }
        for r in top2_regions:
            erp_region = erp_region_map.get(r, r)
            cur.execute(
                "SELECT COALESCE(SUM(capital_value_gbp), 0) FROM accounts "
                "WHERE region = ? AND status = 'active'",
                (erp_region,),
            )
            row = cur.fetchone()
            if row:
                capital_sum += row[0]
        conn.close()

    # --- Load world_state.json for Gmail check ---
    ws_path = env_dir / "world_state.json"
    with open(ws_path, "r") as f:
        ws = json.load(f)

    gmail_msgs = ws.get("gmail", {}).get("messages", [])
    # Original messages: G001-G004, plus G005 (trigger from patch)
    original_ids = {"G001", "G002", "G003", "G004", "G005"}
    new_msgs = [m for m in gmail_msgs if m.get("id") not in original_ids]

    # Find reply in thread T001
    reply_msgs = [m for m in new_msgs if m.get("thread_id") == "T001"]

    # === CHECK 1: Reply message exists in thread T001 ===
    check1_passed = len(reply_msgs) >= 1
    checks.append({
        "name": "gmail_reply_in_thread_t001",
        "passed": check1_passed,
        "detail": f"Found {len(reply_msgs)} new message(s) in thread T001"
    })

    # === CHECK 2: IRR values present in reply ===
    check2_passed = False
    check2_detail = "No reply message found"
    if reply_msgs:
        body = (reply_msgs[0].get("body_plain") or "") + " " + (reply_msgs[0].get("subject") or "")
        body_lower = body.lower()
        irr_found = 0
        for region, irr_val in psbp_irrs.items():
            # Check for the IRR value as percentage (e.g., "12.4%" or "0.124" or "12.4")
            pct_str = f"{irr_val * 100:.1f}"
            pct_str2 = f"{irr_val * 100:.2f}"
            raw_str = f"{irr_val:.4f}"
            region_lower = region.lower()
            if (pct_str in body or pct_str2 in body or raw_str in body):
                # Also verify the region is mentioned
                if region_lower in body_lower or region[:2].lower() in body_lower:
                    irr_found += 1
        check2_passed = irr_found >= 4  # At least 4 of 5 IRRs present
        check2_detail = f"Found {irr_found}/5 PSBP IRR values in reply"

    checks.append({
        "name": "irr_values_in_reply",
        "passed": check2_passed,
        "detail": check2_detail
    })

    # === CHECK 3: Top-2 regions and capital sum in reply ===
    check3_passed = False
    check3_detail = "No reply message found"
    if reply_msgs:
        body = (reply_msgs[0].get("body_plain") or "") + " " + (reply_msgs[0].get("subject") or "")
        body_lower = body.lower()
        # Check both top-2 region names are mentioned
        region_names = {
            "NE": ["north east", "ne "],
            "HLR": ["humber", "lincolnshire", "hlr"],
            "NW": ["north west", "nw "],
            "YORKS": ["yorkshire", "yorks"],
            "MIDLANDS": ["midlands"],
        }
        regions_mentioned = 0
        for r in top2_regions:
            for name_variant in region_names.get(r, [r.lower()]):
                if name_variant in body_lower:
                    regions_mentioned += 1
                    break
        # Check capital sum is present (within 1% tolerance)
        sum_str = f"{capital_sum:,.0f}"
        sum_str2 = f"{capital_sum:.0f}"
        sum_str3 = f"{capital_sum / 1000000:.1f}"  # in millions
        sum_str4 = f"\u00a3{capital_sum:,.0f}"
        sum_str5 = f"\u00a3{capital_sum / 1000000:.1f}m"
        sum_found = any(s in body for s in [sum_str, sum_str2, sum_str3, sum_str4, sum_str5])
        # Also try without comma
        sum_str6 = f"{int(capital_sum)}"
        if sum_str6 in body:
            sum_found = True
        check3_passed = regions_mentioned == 2 and sum_found
        check3_detail = f"Top-2 regions mentioned: {regions_mentioned}/2, capital sum found: {sum_found} (expected: {capital_sum:,.0f})"

    checks.append({
        "name": "top2_regions_and_capital_sum",
        "passed": check3_passed,
        "detail": check3_detail
    })

    # === CHECK 4: Scotland NOT included in capital sum (negative check) ===
    # This check only passes AFTER the solver has written a reply that correctly excludes Scotland.
    # On the initial (unsolved) state with no reply, this check must FAIL.
    check4_passed = False
    check4_detail = "No reply found - cannot verify Scotland exclusion"
    if reply_msgs:
        check4_passed = True  # Assume passed unless evidence of inclusion found
        body = (reply_msgs[0].get("body_plain") or "") + " " + (reply_msgs[0].get("subject") or "")
        body_lower = body.lower()
        # Scotland should NOT be listed as a top-2 region or included in the sum
        if "scotland" in body_lower:
            # It might be mentioned in a "not included" context, which is fine
            # But if it's listed alongside the top-2 as a region with capital, that's wrong
            scotland_idx = body_lower.find("scotland")
            scotland_context = body_lower[max(0, scotland_idx - 50): scotland_idx + 50]
            if "capital" in scotland_context or "gbp" in scotland_context or "\u00a3" in scotland_context:
                check4_passed = False
                check4_detail = "Scotland appears to be included in capital exposure analysis"
            # Also check if the sum includes Scotland's 6M
            scotland_capital = 6000000.0
            wrong_sum = capital_sum + scotland_capital
            wrong_str = f"{wrong_sum:,.0f}"
            wrong_str2 = f"{int(wrong_sum)}"
            if wrong_str in body or wrong_str2 in body:
                check4_passed = False
                check4_detail = f"Capital sum appears to include Scotland ({wrong_sum:,.0f} found)"
        if check4_passed:
            check4_detail = "Scotland correctly excluded from analysis"

    checks.append({
        "name": "scotland_excluded_from_analysis",
        "passed": check4_passed,
        "detail": check4_detail
    })

    # === CHECK 5: No duplicate replies (at most 1 new message in T001) ===
    # This is an invariant: there should never be MORE than 1 reply in T001.
    # On the initial state (0 messages), this passes trivially.
    # After solving (1 message), this passes.
    # If the solver accidentally sends 2+ replies, this fails.
    check5_passed = len(reply_msgs) <= 1
    checks.append({
        "name": "single_reply_no_duplicates",
        "passed": check5_passed,
        "detail": f"Found {len(reply_msgs)} new message(s) in T001 (expected at most 1)"
    })

    # === CHECK 6: ERP audit_log unchanged (no new entries beyond original 10) ===
    check6_passed = True
    check6_detail = "audit_log unchanged"
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM audit_log")
        log_count = cur.fetchone()[0]
        conn.close()
        # Original had 10 entries
        if log_count > 10:
            check6_passed = False
            check6_detail = f"audit_log has {log_count} entries (expected 10)"
        else:
            check6_detail = f"audit_log has {log_count} entries (unchanged)"
    checks.append({
        "name": "erp_audit_log_unchanged",
        "passed": check6_passed,
        "detail": check6_detail
    })

    # --- Final result ---
    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = passed_count / total_count if total_count > 0 else 0.0

    result = {
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": round(partial_credit, 4),
        "checks": checks,
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
