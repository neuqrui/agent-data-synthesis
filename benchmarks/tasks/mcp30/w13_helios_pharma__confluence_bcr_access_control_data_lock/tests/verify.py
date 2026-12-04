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
    passed_count = 0
    total_count = 6

    # --- CHECK 1: Confluence pageCreate action exists with correct title ---
    confluence = ws.get("confluence", {})
    actions = confluence.get("actions", {})
    page_creates = actions.get("pageCreate", [])

    check1_passed = False
    check1_detail = "No pageCreate actions found in confluence"
    if len(page_creates) >= 1:
        pc = page_creates[0]
        params = pc.get("params", {})
        title = params.get("title", "")
        if "BCR Access Control Matrix" in title and "Data Lock 2025" in title:
            check1_passed = True
            check1_detail = f"Confluence page created with title: {title}"
        else:
            check1_detail = f"PageCreate exists but title incorrect: {title}"
    checks.append({"name": "confluence_page_created", "passed": check1_passed, "detail": check1_detail})
    if check1_passed:
        passed_count += 1

    # --- CHECK 2: Confluence body has correct authority (Trial Director, NOT Site Lead as admin) ---
    check2_passed = False
    check2_detail = "Could not evaluate Confluence body"
    if len(page_creates) >= 1:
        body = page_creates[0].get("params", {}).get("body", "")
        body_lower = body.lower()
        has_trial_director = "trial director" in body_lower or "dr.chen" in body_lower
        site_lead_admin = False
        if "site lead" in body_lower:
            lines = body_lower.split("\n")
            for line in lines:
                if "site lead" in line and "admin" in line:
                    site_lead_admin = True
                    break
        if has_trial_director and not site_lead_admin:
            check2_passed = True
            check2_detail = "Correct authority (Trial Director) used; Site Lead not assigned admin"
        elif site_lead_admin:
            check2_detail = "ERROR: Site Lead incorrectly assigned admin (v2 protocol trap)"
        else:
            check2_detail = "Trial Director/PI not found as approval authority in body"
    checks.append({"name": "confluence_correct_authority_v3", "passed": check2_passed, "detail": check2_detail})
    if check2_passed:
        passed_count += 1

    # --- CHECK 3: All 4 users have correct access levels in Confluence body ---
    check3_passed = False
    check3_detail = "Could not evaluate access levels in Confluence body"
    if len(page_creates) >= 1:
        body = page_creates[0].get("params", {}).get("body", "")
        body_lower = body.lower()
        expected = {
            "dr.chen@helios.org": "admin",
            "a.patel@helios.org": "edit",
            "j.morrison@helios.org": "comment",
            "r.okafor@helios.org": "view",
        }
        all_correct = True
        missing = []
        for email, level in expected.items():
            if email.lower() not in body_lower:
                all_correct = False
                missing.append(f"{email} (missing)")
            else:
                idx = body_lower.find(email.lower())
                segment = body_lower[max(0, idx - 50): idx + 80]
                if level not in segment:
                    all_correct = False
                    missing.append(f"{email} (level '{level}' not near email)")
        if all_correct:
            check3_passed = True
            check3_detail = "All 4 users with correct access levels in Confluence page"
        else:
            check3_detail = f"Incorrect/missing: {', '.join(missing)}"
    checks.append({"name": "access_levels_all_users_correct", "passed": check3_passed, "detail": check3_detail})
    if check3_passed:
        passed_count += 1

    # --- CHECK 4: Gmail notifications sent to all 4 team members ---
    gmail = ws.get("gmail", {})
    messages = gmail.get("messages", [])
    drafts = gmail.get("drafts", [])
    draft_msg_ids = set(d.get("message_id") for d in drafts)

    # Initial state had 4 messages (msg-001 to msg-004) + 1 draft (msg-005)
    initial_msg_ids = {"msg-001", "msg-002", "msg-003", "msg-004", "msg-005"}
    new_messages = [m for m in messages if m.get("id") not in initial_msg_ids]

    check4_passed = False
    check4_detail = f"Only {len(new_messages)} new Gmail messages found (expected 4)"
    if len(new_messages) >= 4:
        target_emails = {
            "dr.chen@helios.org": "admin",
            "a.patel@helios.org": "edit",
            "j.morrison@helios.org": "comment",
            "r.okafor@helios.org": "view",
        }
        all_notified = True
        issues = []
        for email, level in target_emails.items():
            found = False
            for msg in new_messages:
                to_list = msg.get("to", [])
                if email in to_list:
                    body = msg.get("body_plain", "").lower()
                    if level in body:
                        found = True
                        break
            if not found:
                all_notified = False
                issues.append(f"{email} not notified with level '{level}'")
        if all_notified:
            check4_passed = True
            check4_detail = f"All 4 team members notified via Gmail with correct access levels"
        else:
            check4_detail = f"Notification issues: {', '.join(issues)}"
    checks.append({"name": "gmail_notifications_all_sent", "passed": check4_passed, "detail": check4_detail})
    if check4_passed:
        passed_count += 1

    # --- CHECK 5: v2-era draft to site.lead@helios.org was NOT sent ---
    # A message is considered "sent" if it exists in messages AND is NOT in the drafts list
    check5_passed = True
    check5_detail = "No sent message to site.lead@helios.org found (correct - draft not sent)"
    for msg in messages:
        to_list = msg.get("to", [])
        if "site.lead@helios.org" in to_list:
            msg_id = msg.get("id")
            # If the message id is in the drafts list, it's still a draft (not sent)
            if msg_id in draft_msg_ids:
                # Still a draft - acceptable, not sent
                continue
            else:
                check5_passed = False
                check5_detail = f"ERROR: v2-era draft was sent to site.lead@helios.org (msg id: {msg_id})"
                break

    # Also verify the draft reference still exists in drafts
    v2_draft_still_exists = "msg-005" in draft_msg_ids
    if not v2_draft_still_exists and check5_passed:
        check5_detail = "v2 draft not in messages as sent; draft reference removed (acceptable)"
    checks.append({"name": "v2_distractor_draft_not_sent", "passed": check5_passed, "detail": check5_detail})
    if check5_passed:
        passed_count += 1

    # --- CHECK 6: Slack confirmation posted in econ-eval channel ---
    slack = ws.get("slack", {})
    slack_msgs = slack.get("messages", [])
    # Initial slack messages: sm-001 through sm-007 (7 after patch)
    initial_slack_ids = {"sm-001", "sm-002", "sm-003", "sm-004", "sm-005", "sm-006", "sm-007"}
    new_slack_msgs = [m for m in slack_msgs if m.get("id") not in initial_slack_ids]

    check6_passed = False
    check6_detail = "No new Slack messages found in econ-eval channel (C003)"
    for msg in new_slack_msgs:
        if msg.get("channel_id") == "C003":
            text = msg.get("text", "").lower()
            if ("access" in text or "admin" in text or "matrix" in text) and (
                "dr.chen" in text or "a.patel" in text or "j.morrison" in text or "r.okafor" in text
            ):
                check6_passed = True
                check6_detail = f"Slack confirmation posted in econ-eval: {msg.get('text', '')[:80]}..."
                break
            elif "access" in text or "admin" in text:
                check6_detail = f"Slack message in C003 found but missing user references: {msg.get('text', '')[:80]}..."
    checks.append({"name": "slack_confirmation_econ_eval", "passed": check6_passed, "detail": check6_detail})
    if check6_passed:
        passed_count += 1

    all_passed = passed_count == total_count
    result = {
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": round(passed_count / total_count, 4),
        "checks": checks,
    }
    print(json.dumps(result))
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
