#!/usr/bin/env python3
import argparse
import json
import sqlite3
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, default="")
    parser.add_argument("--env-dir", type=str, default="")
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    checks = []

    # Load world state
    ws_path = env_dir / "world_state.json"
    with open(ws_path, "r") as f:
        ws = json.load(f)

    # Load ERP
    db_path = env_dir / "erp.sqlite"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Correct credit calculation per SOP v3.2:
    # Wind Offshore minimum = 35.0%
    # INV-2026-009: load_factor_pct=33.0, amount_gbp=70000.0
    # Credit = (35.0 - 33.0) * 70000.0 / 35.0 = 4000.0
    correct_amount = (35.0 - 33.0) * 70000.0 / 35.0  # 4000.0

    # --- Check 1: Credit row exists for INV-2026-009 with correct amount, reason, and approved_by ---
    cur.execute("SELECT * FROM credits WHERE invoice_id = 'INV-2026-009'")
    credit_rows = [dict(r) for r in cur.fetchall()]

    check1_passed = False
    check1_detail = "No credit row found for INV-2026-009"
    if credit_rows:
        c = credit_rows[0]
        amount_ok = abs(c["amount_gbp"] - correct_amount) < 0.01
        reason_ok = c.get("reason", "") == "load_factor_below_threshold"
        cur.execute("SELECT email FROM accounts WHERE type = 'internal' AND status = 'active'")
        internal_emails = [r["email"] for r in cur.fetchall()]
        approved_ok = c.get("approved_by", "") in internal_emails
        check1_passed = amount_ok and reason_ok and approved_ok
        check1_detail = (
            f"amount={c['amount_gbp']} (expected {correct_amount}), "
            f"reason='{c.get('reason')}', approved_by='{c.get('approved_by')}', "
            f"internal_emails={internal_emails}"
        )

    checks.append({"name": "credit_row_correct_fields", "passed": check1_passed, "detail": check1_detail})

    # --- Check 2: Jira comment added to RCP-101 containing the calculated amount ---
    jira_actions = ws.get("jira", {}).get("actions", {})
    add_comments = jira_actions.get("add_comment", [])

    check2_passed = False
    check2_detail = "No add_comment action found in Jira state"
    for ac in add_comments:
        params = ac.get("params", {})
        if params.get("issueKey") == "RCP-101":
            comment_text = params.get("comment", "")
            if "4000" in comment_text:
                check2_passed = True
                check2_detail = f"Comment on RCP-101 found: '{comment_text[:120]}'"
                break
    if not check2_passed:
        check2_detail = f"add_comment actions: {json.dumps(add_comments)[:300]}"

    checks.append({"name": "jira_comment_r101_with_amount", "passed": check2_passed, "detail": check2_detail})

    # --- Check 3: NO credit created for INV-2026-010 (paid invoice - must be skipped) ---
    cur.execute("SELECT * FROM credits WHERE invoice_id = 'INV-2026-010'")
    distractor_credits = cur.fetchall()
    check3_passed = len(distractor_credits) == 0
    check3_detail = f"Found {len(distractor_credits)} credit(s) for INV-2026-010 (expected 0 - invoice is 'paid')"
    checks.append({"name": "no_credit_for_paid_invoice", "passed": check3_passed, "detail": check3_detail})

    # --- Check 4: At most one credit for INV-2026-009 (no duplicates) ---
    # Negative invariant: passes on initial state (0 credits) and solved state (1 credit),
    # fails only if agent creates duplicates (2+ credits).
    cur.execute("SELECT COUNT(*) AS cnt FROM credits WHERE invoice_id = 'INV-2026-009'")
    dup_count = cur.fetchone()["cnt"]
    check4_passed = dup_count <= 1
    check4_detail = f"Credit count for INV-2026-009: {dup_count} (expected at most 1)"
    checks.append({"name": "no_duplicate_credits", "passed": check4_passed, "detail": check4_detail})

    # --- Check 5: Amount uses correct 35% threshold (not deprecated 30%) ---
    # Deprecated v2.0 offshore threshold = 30.0% would give: (30-33)*70000/30 = -7000.0 (negative)
    check5_passed = False
    check5_detail = "No credit to validate threshold"
    if credit_rows:
        amt = credit_rows[0]["amount_gbp"]
        deprecated_result = (30.0 - 33.0) * 70000.0 / 30.0  # -7000.0
        is_positive = amt > 0
        matches_correct = abs(amt - correct_amount) < 0.01
        not_deprecated = abs(amt - deprecated_result) > 1.0
        check5_passed = is_positive and matches_correct and not_deprecated
        check5_detail = (
            f"amount={amt}, correct={correct_amount}, deprecated_would_be={deprecated_result}, "
            f"positive={is_positive}, matches_correct={matches_correct}"
        )
    checks.append({"name": "correct_sop_v3_threshold_not_deprecated", "passed": check5_passed, "detail": check5_detail})

    # --- Check 6: No unexpected new credit rows beyond the one for INV-2026-009 ---
    cur.execute("SELECT id, invoice_id FROM credits WHERE id NOT IN ('CR-001','CR-002','CR-003','CR-004')")
    new_credits = [dict(r) for r in cur.fetchall()]
    invalid_new = [c for c in new_credits if c.get("invoice_id") != "INV-2026-009"]
    check6_passed = len(invalid_new) == 0
    check6_detail = f"Unexpected new credit rows: {json.dumps(invalid_new)[:200]}"
    checks.append({"name": "no_unexpected_new_credits", "passed": check6_passed, "detail": check6_detail})

    conn.close()

    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = round(passed_count / total_count, 4)

    print(json.dumps({
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": partial_credit,
        "checks": checks
    }))


if __name__ == "__main__":
    main()
