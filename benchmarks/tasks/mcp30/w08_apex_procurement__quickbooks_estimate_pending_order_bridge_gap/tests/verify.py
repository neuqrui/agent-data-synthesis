#!/usr/bin/env python3
import argparse
import json
import sqlite3
import csv
from pathlib import Path
from io import StringIO


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, required=True)
    parser.add_argument("--env-dir", type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    workspace = Path(args.workspace)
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

    # === CHECK 1: QuickBooks create_estimate action exists with correct customer ===
    qb_actions = ws.get("quickbooks", {}).get("actions", {})
    create_est_actions = qb_actions.get("create_estimate", [])
    check1_passed = False
    check1_detail = "No create_estimate actions found in QuickBooks world state"
    if create_est_actions:
        # Check that at least one action references HS2 customer
        found_hs2 = False
        for action in create_est_actions:
            params = action.get("params", {})
            cust = str(params.get("customer", "")) + str(params.get("customer_name", ""))
            if "HS2" in cust or "cust_001" in cust:
                found_hs2 = True
                break
        if found_hs2:
            check1_passed = True
            check1_detail = "create_estimate action found referencing HS2 Delivery Ltd"
        else:
            check1_detail = "create_estimate actions exist but none reference HS2 Delivery Ltd"
    checks.append({"name": "qb_estimate_created_hs2", "passed": check1_passed, "detail": check1_detail})

    # === CHECK 2: ERP pending orders updated to 'estimated' ===
    cur.execute("SELECT order_id, status FROM steel_orders WHERE order_id IN ('ORD-2026-006', 'ORD-2026-007')")
    rows = cur.fetchall()
    check2_passed = True
    check2_details = []
    for row in rows:
        if row["status"] != "estimated":
            check2_passed = False
            check2_details.append(f"{row['order_id']} status is '{row['status']}', expected 'estimated'")
    if len(rows) < 2:
        check2_passed = False
        check2_details.append(f"Only {len(rows)} of 2 expected orders found")
    check2_detail = "; ".join(check2_details) if check2_details else "Both ORD-2026-006 and ORD-2026-007 updated to 'estimated'"
    checks.append({"name": "erp_pending_orders_estimated", "passed": check2_passed, "detail": check2_detail})

    # === CHECK 3: ERP audit_log has new entries (count > 6) ===
    cur.execute("SELECT COUNT(*) as cnt FROM audit_log")
    audit_count = cur.fetchone()["cnt"]
    check3_passed = audit_count > 6
    check3_detail = f"audit_log has {audit_count} rows (expected > 6 initial)"
    if check3_passed:
        # Verify new entries reference the correct orders
        cur.execute("SELECT entity_id, action FROM audit_log WHERE log_id > 'AL-006' OR log_id LIKE 'AL-00%' AND CAST(SUBSTR(log_id, 4) AS INTEGER) > 6")
        new_entries = cur.fetchall()
        referenced_ids = set(r["entity_id"] for r in new_entries)
        if "ORD-2026-006" not in referenced_ids and "ORD-2026-007" not in referenced_ids:
            check3_passed = False
            check3_detail = f"New audit entries exist but don't reference ORD-2026-006 or ORD-2026-007"
        else:
            check3_detail = f"audit_log has {audit_count} rows; new entries reference correct orders"
    checks.append({"name": "erp_audit_log_updated", "passed": check3_passed, "detail": check3_detail})

    # === CHECK 4: Reconciliation matrix CSV exists with correct content ===
    recon_path = workspace / "deliveries" / "reconciliation_matrix.csv"
    check4_passed = False
    check4_detail = "deliveries/reconciliation_matrix.csv not found"
    if recon_path.exists():
        with open(recon_path, "r") as f:
            content = f.read()
        # Check required columns
        required_cols = ["order_id", "product_category", "erp_tonnage", "estimate_tonnage",
                         "tonnage_variance_pct", "erp_value_gbp", "estimate_value_gbp",
                         "value_variance_pct", "issue_type"]
        header_line = content.strip().split("\n")[0].lower()
        missing_cols = [c for c in required_cols if c not in header_line]
        if missing_cols:
            check4_detail = f"Missing columns: {missing_cols}"
        else:
            # Check that both orders are present
            has_006 = "ORD-2026-006" in content
            has_007 = "ORD-2026-007" in content
            # Check that the mismatch is flagged (15% variance on castings)
            has_mismatch_flag = "tonnage_mismatch" in content.lower() or "value_mismatch" in content.lower()
            has_gap_flag = "coverage_gap" in content.lower()
            if has_006 and has_007 and has_mismatch_flag and has_gap_flag:
                check4_passed = True
                check4_detail = "Reconciliation matrix contains both orders, flags tonnage_mismatch and coverage_gap"
            else:
                issues = []
                if not has_006:
                    issues.append("ORD-2026-006 missing")
                if not has_007:
                    issues.append("ORD-2026-007 missing")
                if not has_mismatch_flag:
                    issues.append("no mismatch flag found")
                if not has_gap_flag:
                    issues.append("no coverage_gap flag found")
                check4_detail = "Issues: " + ", ".join(issues)
    checks.append({"name": "reconciliation_matrix_correct", "passed": check4_passed, "detail": check4_detail})

    # === CHECK 5: Negative – voided and completed orders unchanged ===
    cur.execute("SELECT order_id, status FROM steel_orders WHERE order_id IN ('ORD-2026-004', 'ORD-2026-005')")
    neg_rows = cur.fetchall()
    check5_passed = True
    check5_details = []
    for row in neg_rows:
        if row["order_id"] == "ORD-2026-004" and row["status"] != "voided":
            check5_passed = False
            check5_details.append(f"ORD-2026-004 status changed to '{row['status']}'")
        if row["order_id"] == "ORD-2026-005" and row["status"] != "completed":
            check5_passed = False
            check5_details.append(f"ORD-2026-005 status changed to '{row['status']}'")
    check5_detail = "; ".join(check5_details) if check5_details else "Voided (ORD-2026-004) and completed (ORD-2026-005) orders unchanged"
    checks.append({"name": "negative_distractor_orders_untouched", "passed": check5_passed, "detail": check5_detail})

    # === CHECK 6: No phantom orders AND all originally-pending orders resolved ===
    # This check requires solver mutation: it fails if any order still has 'pending' status
    # (initial state has ORD-2026-006 and ORD-2026-007 as pending) and also fails if
    # extra orders were added beyond the known 7.
    cur.execute("SELECT COUNT(*) as cnt FROM steel_orders")
    total_orders = cur.fetchone()["cnt"]

    cur.execute("SELECT order_id, status FROM steel_orders WHERE status = 'pending'")
    pending_rows = cur.fetchall()
    pending_ids = [r["order_id"] for r in pending_rows]

    check6_passed = True
    check6_details = []

    if total_orders != 7:
        check6_passed = False
        check6_details.append(f"steel_orders has {total_orders} rows (expected exactly 7)")
        if total_orders > 7:
            cur.execute("SELECT order_id FROM steel_orders ORDER BY order_id")
            all_ids = [r["order_id"] for r in cur.fetchall()]
            check6_details.append(f"IDs: {all_ids}")

    if pending_rows:
        check6_passed = False
        check6_details.append(f"Orders still in 'pending' status: {pending_ids} (all must be resolved to 'estimated')")

    check6_detail = "; ".join(check6_details) if check6_details else "No phantom orders; all 7 orders present and no pending status remains"
    checks.append({"name": "negative_no_phantom_orders", "passed": check6_passed, "detail": check6_detail})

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
