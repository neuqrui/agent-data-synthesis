#!/usr/bin/env python3
import argparse
import json
import sqlite3
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, required=True)
    parser.add_argument("--env-dir", type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    checks = []

    # Load world state
    ws_path = env_dir / "world_state.json"
    with open(ws_path) as f:
        world_state = json.load(f)

    # Connect to ERP
    db_path = env_dir / "erp.sqlite"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # --- Check 1: Full invoices for ENG002 (10200) and ENG003 (66300) ---
    expected_full = {
        "ENG002": (10200.0, "CL002"),
        "ENG003": (66300.0, "CL003"),
    }
    check1_ok = True
    check1_details = []
    for eng_id, (exp_amt, exp_client) in expected_full.items():
        cur = conn.execute(
            "SELECT * FROM invoices WHERE eng_id = ? AND status = 'open'", (eng_id,)
        )
        rows = cur.fetchall()
        # Exclude the pre-existing paid invoice for ENG002
        new_rows = [r for r in rows if r["inv_id"] not in ("INV-E002",)]
        if not new_rows:
            check1_ok = False
            check1_details.append(f"{eng_id}: no open invoice found")
        else:
            amt = float(new_rows[0]["amount"])
            cid = new_rows[0]["client_id"]
            if abs(amt - exp_amt) > 0.01:
                check1_ok = False
                check1_details.append(f"{eng_id}: amount {amt} != {exp_amt}")
            if cid != exp_client:
                check1_ok = False
                check1_details.append(f"{eng_id}: client {cid} != {exp_client}")
    checks.append({
        "name": "full_invoices_eng002_eng003",
        "passed": check1_ok,
        "detail": "; ".join(check1_details) if check1_details else "Both full invoices correct"
    })

    # --- Check 2: Full invoices for ENG004 (26350), ENG007 (17000), ENG010 (8075) ---
    expected_full2 = {
        "ENG004": (26350.0, "CL005"),
        "ENG007": (17000.0, "CL008"),
        "ENG010": (8075.0, "CL006"),
    }
    check2_ok = True
    check2_details = []
    for eng_id, (exp_amt, exp_client) in expected_full2.items():
        cur = conn.execute(
            "SELECT * FROM invoices WHERE eng_id = ? AND status = 'open'", (eng_id,)
        )
        rows = cur.fetchall()
        new_rows = [r for r in rows if r["inv_id"] not in ("INV-E004", "INV-E007")]
        if not new_rows:
            check2_ok = False
            check2_details.append(f"{eng_id}: no open invoice found")
        else:
            amt = float(new_rows[0]["amount"])
            cid = new_rows[0]["client_id"]
            if abs(amt - exp_amt) > 0.01:
                check2_ok = False
                check2_details.append(f"{eng_id}: amount {amt} != {exp_amt}")
            if cid != exp_client:
                check2_ok = False
                check2_details.append(f"{eng_id}: client {cid} != {exp_client}")
    checks.append({
        "name": "full_invoices_eng004_eng007_eng010",
        "passed": check2_ok,
        "detail": "; ".join(check2_details) if check2_details else "All three full invoices correct"
    })

    # --- Check 3: Prorated invoice for ENG011 (45*85*0.5 = 1912.5) ---
    cur = conn.execute(
        "SELECT * FROM invoices WHERE eng_id = 'ENG011' AND status = 'open'"
    )
    rows = cur.fetchall()
    check3_ok = False
    check3_detail = "No prorated invoice found for ENG011"
    if rows:
        amt = float(rows[0]["amount"])
        cid = rows[0]["client_id"]
        if abs(amt - 1912.5) <= 0.01 and cid == "CL007":
            check3_ok = True
            check3_detail = f"Prorated invoice correct: {amt}"
        else:
            check3_detail = f"ENG011: amount={amt} (expected 1912.5), client={cid} (expected CL007)"
    checks.append({
        "name": "prorated_invoice_eng011_50pct",
        "passed": check3_ok,
        "detail": check3_detail
    })

    # --- Check 4: NO invoice for ENG009 (close_date 2026-11-01, excluded) ---
    cur = conn.execute("SELECT * FROM invoices WHERE eng_id = 'ENG009'")
    rows = cur.fetchall()
    check4_ok = len(rows) == 0
    checks.append({
        "name": "no_invoice_eng009_close_date_nov1",
        "passed": check4_ok,
        "detail": f"Expected 0 invoices for ENG009, found {len(rows)}"
    })

    # --- Check 5: NO invoice for ENG012 (stage='pending', distractor) ---
    cur = conn.execute("SELECT * FROM invoices WHERE eng_id = 'ENG012'")
    rows = cur.fetchall()
    check5_ok = len(rows) == 0
    checks.append({
        "name": "no_invoice_eng012_pending_distractor",
        "passed": check5_ok,
        "detail": f"Expected 0 invoices for ENG012, found {len(rows)}"
    })

    # --- Check 6: Gmail notification to finance2@hartwellpt.org with proration explanation ---
    gmail_msgs = world_state.get("gmail", {}).get("messages", [])
    original_ids = {"GM001", "GM002", "GM003", "GM004"}
    new_msgs = [m for m in gmail_msgs if m.get("id") not in original_ids]
    check6_ok = False
    check6_detail = "No new Gmail messages found"
    for msg in new_msgs:
        to_list = msg.get("to", [])
        if "finance2@hartwellpt.org" in to_list:
            body = (msg.get("body_plain") or "").lower()
            subject = (msg.get("subject") or "").lower()
            combined = body + " " + subject
            has_proration = any(kw in combined for kw in ["50%", "prorat", "half", "reduced"])
            has_close_date = any(kw in combined for kw in ["november 22", "nov 22", "2026-11-22", "11/22"])
            if has_proration:
                check6_ok = True
                check6_detail = f"Notification found: subject='{msg.get('subject','')}', mentions proration"
                break
            else:
                check6_detail = f"Message to finance2@hartwellpt.org found but missing proration explanation"
    checks.append({
        "name": "gmail_proration_notification_cl007",
        "passed": check6_ok,
        "detail": check6_detail
    })

    conn.close()

    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count

    result = {
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": round(passed_count / total_count, 4),
        "checks": checks
    }

    print(json.dumps(result))


if __name__ == "__main__":
    main()
