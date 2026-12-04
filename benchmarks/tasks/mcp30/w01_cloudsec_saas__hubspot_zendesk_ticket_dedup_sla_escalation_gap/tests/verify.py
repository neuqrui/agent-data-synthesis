#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, default=".")
    parser.add_argument("--env-dir", type=str, default=".")
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / "world_state.json"
    wiki_dir = env_dir / "wiki_kb"

    checks = []

    # Load world state
    try:
        with open(ws_path, "r") as f:
            ws = json.load(f)
    except Exception as e:
        print(json.dumps({
            "all_passed": False, "passed_count": 0, "total_count": 6,
            "partial_credit": 0.0,
            "checks": [{"name": "load_world_state", "passed": False, "detail": str(e)}]
        }))
        return

    # --- CHECK 1: Zendesk zt1 has tag "tier-1-retriage" ---
    zt1 = None
    for t in ws.get("zendesk", {}).get("tickets", []):
        if t.get("id") == "zt1":
            zt1 = t
            break

    check1_passed = False
    check1_detail = "zt1 not found in zendesk tickets"
    if zt1:
        tags = zt1.get("tags", [])
        if "tier-1-retriage" in tags:
            check1_passed = True
            check1_detail = "zt1 has tag 'tier-1-retriage'"
        else:
            check1_detail = f"zt1 tags are {tags}, missing 'tier-1-retriage'"
    checks.append({"name": "zendesk_zt1_tier1_retriage_tag", "passed": check1_passed, "detail": check1_detail})

    # --- CHECK 2: Zendesk zt1 has a comment mentioning "tier 1" and "mis-escalat" ---
    check2_passed = False
    check2_detail = "zt1 not found"
    if zt1:
        comments = zt1.get("comments", [])
        found_comment = False
        for c in comments:
            body = (c.get("body", "") or "").lower()
            if "tier 1" in body and "mis-escalat" in body:
                found_comment = True
                break
        if found_comment:
            check2_passed = True
            check2_detail = "zt1 has comment referencing Tier 1 mis-escalation"
        else:
            check2_detail = f"zt1 has {len(comments)} comments, none mention both 'tier 1' and 'mis-escalat'"
    checks.append({"name": "zendesk_zt1_misescalation_comment", "passed": check2_passed, "detail": check2_detail})

    # --- CHECK 3: HubSpot ht1 content updated to reference duplicate of zt1 ---
    ht1 = None
    for t in ws.get("hubspot", {}).get("tickets", []):
        if t.get("id") == "ht1":
            ht1 = t
            break

    check3_passed = False
    check3_detail = "ht1 not found in hubspot tickets"
    if ht1:
        content = (ht1.get("content", "") or "").lower()
        subject = (ht1.get("subject", "") or "").lower()
        combined = content + " " + subject
        if "duplicate" in combined and "zt1" in combined:
            check3_passed = True
            check3_detail = "ht1 marked as duplicate of zt1"
        else:
            check3_detail = f"ht1 content/subject does not reference 'duplicate' and 'zt1': {combined[:120]}"
    checks.append({"name": "hubspot_ht1_duplicate_of_zt1", "passed": check3_passed, "detail": check3_detail})

    # --- CHECK 4: Wiki KB dedup report exists with required content ---
    report_path = wiki_dir / "ticket_dedup_report.md"
    check4_passed = False
    check4_detail = f"Report file not found at {report_path}"
    if report_path.exists():
        try:
            report_content = report_path.read_text().lower()
            required_terms = ["zt1", "ht1", "zt2", "ht2", "tier 1", "mis-escalat"]
            missing = [t for t in required_terms if t not in report_content]
            if not missing:
                check4_passed = True
                check4_detail = "Dedup report contains all required references"
            else:
                check4_detail = f"Report missing terms: {missing}"
        except Exception as e:
            check4_detail = f"Error reading report: {e}"
    checks.append({"name": "wiki_dedup_report_complete", "passed": check4_passed, "detail": check4_detail})

    # --- CHECK 5: Gmail re-triage notification sent ---
    check5_passed = False
    check5_detail = "No re-triage email found"
    gmail_msgs = ws.get("gmail", {}).get("messages", [])
    for msg in gmail_msgs:
        to_list = msg.get("to", [])
        subject = (msg.get("subject", "") or "").lower()
        # Check if this is a NEW message (not one of the original gm1-gm4)
        msg_id = msg.get("id", "")
        if msg_id in ("gm1", "gm2", "gm3", "gm4"):
            continue
        if "security@northstarcloudsec.com" in to_list and "re-triage" in subject:
            check5_passed = True
            check5_detail = f"Re-triage email found (id={msg_id}, subject={msg.get('subject','')})"
            break
    if not check5_passed:
        # Also check if any message to security@ has re-triage in subject
        for msg in gmail_msgs:
            to_list = msg.get("to", [])
            subject = (msg.get("subject", "") or "").lower()
            if "security@northstarcloudsec.com" in to_list and "re-triage" in subject:
                check5_passed = True
                check5_detail = f"Re-triage email found (id={msg.get('id','')})"
                break
    checks.append({"name": "gmail_retriage_notification", "passed": check5_passed, "detail": check5_detail})

    # --- CHECK 6: No new Zendesk tickets created (count remains 2) ---
    zendesk_tickets = ws.get("zendesk", {}).get("tickets", [])
    check6_passed = len(zendesk_tickets) == 2
    check6_detail = f"Zendesk ticket count is {len(zendesk_tickets)} (expected 2)"
    checks.append({"name": "no_new_zendesk_tickets", "passed": check6_passed, "detail": check6_detail})

    # Compute results
    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = passed_count / total_count if total_count > 0 else 0.0

    result = {
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": round(partial_credit, 4),
        "checks": checks
    }

    print(json.dumps(result))


if __name__ == "__main__":
    main()
