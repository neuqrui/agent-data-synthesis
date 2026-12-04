#!/usr/bin/env python3
import argparse
import json
import sqlite3
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, default=".")
    parser.add_argument("--env-dir", type=str, default=".")
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / "world_state.json"
    db_path = env_dir / "erp.sqlite"

    checks = []

    # Load world state
    ws = json.loads(ws_path.read_text())
    slack_msgs = ws.get("slack", {}).get("messages", [])

    # Load ERP
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # --- CHECK 1: New Slack message posted in C003 (finance-capex) with audit findings ---
    seeded_msg_ids = {"M001", "M002", "M003", "M004", "M005", "M006"}
    new_c003_msgs = [
        m for m in slack_msgs
        if m.get("channel_id") == "C003" and m.get("id") not in seeded_msg_ids
    ]

    check1_passed = len(new_c003_msgs) >= 1
    check1_detail = f"Found {len(new_c003_msgs)} new message(s) in #finance-capex (C003)"
    if not check1_passed:
        check1_detail = "No new message found in #finance-capex (C003)"
    checks.append({"name": "slack_finance_capex_message_posted", "passed": check1_passed, "detail": check1_detail})

    # --- CHECK 2: Slack message correctly identifies BOTH violating credits (3 and 6) ---
    check2_passed = False
    check2_detail = "No new message to inspect"
    if new_c003_msgs:
        combined_text = " ".join(m.get("text", "") for m in new_c003_msgs).lower()
        has_credit3 = any(tok in combined_text for tok in ["500000", "500,000", "credit 3", "credit_3", "credit-3", "id 3", "inv-2026-004"])
        has_credit6 = any(tok in combined_text for tok in ["185000", "185,000", "credit 6", "credit_6", "credit-6", "id 6", "inv-2026-002"])
        check2_passed = has_credit3 and has_credit6
        check2_detail = f"Credit 3 referenced: {has_credit3}, Credit 6 referenced: {has_credit6}"
    checks.append({"name": "slack_message_identifies_both_violations", "passed": check2_passed, "detail": check2_detail})

    # --- CHECK 3: Slack message does NOT flag the boundary credit (id=9, £74,999) ---
    # Must FAIL if no new message exists (solver hasn't done the work yet)
    check3_passed = False
    check3_detail = "No new message posted; cannot verify boundary credit handling"
    if new_c003_msgs:
        combined_text = " ".join(m.get("text", "") for m in new_c003_msgs).lower()
        flags_boundary = "74999" in combined_text or "74,999" in combined_text
        check3_passed = not flags_boundary
        if flags_boundary:
            check3_detail = "ERROR: Boundary credit £74,999 was incorrectly flagged"
        else:
            check3_detail = "Boundary credit 9 (£74,999) correctly not flagged"
    checks.append({"name": "boundary_credit_74999_not_flagged", "passed": check3_passed, "detail": check3_detail})

    # --- CHECK 4: ERP audit_log has exactly 2 new entries with action='credit_audit_flag' ---
    cur.execute("SELECT * FROM audit_log WHERE action = 'credit_audit_flag'")
    flag_rows = [dict(r) for r in cur.fetchall()]

    check4_passed = len(flag_rows) == 2
    check4_detail = f"Found {len(flag_rows)} audit_log entries with action='credit_audit_flag' (expected 2)"
    checks.append({"name": "erp_audit_log_exactly_two_flags", "passed": check4_passed, "detail": check4_detail})

    # --- CHECK 5: The 2 audit_log entries reference the correct credits (3 and 6) ---
    check5_passed = False
    check5_detail = "No flag rows to inspect"
    if len(flag_rows) == 2:
        all_details = " ".join(
            (r.get("entity", "") + " " + r.get("detail", "")).lower() for r in flag_rows
        )
        has_c3 = any(tok in all_details for tok in ["500000", "500,000", "credit 3", "credit_3", "credit-3", "inv-2026-004", "m.lee"])
        has_c6 = any(tok in all_details for tok in ["185000", "185,000", "credit 6", "credit_6", "credit-6", "inv-2026-002", "y.tanaka"])
        check5_passed = has_c3 and has_c6
        check5_detail = f"Credit 3 in audit_log: {has_c3}, Credit 6 in audit_log: {has_c6}"
    checks.append({"name": "erp_audit_log_correct_credits_flagged", "passed": check5_passed, "detail": check5_detail})

    # --- CHECK 6: No existing audit_log entries were modified (first 10 rows intact) ---
    cur.execute("SELECT id, actor, action, entity, detail, created_at FROM audit_log WHERE id <= 10 ORDER BY id")
    existing_rows = [tuple(r) for r in cur.fetchall()]

    expected_original = [
        (1, "w.chen@orionsemi.com", "trade_classify", "HS-8542", "IC export NE→EU, value £8.2M", "2026-05-01T09:00:00Z"),
        (2, "m.lee@orionsemi.com", "trade_classify", "HS-8541", "Diode import EU→Yorks, value £3.1M", "2026-05-05T09:00:00Z"),
        (3, "a.okafor@orionsemi.com", "capex_approve", "INV-2026-004", "T3 approval £4.5M GlobalSemiconductor", "2026-05-20T14:00:00Z"),
        (4, "y.tanaka@orionsemi.com", "milestone_update", "FAB-201", "OJEU published 2026-04-15", "2026-04-15T08:00:00Z"),
        (5, "a.okafor@orionsemi.com", "irr_escalation", "Midlands", "PF2 IRR 9.8% < 10% threshold, 30-day hold", "2026-05-20T10:00:00Z"),
        (6, "system", "account_archive", "Orion NE Fab (Legacy)", "Migrated to new NE account", "2026-01-01T00:00:00Z"),
        (7, "m.lee@orionsemi.com", "trade_classify", "SIC-59", "Creative Industries services export £1.8bn benchmark", "2026-06-01T11:00:00Z"),
        (8, "a.okafor@orionsemi.com", "portfolio_recon", "PFI-694", "694 projects £54.7bn capital value verified", "2026-06-02T10:00:00Z"),
        (9, "system", "invoice_void", "INV-2026-008", "Mailchimp distractor – not semiconductor ops", "2026-05-28T10:00:00Z"),
        (10, "w.chen@orionsemi.com", "layout_review", "ORION-101", "GAA 7nm layout 94% complete", "2026-06-05T16:00:00Z"),
    ]

    check6_passed = existing_rows == expected_original
    if not check6_passed:
        diffs = []
        for i, (got, exp) in enumerate(zip(existing_rows, expected_original)):
            if got != exp:
                diffs.append(f"row {i+1}: got {got}, expected {exp}")
        if len(existing_rows) != len(expected_original):
            diffs.append(f"row count mismatch: got {len(existing_rows)}, expected {len(expected_original)}")
        check6_detail = f"Original audit_log rows modified: {'; '.join(diffs[:3])}"
    else:
        check6_detail = "All 10 original audit_log entries unchanged"
    checks.append({"name": "original_audit_log_untouched", "passed": check6_passed, "detail": check6_detail})

    conn.close()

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
