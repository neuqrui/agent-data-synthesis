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
    state_path = env_dir / "world_state.json"
    state = json.loads(state_path.read_text())

    gmail = state.get("gmail", {})
    slack = state.get("slack", {})

    all_messages = gmail.get("messages", [])
    all_slack_msgs = slack.get("messages", [])

    # Initial message IDs (before agent acts)
    initial_gmail_ids = {"gm1", "gm2", "gm3", "gm4"}
    initial_slack_ids = {"m1", "m2", "m3", "m4", "m5", "m6"}

    new_gmail_msgs = [m for m in all_messages if m.get("id") not in initial_gmail_ids]
    new_slack_msgs = [m for m in all_slack_msgs if m.get("id") not in initial_slack_ids]

    checks = []

    # --- CHECK 1: At least 3 new Gmail messages sent ---
    check1_passed = len(new_gmail_msgs) >= 3
    checks.append({
        "name": "three_new_gmail_messages",
        "passed": check1_passed,
        "detail": f"Found {len(new_gmail_msgs)} new Gmail messages (expected >= 3)"
    })

    # --- CHECK 2: HMT message has exactly 3 correct attachments ---
    hmt_msg = None
    for m in new_gmail_msgs:
        to_list = m.get("to", [])
        if any("psf-distribution@hmt.gov.uk" in addr for addr in to_list):
            hmt_msg = m
            break

    check2_passed = False
    if hmt_msg:
        att_ids = set(hmt_msg.get("attachment_ids", []))
        expected_hmt_atts = {"att_psf_oct", "att_psa_xlsx", "att_bs_xlsx"}
        check2_passed = att_ids == expected_hmt_atts
        checks.append({
            "name": "hmt_message_three_attachments",
            "passed": check2_passed,
            "detail": f"HMT message attachments: {sorted(att_ids)} (expected: {sorted(expected_hmt_atts)})"
        })
    else:
        checks.append({
            "name": "hmt_message_three_attachments",
            "passed": False,
            "detail": "No Gmail message found addressed to psf-distribution@hmt.gov.uk"
        })

    # --- CHECK 3: PAC message has exactly 2 attachments (PDF + Appendix A, NOT balance sheet) ---
    pac_msg = None
    for m in new_gmail_msgs:
        to_list = m.get("to", [])
        if any("pac.secretariat@parliament.uk" in addr for addr in to_list):
            pac_msg = m
            break

    check3_passed = False
    if pac_msg:
        att_ids = set(pac_msg.get("attachment_ids", []))
        expected_pac_atts = {"att_psf_oct", "att_psa_xlsx"}
        check3_passed = att_ids == expected_pac_atts
        checks.append({
            "name": "pac_message_two_attachments_no_balance_sheet",
            "passed": check3_passed,
            "detail": f"PAC message attachments: {sorted(att_ids)} (expected: {sorted(expected_pac_atts)}, must NOT include att_bs_xlsx)"
        })
    else:
        checks.append({
            "name": "pac_message_two_attachments_no_balance_sheet",
            "passed": False,
            "detail": "No Gmail message found addressed to pac.secretariat@parliament.uk"
        })

    # --- CHECK 4: Public message has 0 attachments and contains key figures ---
    public_msg = None
    for m in new_gmail_msgs:
        to_list = m.get("to", [])
        if any("psf.public@civicworks.gov.uk" in addr for addr in to_list):
            public_msg = m
            break

    check4_passed = False
    if public_msg:
        att_ids = public_msg.get("attachment_ids", [])
        body = (public_msg.get("body_plain", "") or "").lower()
        has_no_atts = len(att_ids) == 0
        has_psnb = "17.0" in body
        has_psnd = "3,058.3" in body or "3058.3" in body
        has_pct = "95.8" in body
        check4_passed = has_no_atts and has_psnb and has_psnd and has_pct
        checks.append({
            "name": "public_message_text_only_with_figures",
            "passed": check4_passed,
            "detail": f"Public msg: attachments={att_ids}, has_psnb={has_psnb}, has_psnd={has_psnd}, has_pct_gdp={has_pct}"
        })
    else:
        checks.append({
            "name": "public_message_text_only_with_figures",
            "passed": False,
            "detail": "No Gmail message found addressed to psf.public@civicworks.gov.uk"
        })

    # --- CHECK 5: Slack distribution log in #psf-releases (channel c1) ---
    slack_log = None
    for m in new_slack_msgs:
        if m.get("channel_id") == "c1":
            slack_log = m
            break

    check5_passed = False
    if slack_log:
        text = (slack_log.get("text", "") or "").lower()
        mentions_hmt = "hmt" in text
        mentions_pac = "parliamentary" in text or "pac" in text
        mentions_public = "public" in text or "general" in text
        check5_passed = mentions_hmt and mentions_pac and mentions_public
        checks.append({
            "name": "slack_distribution_log_all_groups",
            "passed": check5_passed,
            "detail": f"Slack log in #psf-releases: mentions_hmt={mentions_hmt}, mentions_pac={mentions_pac}, mentions_public={mentions_public}"
        })
    else:
        checks.append({
            "name": "slack_distribution_log_all_groups",
            "passed": False,
            "detail": "No new Slack message found in channel c1 (#psf-releases)"
        })

    # --- CHECK 6: No new message references 'Treasury Select Committee' (negative trap check) ---
    treasury_refs = []
    for m in new_gmail_msgs:
        body = (m.get("body_plain", "") or "")
        to_list = " ".join(m.get("to", []))
        subject = m.get("subject", "")
        combined = (body + " " + to_list + " " + subject).lower()
        if "treasury select committee" in combined:
            treasury_refs.append(f"gmail:{m.get('id')}")
    for m in new_slack_msgs:
        text = (m.get("text", "") or "").lower()
        if "treasury select committee" in text:
            treasury_refs.append(f"slack:{m.get('id')}")

    check6_passed = len(treasury_refs) == 0
    checks.append({
        "name": "no_treasury_select_committee_reference",
        "passed": check6_passed,
        "detail": f"Treasury Select Committee references in new messages: {treasury_refs if treasury_refs else 'none (correct)'}"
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
        "partial_credit": partial_credit,
        "checks": checks
    }
    print(json.dumps(result))
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
