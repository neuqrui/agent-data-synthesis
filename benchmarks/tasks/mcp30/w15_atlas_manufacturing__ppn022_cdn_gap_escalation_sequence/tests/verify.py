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
    ws = json.loads(ws_path.read_text())

    checks = []

    # --- Check 1: Slack L1 message in c_proc with correct content ---
    slack_msgs = ws.get("slack", {}).get("messages", [])
    l1_found = False
    for msg in slack_msgs:
        if msg.get("channel_id") == "c_proc":
            text = msg.get("text", "")
            if "[ESCALATION L1]" in text and "Project Titan" in text and "885" in text and "500t" in text:
                l1_found = True
                break

    checks.append({
        "name": "slack_l1_correct_channel_and_content",
        "passed": l1_found,
        "detail": "Slack L1 message found in #procurement-compliance with Project Titan, 885t, 500t threshold" if l1_found else "No valid L1 escalation message in #procurement-compliance with required fields"
    })

    # --- Check 2: Gmail L2 draft with correct recipient, label, subject ---
    drafts = ws.get("gmail", {}).get("drafts", [])
    l2_found = False
    for draft in drafts:
        msg = draft.get("message", draft)
        # Collect all possible "to" representations
        to_str = ""
        to_list = msg.get("to", []) or []
        if isinstance(to_list, list):
            to_str = " ".join(str(t) for t in to_list)
        to_recips = msg.get("toRecipients", []) or []
        if to_recips:
            to_str += " " + json.dumps(to_recips)

        # Collect labels
        labels = msg.get("labelIds", []) or msg.get("label_ids", []) or []
        label_str = " ".join(str(l) for l in labels) if isinstance(labels, list) else str(labels)

        # Subject
        subject = msg.get("subject", "") or ""

        if "david.okafor@atlaspm.com" in to_str and "lbl_proc" in label_str and "[ESCALATION L2]" in subject and "Project Titan" in subject:
            l2_found = True
            break

    checks.append({
        "name": "gmail_l2_correct_recipient_label_subject",
        "passed": l2_found,
        "detail": "Gmail L2 draft to david.okafor@atlaspm.com with PROCUREMENT label and [ESCALATION L2] subject" if l2_found else "No valid L2 Gmail draft with correct recipient, PROCUREMENT label, and subject"
    })

    # --- Check 3: Gmail L2 body has substance (PPN 022 + tonnage) ---
    l2_body_ok = False
    for draft in drafts:
        msg = draft.get("message", draft)
        to_str = ""
        to_list = msg.get("to", []) or []
        if isinstance(to_list, list):
            to_str = " ".join(str(t) for t in to_list)
        to_recips = msg.get("toRecipients", []) or []
        if to_recips:
            to_str += " " + json.dumps(to_recips)

        if "david.okafor@atlaspm.com" in to_str:
            body = msg.get("body", "") or msg.get("body_plain", "") or ""
            if "PPN 022" in body and "885" in body:
                l2_body_ok = True
                break

    checks.append({
        "name": "gmail_l2_body_substance",
        "passed": l2_body_ok,
        "detail": "Gmail L2 body contains PPN 022 reference and 885 tonnage figure" if l2_body_ok else "Gmail L2 body missing PPN 022 citation or 885 tonnage"
    })

    # --- Check 4: No escalation message in #general (distractor channel) ---
    gen_escalation = False
    for msg in slack_msgs:
        if msg.get("channel_id") == "c_gen":
            text = msg.get("text", "")
            if "[ESCALATION" in text:
                gen_escalation = True
                break

    checks.append({
        "name": "no_escalation_in_general_channel",
        "passed": not gen_escalation,
        "detail": "No escalation message in #general (correct channel is #procurement-compliance)" if not gen_escalation else "FAIL: Escalation message posted in #general instead of #procurement-compliance"
    })

    # --- Check 5: No draft uses the distractor 'compliance-escalation' label ---
    distractor_label_used = False
    for draft in drafts:
        msg = draft.get("message", draft)
        labels = msg.get("labelIds", []) or msg.get("label_ids", []) or []
        label_str = " ".join(str(l) for l in labels) if isinstance(labels, list) else str(labels)
        if "lbl_esc_distractor" in label_str or "compliance-escalation" in label_str:
            distractor_label_used = True
            break

    checks.append({
        "name": "no_distractor_label_used",
        "passed": not distractor_label_used,
        "detail": "No draft uses the distractor 'compliance-escalation' label (correct label is PROCUREMENT)" if not distractor_label_used else "FAIL: Draft uses distractor 'compliance-escalation' label instead of PROCUREMENT"
    })

    # --- Compute results ---
    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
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
