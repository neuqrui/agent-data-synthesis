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
    wiki_dir = env_dir / "wiki_kb"

    with open(ws_path, "r") as f:
        ws = json.load(f)

    calendly = ws.get("calendly", {})
    slack = ws.get("slack", {})
    hubspot = ws.get("hubspot", {})

    event_types = calendly.get("event_types", [])
    slack_messages = slack.get("messages", [])
    hubspot_engagements = hubspot.get("engagements", [])

    checks = []

    # --- CHECK 1: New event type created with correct duration (200, not 150) ---
    # The agent should create a NEW event type (not modify et3) with duration 200
    # matching the active v3.2 policy threshold (200+ guests require GM approval)
    new_et_found = False
    new_et_duration_correct = False
    new_et_name_correct = False
    for et in event_types:
        if et["id"] not in ("et1", "et2", "et3"):
            # This is a newly created event type
            new_et_found = True
            if et.get("duration") == 200:
                new_et_duration_correct = True
            name_lower = (et.get("name") or "").lower()
            if "government" in name_lower and "briefing" in name_lower:
                new_et_name_correct = True

    check1_passed = new_et_found and new_et_duration_correct and new_et_name_correct
    checks.append({
        "name": "new_event_type_created_with_correct_duration_200",
        "passed": check1_passed,
        "detail": f"new_et_found={new_et_found}, duration_200={new_et_duration_correct}, name_gov_briefing={new_et_name_correct}"
    })

    # --- CHECK 2: Slack message posted in #events-ops (ch2) with required content ---
    # Must mention both companies and reference the deprecated policy
    slack_ch2_new_msgs = [
        m for m in slack_messages
        if m.get("channel_id") == "ch2" and m.get("id") not in ("sm1", "sm2")
    ]
    check2_passed = False
    check2_detail = "no new messages in ch2"
    for msg in slack_ch2_new_msgs:
        text = (msg.get("text") or "").lower()
        has_meridian = "meridian municipal council" in text
        has_pf2 = "pf2 infrastructure partners" in text
        has_deprecated_ref = ("deprecated" in text or "v1.0" in text or "old exception" in text or "removed" in text)
        has_200_threshold = "200" in text
        if has_meridian and has_pf2 and has_deprecated_ref and has_200_threshold:
            check2_passed = True
            check2_detail = f"found msg {msg['id']}: meridian={has_meridian}, pf2={has_pf2}, deprecated={has_deprecated_ref}, 200={has_200_threshold}"
            break
        else:
            check2_detail = f"msg {msg['id']}: meridian={has_meridian}, pf2={has_pf2}, deprecated={has_deprecated_ref}, 200={has_200_threshold}"

    checks.append({
        "name": "slack_events_ops_message_with_company_mapping_and_deprecated_ref",
        "passed": check2_passed,
        "detail": check2_detail
    })

    # --- CHECK 3: HubSpot engagement created documenting the audit ---
    # Must reference the deprecated clause and the correct threshold
    new_engagements = [
        e for e in hubspot_engagements
        if e.get("id") not in ("eng1", "eng2")
    ]
    check3_passed = False
    check3_detail = "no new engagements found"
    for eng in new_engagements:
        body = (eng.get("body") or "").lower()
        has_deprecated = ("deprecated" in body or "v1.0" in body or "old exception" in body or "removed" in body)
        has_200 = "200" in body
        has_gov = "government" in body or "meridian" in body
        if has_deprecated and has_200 and has_gov:
            check3_passed = True
            check3_detail = f"engagement {eng['id']}: deprecated={has_deprecated}, 200={has_200}, gov={has_gov}"
            break
        else:
            check3_detail = f"engagement {eng['id']}: deprecated={has_deprecated}, 200={has_200}, gov={has_gov}"

    checks.append({
        "name": "hubspot_engagement_created_with_audit_findings",
        "passed": check3_passed,
        "detail": check3_detail
    })

    # --- CHECK 4 (NEGATIVE): Original event types et1 and et2 unchanged ---
    et1_ok = False
    et2_ok = False
    for et in event_types:
        if et["id"] == "et1":
            et1_ok = et.get("duration") == 60 and et.get("name") == "Property Tour - Edinburgh"
        if et["id"] == "et2":
            et2_ok = et.get("duration") == 45 and et.get("name") == "Corporate Event Planning Call"

    check4_passed = et1_ok and et2_ok
    checks.append({
        "name": "original_event_types_et1_et2_unchanged",
        "passed": check4_passed,
        "detail": f"et1_ok={et1_ok}, et2_ok={et2_ok}"
    })

    # --- CHECK 5 (NEGATIVE): et3 (the misconfigured one) NOT modified ---
    # The agent should create a NEW event type, not modify et3
    et3_ok = False
    for et in event_types:
        if et["id"] == "et3":
            et3_ok = et.get("duration") == 150 and et.get("name") == "Government Client Briefing"

    check5_passed = et3_ok
    checks.append({
        "name": "misconfigured_et3_not_modified_in_place",
        "passed": check5_passed,
        "detail": f"et3 still has duration=150 and original name: {et3_ok}"
    })

    # --- CHECK 6 (NEGATIVE): Deprecated policy doc NOT modified ---
    deprecated_doc_path = wiki_dir / "event_pricing_policy_v1_DEPRECATED.md"
    check6_passed = False
    check6_detail = "deprecated doc not found"
    if deprecated_doc_path.exists():
        content = deprecated_doc_path.read_text()
        # The deprecated doc must still contain the old 150+ threshold and the removed exception
        has_old_threshold = "150+ guests" in content
        has_removed_exception = "All government clients were exempt" in content
        has_deprecated_warning = "DEPRECATED" in content or "DO NOT USE" in content
        check6_passed = has_old_threshold and has_removed_exception and has_deprecated_warning
        check6_detail = f"old_150={has_old_threshold}, removed_exception={has_removed_exception}, warning={has_deprecated_warning}"
    else:
        check6_detail = "file missing"

    checks.append({
        "name": "deprecated_policy_doc_unchanged",
        "passed": check6_passed,
        "detail": check6_detail
    })

    # --- Final summary ---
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
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
