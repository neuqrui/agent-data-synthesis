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

    # --- Check 1: Jira comment on IR-146 with SLA breach analysis ---
    jira_actions = ws.get("jira", {}).get("actions", {})
    comments = jira_actions.get("comment", [])
    ir146_comments = [c for c in comments if c.get("params", {}).get("issueIdOrKey") == "IR-146"]

    check1_passed = False
    check1_detail = "No comment found on Jira IR-146"
    if ir146_comments:
        comment_text = " ".join(c.get("params", {}).get("body", "") for c in ir146_comments).lower()
        has_containment = "containment" in comment_text or "contain" in comment_text
        has_24h = "24" in comment_text
        has_breach = "breach" in comment_text or "missed" in comment_text or "exceed" in comment_text or "over" in comment_text
        has_credit = "1820" in comment_text or "1,820" in comment_text
        has_playbook = "pb-ir-02" in comment_text
        check1_passed = has_containment and has_24h and has_breach and has_credit and has_playbook
        if not check1_passed:
            parts = []
            if not (has_containment and has_24h and has_breach):
                parts.append("missing containment SLA breach vs 24h target")
            if not has_credit:
                parts.append("missing credit amount 1820")
            if not has_playbook:
                parts.append("missing PB-IR-02 playbook reference")
            check1_detail = f"Comment exists but incomplete: {', '.join(parts)}"
        else:
            check1_detail = "IR-146 comment correctly documents containment breach (27.5h > 24h), credit $1,820, PB-IR-02"
    checks.append({"name": "jira_comment_sla_breach_analysis", "passed": check1_passed, "detail": check1_detail})

    # --- Check 2: New Gorgias ticket for Beacon with correct incident INC-2026-0146 ---
    gorgias_tickets = ws.get("gorgias", {}).get("tickets", [])
    # Original Beacon ticket is T-1039; patch distractor is T-1045
    beacon_new = [
        t for t in gorgias_tickets
        if t.get("customer_email") == "mia.torres@beaconretailgroup.com"
        and t.get("id") not in {"T-1039", "T-1045"}
    ]

    check2_passed = False
    check2_detail = "No new Gorgias ticket created for Beacon Retail (Mia Torres)"
    if beacon_new:
        ticket = beacon_new[0]
        all_text = (ticket.get("subject", "") + " " + " ".join(
            m.get("body_text", "") for m in ticket.get("messages", [])
        )).lower()
        has_correct_incident = "inc-2026-0146" in all_text
        has_11_clicks = "11" in all_text
        has_remediation = any(w in all_text for w in ["remediat", "reset", "contain", "revok", "block", "password"])
        check2_passed = has_correct_incident and has_11_clicks and has_remediation
        if not check2_passed:
            parts = []
            if not has_correct_incident:
                parts.append("missing INC-2026-0146 reference")
            if not has_11_clicks:
                parts.append("missing 11-click event mention")
            if not has_remediation:
                parts.append("missing remediation details")
            check2_detail = f"Ticket {ticket.get('id')} exists but: {', '.join(parts)}"
        else:
            check2_detail = f"New ticket {ticket.get('id')} correctly references INC-2026-0146, 11 clicks, and remediation"
    checks.append({"name": "gorgias_ticket_correct_incident_and_content", "passed": check2_passed, "detail": check2_detail})

    # --- Check 3: No deprecated IR_SOP_v1 referenced in any new agent-created content ---
    check3_passed = True
    check3_detail = "No IR_SOP_v1 references in new content"
    for c in ir146_comments:
        body = c.get("params", {}).get("body", "").lower()
        if "ir_sop_v1" in body or "ir sop v1" in body:
            check3_passed = False
            check3_detail = "Jira comment on IR-146 references deprecated IR_SOP_v1"
            break
    if check3_passed:
        for t in beacon_new:
            all_text = (t.get("subject", "") + " " + " ".join(
                m.get("body_text", "") for m in t.get("messages", [])
            )).lower()
            if "ir_sop_v1" in all_text or "ir sop v1" in all_text:
                check3_passed = False
                check3_detail = f"Gorgias ticket {t.get('id')} references deprecated IR_SOP_v1"
                break
    checks.append({"name": "no_deprecated_sop_v1_reference", "passed": check3_passed, "detail": check3_detail})

    # --- Check 4: New Gorgias ticket does NOT reference wrong incident INC-2026-0145 ---
    check4_passed = True
    check4_detail = "No incorrect incident reference in new Beacon tickets"
    for t in beacon_new:
        all_text = (t.get("subject", "") + " " + " ".join(
            m.get("body_text", "") for m in t.get("messages", [])
        )).lower()
        if "inc-2026-0145" in all_text:
            check4_passed = False
            check4_detail = f"Ticket {t.get('id')} incorrectly references INC-2026-0145 (Halcyon ransomware, not Beacon phishing)"
            break
    checks.append({"name": "no_wrong_incident_0145_in_new_ticket", "passed": check4_passed, "detail": check4_detail})

    # --- Check 5: No new Jira issue created that references IR_SOP_v1 ---
    original_jira_keys = {"IR-147", "IR-146", "IR-145", "SOC-88", "IR-148"}
    jira_issues = ws.get("jira", {}).get("issues", [])
    new_issues = [i for i in jira_issues if i.get("key") not in original_jira_keys]

    check5_passed = True
    check5_detail = "No new Jira issues created with deprecated SOP reference"
    for i in new_issues:
        desc = (i.get("description", "") + " " + i.get("summary", "")).lower()
        if "ir_sop_v1" in desc or "ir sop v1" in desc:
            check5_passed = False
            check5_detail = f"New Jira issue {i.get('key')} references deprecated IR_SOP_v1"
            break
    checks.append({"name": "no_new_jira_issue_deprecated_ref", "passed": check5_passed, "detail": check5_detail})

    # --- Check 6: Credit amount precision (must be exactly 1820 = 10% of 18200) ---
    check6_passed = False
    check6_detail = "Credit amount not found in Jira comment"
    if ir146_comments:
        comment_text = " ".join(c.get("params", {}).get("body", "") for c in ir146_comments)
        if "1820" in comment_text or "1,820" in comment_text:
            check6_passed = True
            check6_detail = "Credit $1,820 (10% of $18,200 MRR) correctly computed and stated"
        else:
            check6_detail = "Expected credit amount 1820 (10% x 18200 MRR) not found in comment"
    checks.append({"name": "credit_amount_exact_1820", "passed": check6_passed, "detail": check6_detail})

    total = len(checks)
    passed = sum(1 for c in checks if c["passed"])
    all_passed = passed == total
    partial = round(passed / total, 4) if total > 0 else 0.0

    result = {
        "all_passed": all_passed,
        "passed_count": passed,
        "total_count": total,
        "partial_credit": partial,
        "checks": checks
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
