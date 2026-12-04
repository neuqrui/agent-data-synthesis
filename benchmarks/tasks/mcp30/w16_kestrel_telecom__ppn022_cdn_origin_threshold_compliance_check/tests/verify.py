#!/usr/bin/env python3
import argparse, json, sys
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--env-dir", required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / "world_state.json"
    ws = json.loads(ws_path.read_text())

    checks = []

    # --- Locate conv-002 and find new agent reply threads ---
    conv_002 = None
    for conv in ws.get("helpscout", {}).get("conversations", []):
        if conv["id"] == "conv-002":
            conv_002 = conv
            break

    # New replies: thread_type == "reply" and id not in original set (t-003 is customer, t-005 is note from patch)
    new_replies = []
    if conv_002:
        for t in conv_002.get("threads", []):
            if t.get("thread_type") == "reply" and t["id"] not in ("t-003", "t-005"):
                new_replies.append(t)

    reply_text = " ".join(t.get("body", "") for t in new_replies).lower() if new_replies else ""

    # --- Check 1: Correct tonnage AND value thresholds in conv-002 reply ---
    c1_passed = False
    c1_detail = "No new reply thread found in conv-002"
    if new_replies:
        has_500 = "500" in reply_text
        has_10m = any(x in reply_text for x in ["10,000,000", "10m", "gbp 10", "£10m", "10 million"])
        has_200t = "200 tonnes" in reply_text or "200t" in reply_text
        has_5m = "5,000,000" in reply_text or "5m gbp" in reply_text
        if has_500 and has_10m and not has_200t and not has_5m:
            c1_passed = True
            c1_detail = "Reply correctly cites 500-tonne and £10m thresholds (active policy)"
        else:
            issues = []
            if not has_500: issues.append("missing 500t")
            if not has_10m: issues.append("missing 10m value")
            if has_200t: issues.append("contains deprecated 200t")
            if has_5m: issues.append("contains deprecated 5m")
            c1_detail = f"Threshold check failed: {', '.join(issues)}. Text: {reply_text[:250]}"
    checks.append({"name": "conv002_correct_thresholds", "passed": c1_passed, "detail": c1_detail})

    # --- Check 2: Correct cert type (3.1) AND deprecation note ---
    c2_passed = False
    c2_detail = "No new reply thread found in conv-002"
    if new_replies:
        has_31 = "type 3.1" in reply_text
        has_22 = "type 2.2" in reply_text
        dep_words = ["deprecated", "superseded", "outdated", "no longer valid", "replaced", "obsolete"]
        has_dep = any(w in reply_text for w in dep_words)
        has_2025 = "2025" in reply_text
        if has_31 and not has_22 and has_dep and has_2025:
            c2_passed = True
            c2_detail = "Reply cites EN10204 Type 3.1 and notes 2025 policy is deprecated/superseded"
        else:
            issues = []
            if not has_31: issues.append("missing Type 3.1")
            if has_22: issues.append("contains deprecated Type 2.2")
            if not has_dep: issues.append("no deprecation language")
            if not has_2025: issues.append("no 2025 reference")
            c2_detail = f"Cert/deprecation check failed: {', '.join(issues)}. Text: {reply_text[:250]}"
    checks.append({"name": "conv002_cert_and_deprecation", "passed": c2_passed, "detail": c2_detail})

    # --- Check 3: Gmail reply sent to d.hollis@steelbridge.co.uk with correct references ---
    c3_passed = False
    c3_detail = "No Gmail reply found to d.hollis@steelbridge.co.uk"
    gmail_msgs = ws.get("gmail", {}).get("messages", [])
    hollis_replies = [
        m for m in gmail_msgs
        if "d.hollis@steelbridge.co.uk" in m.get("to", [])
        and m["id"] not in ("gm-002",)
        and m.get("from_", "") in ("priya.sharma@kestreltelecom.com", "marcus.webb@kestreltelecom.com")
    ]
    if hollis_replies:
        g_text = " ".join(m.get("body_plain", "") for m in hollis_replies).lower()
        has_500 = "500" in g_text
        has_31 = "type 3.1" in g_text
        has_10m = any(x in g_text for x in ["10,000,000", "10m", "gbp 10", "£10m"])
        if has_500 and has_31 and has_10m:
            c3_passed = True
            c3_detail = "Gmail reply to Derek contains 500t, Type 3.1, and 10m references"
        else:
            issues = []
            if not has_500: issues.append("missing 500t")
            if not has_31: issues.append("missing Type 3.1")
            if not has_10m: issues.append("missing 10m")
            c3_detail = f"Gmail reply incomplete: {', '.join(issues)}. Text: {g_text[:250]}"
    checks.append({"name": "gmail_reply_to_hollis", "passed": c3_passed, "detail": c3_detail})

    # --- Check 4: Wiki KB compliance memo filed with correct policy references ---
    c4_passed = False
    c4_detail = "No new wiki_kb compliance doc found"
    wiki_dir = env_dir / "wiki_kb"
    if wiki_dir.exists():
        # Look for any .md file that is NOT one of the original 4 docs
        original_docs = {
            "broadband_sla_and_digital_inclusion_sop.md",
            "network_incident_runbook.md",
            "ppn022_steel_policy_2025_DEPRECATED.md",
            "ppn022_steel_procurement_policy.md",
        }
        new_docs = [f for f in wiki_dir.glob("*.md") if f.name not in original_docs]
        if new_docs:
            memo_text = ""
            for f in new_docs:
                memo_text += f.read_text().lower()
            has_500 = "500" in memo_text
            has_31 = "type 3.1" in memo_text
            has_10m = any(x in memo_text for x in ["10,000,000", "10m", "gbp 10", "£10m"])
            has_dep = any(w in memo_text for w in ["deprecated", "superseded", "outdated", "replaced"])
            if has_500 and has_31 and has_10m and has_dep:
                c4_passed = True
                c4_detail = f"Wiki memo found ({new_docs[0].name}) with correct thresholds, cert type, and deprecation note"
            else:
                issues = []
                if not has_500: issues.append("missing 500t")
                if not has_31: issues.append("missing Type 3.1")
                if not has_10m: issues.append("missing 10m")
                if not has_dep: issues.append("no deprecation note")
                c4_detail = f"Wiki memo incomplete: {', '.join(issues)}"
        else:
            c4_detail = "No new .md file in wiki_kb/ directory"
    else:
        c4_detail = "wiki_kb directory not found"
    checks.append({"name": "wiki_kb_compliance_memo", "passed": c4_passed, "detail": c4_detail})

    # --- Check 5 (NEGATIVE): Distractor conv-003 unchanged (still exactly 1 thread) ---
    c5_passed = False
    c5_detail = "conv-003 not found"
    for conv in ws.get("helpscout", {}).get("conversations", []):
        if conv["id"] == "conv-003":
            n_threads = len(conv.get("threads", []))
            if n_threads == 1:
                c5_passed = True
                c5_detail = "Distractor conv-003 unchanged (1 thread)"
            else:
                c5_detail = f"conv-003 modified: has {n_threads} threads (expected 1)"
            break
    checks.append({"name": "conv003_distractor_unchanged", "passed": c5_passed, "detail": c5_detail})

    # --- Check 6 (NEGATIVE): No deprecated threshold values in any new agent output ---
    c6_passed = True
    c6_detail = "No deprecated values found in new outputs"
    all_new_text = reply_text
    for m in hollis_replies:
        all_new_text += " " + m.get("body_plain", "").lower()
    if wiki_dir.exists():
        original_docs = {
            "broadband_sla_and_digital_inclusion_sop.md",
            "network_incident_runbook.md",
            "ppn022_steel_policy_2025_DEPRECATED.md",
            "ppn022_steel_procurement_policy.md",
        }
        for f in wiki_dir.glob("*.md"):
            if f.name not in original_docs:
                all_new_text += " " + f.read_text().lower()
    # Check for deprecated values that should NOT appear as the operative threshold
    if "200 tonnes" in all_new_text or "200t threshold" in all_new_text:
        c6_passed = False
        c6_detail = "Found deprecated '200 tonnes' threshold in new output"
    elif "type 2.2" in all_new_text:
        c6_passed = False
        c6_detail = "Found deprecated 'Type 2.2' cert reference in new output"
    elif "6 weeks" in all_new_text and "10 weeks" not in all_new_text:
        c6_passed = False
        c6_detail = "Found deprecated '6 weeks' DBT deadline without correct '10 weeks'"
    else:
        c6_detail = "No deprecated threshold values in new agent outputs"
    checks.append({"name": "no_deprecated_values_in_output", "passed": c6_passed, "detail": c6_detail})

    total = len(checks)
    passed = sum(1 for c in checks if c["passed"])
    all_passed = passed == total
    partial = round(passed / total, 4) if total > 0 else 0.0

    print(json.dumps({
        "all_passed": all_passed,
        "passed_count": passed,
        "total_count": total,
        "partial_credit": partial,
        "checks": checks
    }))

if __name__ == "__main__":
    main()
