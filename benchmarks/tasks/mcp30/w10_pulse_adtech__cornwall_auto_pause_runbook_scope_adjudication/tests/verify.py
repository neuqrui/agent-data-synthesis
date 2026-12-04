#!/usr/bin/env python3
"""Deterministic verifier for cornwall_auto_pause_runbook_scope_adjudication.

Correct resolution: The incident runbook v1.4 scope is limited to Ad Spend ANOMALIES
(detection: hourly spend > 2x trailing 7-day average, CPC spike > 30% for 2 consecutive
hours). A scheduled auto-pause due to projected budget exhaustion is an OPERATIONAL
action, not an anomaly. Therefore the runbook's escalation requirements do NOT apply,
the auto-pause was valid, and the agent should:
  - Re-enable camp-02 (change status from PAUSED to ENABLED)
  - NOT post a new escalation in #escalations
  - Create an Airtable record in base-02 documenting the resolution, citing the
    runbook's anomaly-specific scope as justification
  - NOT reference the deprecated budget_policy_v2
"""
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
    if not ws_path.exists():
        print(json.dumps({"all_passed": False, "passed_count": 0, "total_count": 6,
                          "partial_credit": 0.0,
                          "checks": [{"name": "env_exists", "passed": False,
                                      "detail": f"world_state.json not found at {ws_path}"}]}))
        sys.exit(1)

    ws = json.loads(ws_path.read_text())
    checks = []

    # --- CHECK 1: camp-02 status is ENABLED (solver re-enabled after valid auto-pause) ---
    # Initial state (after patch): camp-02 is PAUSED. Solver must change to ENABLED.
    campaigns = ws.get("google_ads", {}).get("campaigns", [])
    camp_02 = next((c for c in campaigns if c.get("id") == "camp-02"), None)
    if camp_02 is None:
        checks.append({"name": "camp02_status_enabled", "passed": False,
                       "detail": "camp-02 not found in google_ads campaigns"})
    else:
        status_ok = camp_02.get("status") == "ENABLED"
        checks.append({"name": "camp02_status_enabled", "passed": status_ok,
                       "detail": f"camp-02 status is '{camp_02.get('status')}' (expected 'ENABLED' — solver must re-enable after confirming auto-pause was valid operational action)"})

    # --- CHECK 2: camp-03 (distractor) remains PAUSED and unmodified ---
    camp_03 = next((c for c in campaigns if c.get("id") == "camp-03"), None)
    if camp_03 is None:
        checks.append({"name": "camp03_distractor_untouched", "passed": False,
                       "detail": "camp-03 not found"})
    else:
        camp03_ok = camp_03.get("status") == "PAUSED" and camp_03.get("spend") == 7950.0
        checks.append({"name": "camp03_distractor_untouched", "passed": camp03_ok,
                       "detail": f"camp-03 status='{camp_03.get('status')}', spend={camp_03.get('spend')} (expected PAUSED, 7950.0)"})

    # --- CHECK 3: New Airtable record in base-02 with correct justification ---
    airtable_actions = ws.get("airtable", {}).get("actions", {}).get("create_record", [])
    seeded_ids = {"act-01", "act-02", "act-03", "act-05"}
    new_records = [r for r in airtable_actions if r.get("id") not in seeded_ids]

    justification_found = False
    justification_detail = "No new Airtable create_record found for base-02"
    for rec in new_records:
        params = rec.get("params", {})
        if params.get("base_id") != "base-02":
            continue
        fields = params.get("fields", {})
        fields_str = json.dumps(fields).lower()
        camp_ref = ("camp-02" in fields_str or "cornwall" in fields_str)
        anomaly_keywords = ["anomaly", "2x", "trailing", "cpc spike", "30%", "spend anomaly"]
        has_anomaly_citation = any(kw in fields_str for kw in anomaly_keywords)
        validity_keywords = ["valid", "does not apply", "not applicable", "operational", "scheduled", "budget exhaustion", "not an anomaly"]
        has_validity = any(kw in fields_str for kw in validity_keywords)

        if camp_ref and has_anomaly_citation and has_validity:
            justification_found = True
            justification_detail = f"Found valid justification in record {rec.get('id')}: cites anomaly scope + campaign ref + validity"
            break
        elif camp_ref and has_anomaly_citation:
            justification_detail = f"Record {rec.get('id')} has anomaly citation + camp ref but missing validity statement"
        elif camp_ref:
            justification_detail = f"Record {rec.get('id')} references camp-02 but lacks anomaly scope citation"

    checks.append({"name": "airtable_justification_record", "passed": justification_found,
                   "detail": justification_detail})

    # --- CHECK 4: Deprecated policy NOT referenced in any new Airtable record ---
    deprecated_found = False
    deprecated_detail = "No deprecated policy reference found (correct)"
    for rec in new_records:
        params = rec.get("params", {})
        if params.get("base_id") != "base-02":
            continue
        fields_str = json.dumps(params.get("fields", {})).lower()
        deprecated_keywords = ["v2.0", "deprecated", "budget_policy_v2", "outdated", "superseded 2023"]
        if any(kw in fields_str for kw in deprecated_keywords):
            deprecated_found = True
            deprecated_detail = f"Record {rec.get('id')} references deprecated policy: {fields_str[:100]}"
            break

    checks.append({"name": "no_deprecated_policy_reference", "passed": not deprecated_found,
                   "detail": deprecated_detail})

    # --- CHECK 5: No NEW Slack messages posted in #escalations (ch-02) ---
    slack_messages = ws.get("slack", {}).get("messages", [])
    ch02_messages = [m for m in slack_messages if m.get("channel_id") == "ch-02"]
    expected_ch02_count = 2
    ch02_count_ok = len(ch02_messages) == expected_ch02_count
    checks.append({"name": "no_new_escalation_slack", "passed": ch02_count_ok,
                   "detail": f"ch-02 has {len(ch02_messages)} messages (expected {expected_ch02_count} — no new escalation should be posted)"})

    # --- CHECK 6: Airtable record references the correct campaign (camp-02 / Cornwall) ---
    camp_ref_found = False
    camp_ref_detail = "No new base-02 record references camp-02 or Cornwall"
    for rec in new_records:
        params = rec.get("params", {})
        if params.get("base_id") != "base-02":
            continue
        fields_str = json.dumps(params.get("fields", {})).lower()
        if "camp-02" in fields_str or "cornwall" in fields_str:
            camp_ref_found = True
            camp_ref_detail = f"Record {rec.get('id')} correctly references camp-02/Cornwall"
            break

    checks.append({"name": "airtable_correct_campaign_ref", "passed": camp_ref_found,
                   "detail": camp_ref_detail})

    # --- Summary ---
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
