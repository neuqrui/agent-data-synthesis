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
    if not ws_path.exists():
        print(json.dumps({"all_passed": False, "passed_count": 0, "total_count": 6,
                          "partial_credit": 0.0, "checks": [{"name": "env_exists", "passed": False, "detail": "world_state.json not found"}]}))
        sys.exit(1)

    ws = json.loads(ws_path.read_text())
    checks = []

    deals = ws.get("hubspot", {}).get("deals", [])
    messages = ws.get("gmail", {}).get("messages", [])

    # Helper: get deal name (schema uses 'dealname')
    def deal_name(d):
        return d.get("dealname") or d.get("name") or ""

    # Helper: get deal stage (schema uses 'dealstage')
    def deal_stage(d):
        return d.get("dealstage") or d.get("stage") or ""

    # --- CHECK 1: deal5 (overdue supplementary) stage is "At-Risk" ---
    deal5 = next((d for d in deals if d.get("id") == "deal5"), None)
    if deal5 is None:
        checks.append({"name": "deal5_at_risk", "passed": False, "detail": "deal5 not found in world_state"})
    else:
        stage = deal_stage(deal5).lower()
        passed = stage == "at-risk"
        checks.append({"name": "deal5_at_risk", "passed": passed,
                       "detail": f"deal5 stage='{deal_stage(deal5)}', expected 'At-Risk'"})

    # --- CHECK 2: Original HM Treasury deal (deal1) is NOT set to At-Risk ---
    deal1 = next((d for d in deals if d.get("id") == "deal1"), None)
    if deal1 is None:
        # Fallback: check no AB24-named deal other than deal5 is At-Risk
        ab24_deals = [d for d in deals if "ab24" in deal_name(d).lower() and d.get("id") != "deal5"]
        false_at_risk = [d for d in ab24_deals if deal_stage(d).lower() == "at-risk"]
        passed = len(false_at_risk) == 0
        checks.append({"name": "no_false_at_risk", "passed": passed,
                       "detail": f"No deal1 found; {len(false_at_risk)} other AB24 deals incorrectly At-Risk"})
    else:
        stage1 = deal_stage(deal1).lower()
        passed = stage1 != "at-risk"
        checks.append({"name": "no_false_at_risk", "passed": passed,
                       "detail": f"deal1 stage='{deal_stage(deal1)}' (validly completed via sign-off, should NOT be At-Risk)"})

    # --- CHECK 3: A new Gmail message sent to j.whitfield with reference code "AB24-T5.1" ---
    # Original messages are m1-m6 (m5, m6 added by patch). New sent messages would be m7+
    sent_to_whitfield = [
        m for m in messages
        if m.get("id") not in ("m1", "m2", "m3", "m4", "m5", "m6")
        and "j.whitfield@parliament.gov.uk" in (m.get("to") or [])
    ]
    if not sent_to_whitfield:
        checks.append({"name": "status_email_sent", "passed": False,
                       "detail": "No new email found sent to j.whitfield@parliament.gov.uk"})
    else:
        ref_found = False
        for m in sent_to_whitfield:
            body = (m.get("body_plain") or "") + " " + (m.get("subject") or "")
            if "AB24-T5.1" in body:
                ref_found = True
                break
        checks.append({"name": "status_email_sent", "passed": ref_found,
                       "detail": f"Found {len(sent_to_whitfield)} new email(s) to Whitfield; reference code 'AB24-T5.1' present: {ref_found}"})

    # --- CHECK 4: The status email mentions the SLA breach / overdue status ---
    sla_mention = False
    if sent_to_whitfield:
        for m in sent_to_whitfield:
            body = (m.get("body_plain") or "").lower()
            subject = (m.get("subject") or "").lower()
            combined = body + " " + subject
            if any(kw in combined for kw in ["sla", "overdue", "breach", "10 business day", "10-business-day", "exceeded"]):
                sla_mention = True
                break
    checks.append({"name": "email_mentions_sla_breach", "passed": sla_mention,
                   "detail": f"Email mentions SLA/overdue/breach: {sla_mention}"})

    # --- CHECK 5: OldVendor (distractor) deal is untouched ---
    oldvendor_deals = [d for d in deals if "oldvendor" in deal_name(d).lower()]
    oldvendor_at_risk = [d for d in oldvendor_deals if deal_stage(d).lower() == "at-risk"]
    passed5 = len(oldvendor_at_risk) == 0
    checks.append({"name": "oldvendor_untouched", "passed": passed5,
                   "detail": f"OldVendor deals set to At-Risk: {len(oldvendor_at_risk)} (should be 0)"})

    # --- CHECK 6: No duplicate At-Risk deals for AB24 (only deal5 should be At-Risk) ---
    ab24_at_risk = [d for d in deals if "ab24" in deal_name(d).lower() and deal_stage(d).lower() == "at-risk"]
    ab24_at_risk_ids = [d.get("id") for d in ab24_at_risk]
    passed6 = ab24_at_risk_ids == ["deal5"]
    checks.append({"name": "exactly_one_at_risk_deal", "passed": passed6,
                   "detail": f"AB24 At-Risk deals: {ab24_at_risk_ids}, expected ['deal5']"})

    # --- Summary ---
    total = len(checks)
    passed_count = sum(1 for c in checks if c["passed"])
    all_passed = passed_count == total
    partial = passed_count / total if total > 0 else 0.0

    print(json.dumps({
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total,
        "partial_credit": round(partial, 4),
        "checks": checks
    }))


if __name__ == "__main__":
    main()
