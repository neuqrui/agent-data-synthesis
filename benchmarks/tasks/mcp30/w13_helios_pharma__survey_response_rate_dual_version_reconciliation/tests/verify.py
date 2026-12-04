#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, required=True)
    parser.add_argument("--env-dir", type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    checks = []

    # Load world state
    ws_path = env_dir / "world_state.json"
    ws = json.loads(ws_path.read_text())

    # --- Check 1: wiki_kb reconciliation doc exists and uses LOWER WMCA OOW rate (71, not 77) ---
    recon_doc_path = env_dir / "wiki_kb" / "survey_reconciliation_1035.md"
    recon_content = ""
    if recon_doc_path.exists():
        recon_content = recon_doc_path.read_text()

    if recon_content:
        lc = recon_content.lower()
        # WMCA OOW must be 71 (the lower rate per 5pp rule), NOT 77
        # Look for 71 in proximity to wmca
        wmca_71 = bool(re.search(r"wmca.*?71|71.*?wmca", lc, re.DOTALL))
        # Must NOT present 77 as the authoritative/final rate for WMCA
        # (77 may appear as the "other version" but 71 must be the one marked as used/authoritative)
        wmca_77_as_final = bool(re.search(r"wmca.*?77.*?(final|authoritative|used|data.lock|lock)", lc, re.DOTALL))
        check1_passed = wmca_71 and not wmca_77_as_final
        checks.append({
            "name": "wmca_oow_lower_rate_71",
            "passed": check1_passed,
            "detail": f"WMCA+71 found: {wmca_71}, 77 marked as final: {wmca_77_as_final}"
        })
    else:
        checks.append({
            "name": "wmca_oow_lower_rate_71",
            "passed": False,
            "detail": "survey_reconciliation_1035.md not found in wiki_kb"
        })

    # --- Check 2: All three trial group response rates present (78, 72, 71) ---
    if recon_content:
        lc = recon_content.lower()
        has_78 = "78" in lc
        has_72 = "72" in lc
        has_71 = "71" in lc
        has_scr_iw = "scr iw" in lc or "scr_iw" in lc or "scr-iw" in lc
        has_scr_oow = "scr oow" in lc or "scr_oow" in lc or "scr-oow" in lc
        has_wmca = "wmca" in lc
        check2_passed = has_78 and has_72 and has_71 and has_scr_iw and has_scr_oow and has_wmca
        checks.append({
            "name": "all_three_groups_rates",
            "passed": check2_passed,
            "detail": f"78:{has_78} 72:{has_72} 71:{has_71} SCR_IW:{has_scr_iw} SCR_OOW:{has_scr_oow} WMCA:{has_wmca}"
        })
    else:
        checks.append({
            "name": "all_three_groups_rates",
            "passed": False,
            "detail": "Doc not found"
        })

    # --- Check 3: Drive file created in fld-trial-data with reconciliation content ---
    drive_files = ws.get("google_drive", {}).get("files", [])
    # Look for a NEW file (not the original f-001, f-003, or the distractor f-007) in fld-trial-data
    original_ids = {"f-001", "f-003", "f-007"}
    new_trial_files = [
        f for f in drive_files
        if f.get("folder_id") == "fld-trial-data" and f.get("id") not in original_ids
    ]
    # Check if any new file has reconciliation-related name or description
    recon_drive_file = None
    for f in new_trial_files:
        name_lc = f.get("name", "").lower()
        desc_lc = f.get("description", "").lower()
        if any(kw in name_lc for kw in ["recon", "data_lock", "survey_recon"]) or \
           any(kw in desc_lc for kw in ["reconcil", "data lock", "authoritative"]):
            recon_drive_file = f
            break

    check3_passed = recon_drive_file is not None
    checks.append({
        "name": "drive_recon_file_created",
        "passed": check3_passed,
        "detail": f"New reconciliation file in fld-trial-data: {recon_drive_file['name'] if recon_drive_file else 'NOT FOUND'}"
    })

    # --- Check 4: Distractor file (f-007) is UNTOUCHED ---
    distractor = next((f for f in drive_files if f.get("id") == "f-007"), None)
    if distractor:
        size_ok = distractor.get("size") == 34521
        desc_ok = "PRELIMINARY" in distractor.get("description", "").upper()
        name_ok = distractor.get("name") == "Interim_Survey_Extract_Sep2024.xlsx"
        check4_passed = size_ok and desc_ok and name_ok
        checks.append({
            "name": "distractor_file_untouched",
            "passed": check4_passed,
            "detail": f"size={distractor.get('size')} (expect 34521), PRELIMINARY in desc: {desc_ok}, name ok: {name_ok}"
        })
    else:
        checks.append({
            "name": "distractor_file_untouched",
            "passed": False,
            "detail": "Distractor f-007 missing from world_state (patch may not have run)"
        })

    # --- Check 5: 5pp threshold rule explicitly referenced in reconciliation ---
    if recon_content:
        lc = recon_content.lower()
        # Must mention the 5 percentage point threshold and the "lower" rate rule
        mentions_5pp = bool(re.search(r"5\s*(percentage\s*points?|pp\b)", lc))
        mentions_lower = "lower" in lc
        mentions_discrepancy = "discrepan" in lc or "differ" in lc
        check5_passed = mentions_5pp and mentions_lower and mentions_discrepancy
        checks.append({
            "name": "protocol_5pp_rule_cited",
            "passed": check5_passed,
            "detail": f"5pp mentioned: {mentions_5pp}, 'lower': {mentions_lower}, discrepancy: {mentions_discrepancy}"
        })
    else:
        checks.append({
            "name": "protocol_5pp_rule_cited",
            "passed": False,
            "detail": "Doc not found"
        })

    # --- Check 6: Slack message posted in trial-ops (C001) flagging the discrepancy ---
    slack_msgs = ws.get("slack", {}).get("messages", [])
    # Look for a NEW message in C001 that mentions the discrepancy/reconciliation
    # Original messages in C001: sm-001, sm-002, sm-003, sm-007 (patch)
    original_c001_ids = {"sm-001", "sm-002", "sm-003", "sm-007"}
    new_c001_msgs = [
        m for m in slack_msgs
        if m.get("channel_id") == "C001" and m.get("id") not in original_c001_ids
    ]
    flag_msg = None
    for m in new_c001_msgs:
        text_lc = m.get("text", "").lower()
        if any(kw in text_lc for kw in ["wmca", "discrepan", "reconcil", "response rate", "5pp", "5 percentage"]):
            flag_msg = m
            break

    check6_passed = flag_msg is not None
    checks.append({
        "name": "slack_flag_posted",
        "passed": check6_passed,
        "detail": f"New C001 message flagging discrepancy: {flag_msg['id'] if flag_msg else 'NOT FOUND'}"
    })

    # --- Compute final results ---
    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = round(passed_count / total_count, 4) if total_count > 0 else 0.0

    print(json.dumps({
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": partial_credit,
        "checks": checks
    }))


if __name__ == "__main__":
    main()
