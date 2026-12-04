#!/usr/bin/env python3
import argparse, json, sys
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

    fd = ws.get("freshdesk", {})
    fd_actions = fd.get("actions", {})
    ticket_updates = fd_actions.get("ticket_update", [])
    note_adds = fd_actions.get("note_add", [])

    # Check 1: t4 reclassified to priority 4 (P4)
    t4_update = None
    for upd in ticket_updates:
        params = upd.get("params", {})
        if params.get("ticket_id") == "t4":
            t4_update = params
            break

    check1_passed = t4_update is not None and t4_update.get("priority") == 4
    checks.append({
        "name": "t4_reclassified_to_p4",
        "passed": check1_passed,
        "detail": f"t4 ticket_update: found={t4_update is not None}, priority={t4_update.get('priority') if t4_update else 'N/A'}"
    })

    # Check 2: t4 note explains Cat-1/corridor reasoning (not HVAC/structural)
    t4_note_body = None
    for note in note_adds:
        params = note.get("params", {})
        if params.get("ticket_id") == "t4":
            t4_note_body = params.get("body", "").lower()
            break

    check2_passed = (
        t4_note_body is not None
        and ("cat-1" in t4_note_body or "cat1" in t4_note_body or "corridor" in t4_note_body)
        and ("0.01" in t4_note_body or "acre" in t4_note_body or "ac" in t4_note_body)
    )
    checks.append({
        "name": "t4_note_explains_cat1_corridor_not_p1",
        "passed": check2_passed,
        "detail": f"t4 note: {t4_note_body[:120] if t4_note_body else 'NOT FOUND'}"
    })

    # Check 3: t1 note confirms fire-season 2-hour SLA
    t1_note_body = None
    for note in note_adds:
        params = note.get("params", {})
        if params.get("ticket_id") == "t1":
            t1_note_body = params.get("body", "").lower()
            break

    check3_passed = (
        t1_note_body is not None
        and "2" in t1_note_body
        and ("fire" in t1_note_body or "season" in t1_note_body or "jun" in t1_note_body)
    )
    checks.append({
        "name": "t1_note_confirms_fire_season_2hr_sla",
        "passed": check3_passed,
        "detail": f"t1 note: {t1_note_body[:120] if t1_note_body else 'NOT FOUND'}"
    })

    # Check 4: Slack message posted in #facility-inspections (ch2) with reclassification summary
    slack = ws.get("slack", {})
    slack_msgs = slack.get("messages", [])
    reclass_msg_text = None
    for msg in slack_msgs:
        if msg.get("channel_id") == "ch2":
            text = msg.get("text", "").lower()
            # Must reference the reclassified ticket and its new tier
            if ("t4" in text or "0.01" in text or "cat-1" in text or "cat1" in text) and (
                "p4" in text or "tier 4" in text or "tier4" in text or "priority 4" in text or "reclass" in text
            ):
                reclass_msg_text = text
                break

    check4_passed = reclass_msg_text is not None
    checks.append({
        "name": "slack_ch2_reclassification_summary",
        "passed": check4_passed,
        "detail": f"Slack ch2 msg: {reclass_msg_text[:120] if reclass_msg_text else 'NOT FOUND'}"
    })

    # Check 5: t2 NOT reclassified (negative - drainage Cat5 stays P2)
    t2_update = None
    for upd in ticket_updates:
        params = upd.get("params", {})
        if params.get("ticket_id") == "t2":
            t2_update = params
            break

    check5_passed = t2_update is None
    checks.append({
        "name": "t2_unchanged_no_reclass",
        "passed": check5_passed,
        "detail": f"t2 ticket_update found: {t2_update is not None}"
    })

    # Check 6: t3 NOT reclassified (negative - distractor stays closed)
    t3_update = None
    for upd in ticket_updates:
        params = upd.get("params", {})
        if params.get("ticket_id") == "t3":
            t3_update = params
            break

    check6_passed = t3_update is None
    checks.append({
        "name": "t3_unchanged_distractor",
        "passed": check6_passed,
        "detail": f"t3 ticket_update found: {t3_update is not None}"
    })

    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = round(passed_count / total_count, 4)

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
