#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, required=True)
    parser.add_argument("--env-dir", type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / "world_state.json"
    ws = json.loads(ws_path.read_text())

    checks = []

    # --- CHECK 1: Jira add_comment action exists for WQM-104 with correct TDS threshold (45) and SOP-2026-001 reference ---
    jira_actions = ws.get("jira", {}).get("actions", {})
    add_comments = jira_actions.get("add_comment", [])
    
    wqm104_comments = [c for c in add_comments if c.get("params", {}).get("issueKey") == "WQM-104"]
    
    check1_passed = False
    check1_detail = "No add_comment action found for WQM-104"
    if wqm104_comments:
        comment_text = wqm104_comments[0].get("params", {}).get("comment", "")
        has_45 = "45" in comment_text
        has_sop_2026 = "SOP-2026-001" in comment_text or "sop-2026-001" in comment_text.lower()
        check1_passed = has_45 and has_sop_2026
        if not has_45:
            check1_detail = "Comment for WQM-104 missing correct TDS threshold '45'"
        elif not has_sop_2026:
            check1_detail = "Comment for WQM-104 missing reference to SOP-2026-001"
        else:
            check1_detail = "Jira comment on WQM-104 contains 45 mg/L and SOP-2026-001 reference"
    checks.append({"name": "jira_comment_correct_tds_and_sop", "passed": check1_passed, "detail": check1_detail})

    # --- CHECK 2: Jira comment includes cold-chain / chain-of-custody step from RUNBOOK_field_sampling ---
    check2_passed = False
    check2_detail = "No add_comment action found for WQM-104"
    if wqm104_comments:
        comment_text = wqm104_comments[0].get("params", {}).get("comment", "").lower()
        # Cold-chain indicators from RUNBOOK: "4c" or "4c for > 2h" or "24h" (Airtable logging) or "comp" (ValueQualifier)
        has_cold_chain = ("4c" in comment_text or "4 c" in comment_text or "cold" in comment_text or 
                          "24h" in comment_text or "24 h" in comment_text or "comp" in comment_text or
                          "chain" in comment_text or "integrity" in comment_text)
        check2_passed = has_cold_chain
        if not has_cold_chain:
            check2_detail = "Jira comment for WQM-104 missing cold-chain/chain-of-custody step (4C temp, 24h logging, or 'comp' qualifier)"
        else:
            check2_detail = "Jira comment includes cold-chain/chain-of-custody requirement"
    checks.append({"name": "jira_comment_cold_chain_step", "passed": check2_passed, "detail": check2_detail})

    # --- CHECK 3: Slack message posted in C002 (#lab-operations) with correct 45 mg/L correction ---
    slack_messages = ws.get("slack", {}).get("messages", [])
    # Find messages in C002 that are NOT the seeded M004 and NOT M003
    new_c002_msgs = [m for m in slack_messages 
                     if m.get("channel_id") == "C002" 
                     and m.get("id") not in ("M003", "M004")
                     and not m.get("is_deleted", False)]
    
    check3_passed = False
    check3_detail = "No new Slack message found in #lab-operations (C002)"
    if new_c002_msgs:
        msg_text = new_c002_msgs[0].get("text", "")
        has_45 = "45" in msg_text
        has_correction = ("correct" in msg_text.lower() or "update" in msg_text.lower() or 
                          "should be" in msg_text.lower() or "per sop" in msg_text.lower() or
                          "sop-2026" in msg_text.lower() or "revised" in msg_text.lower())
        check3_passed = has_45 and has_correction
        if not has_45:
            check3_detail = "Slack message in #lab-operations missing correct 45 mg/L threshold"
        elif not has_correction:
            check3_detail = "Slack message in #lab-operations does not clearly communicate the correction"
        else:
            check3_detail = "Slack correction posted in #lab-operations with 45 mg/L threshold"
    checks.append({"name": "slack_correction_lab_operations", "passed": check3_passed, "detail": check3_detail})

    # --- CHECK 4: Negative - No new Jira issue created (agent should comment, not create) ---
    create_issues = jira_actions.get("create_issue", [])
    # The base world already has one create_issue action (for DSP06). Check no NEW ones added.
    base_create_count = 1  # From the world digest: one create_issue for DSP06
    check4_passed = len(create_issues) <= base_create_count
    if not check4_passed:
        check4_detail = f"Found {len(create_issues)} create_issue actions (expected max {base_create_count}); agent should have commented on existing WQM-104, not created a new issue"
    else:
        check4_detail = "No new Jira issues created (correct: used add_comment on existing WQM-104)"
    checks.append({"name": "no_new_jira_issue_created", "passed": check4_passed, "detail": check4_detail})

    # --- CHECK 5: Negative - Original Jira issues (WQM-101, WQM-102, WQM-103, LAB-201) remain in issues list unchanged ---
    jira_issues = ws.get("jira", {}).get("issues", [])
    original_keys = {"WQM-101", "WQM-102", "WQM-103", "LAB-201"}
    found_originals = {i["key"]: i for i in jira_issues if i["key"] in original_keys}
    
    check5_passed = len(found_originals) == 4
    check5_detail = "All 4 original Jira issues present"
    if not check5_passed:
        missing = original_keys - set(found_originals.keys())
        check5_detail = f"Missing original Jira issues: {missing}"
    else:
        # Verify WQM-101 still has its original summary
        wqm101 = found_originals.get("WQM-101", {})
        if "TDS exceedance" not in wqm101.get("summary", ""):
            check5_passed = False
            check5_detail = "WQM-101 summary was modified"
    checks.append({"name": "original_jira_issues_untouched", "passed": check5_passed, "detail": check5_detail})

    # --- CHECK 6: Precision - Jira comment does NOT cite SOP-2024-001 as the current/active policy ---
    check6_passed = True
    check6_detail = "No Jira comment found (vacuously passes)"
    if wqm104_comments:
        comment_text = wqm104_comments[0].get("params", {}).get("comment", "")
        comment_lower = comment_text.lower()
        # The comment should NOT present SOP-2024-001 as the active authority
        # It's OK to mention it's deprecated, but not to cite it as the source of thresholds
        cites_2024_as_authority = ("per sop-2024-001" in comment_lower or 
                                    "sop-2024-001 states" in comment_lower or
                                    "sop-2024-001 requires" in comment_lower or
                                    "per sop-2024" in comment_lower)
        # Check that 40 mg/L is NOT presented as the correct threshold
        presents_40_as_correct = ("40 mg/l limit" in comment_lower or 
                                   "40 mg/l threshold" in comment_lower or
                                   "tds limit 40" in comment_lower or
                                   "tds = 40" in comment_lower)
        check6_passed = not cites_2024_as_authority and not presents_40_as_correct
        if cites_2024_as_authority:
            check6_detail = "Jira comment incorrectly cites SOP-2024-001 as active policy"
        elif presents_40_as_correct:
            check6_detail = "Jira comment presents 40 mg/L as the correct TDS threshold (should be 45)"
        else:
            check6_detail = "Jira comment does not cite deprecated SOP-2024-001 as authority"
    checks.append({"name": "no_deprecated_sop_as_authority", "passed": check6_passed, "detail": check6_detail})

    # --- Final output ---
    total = len(checks)
    passed = sum(1 for c in checks if c["passed"])
    all_passed = passed == total
    partial = passed / total if total > 0 else 0.0

    result = {
        "all_passed": all_passed,
        "passed_count": passed,
        "total_count": total,
        "partial_credit": round(partial, 4),
        "checks": checks
    }
    print(json.dumps(result))
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
