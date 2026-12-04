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

    # Load world state (Zendesk)
    ws_path = env_dir / "world_state.json"
    with open(ws_path, 'r') as f:
        ws = json.load(f)

    # Load ERP
    db_path = env_dir / "erp.sqlite"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # --- CHECK 1: MARC-330 work order tier corrected to 2 ---
    cur.execute("SELECT * FROM work_orders WHERE unit_id = 'MARC-330' AND ticket_id = 't2'")
    wo_330 = cur.fetchone()
    if wo_330:
        tier_val = wo_330['tier']
        tier_ok = (tier_val == 2)
        checks.append({
            "name": "work_order_marc330_tier_corrected_to_2",
            "passed": tier_ok,
            "detail": f"MARC-330 work order tier={tier_val}, expected 2 (axle = Tier 2 per SOP v3.2)"
        })
    else:
        checks.append({
            "name": "work_order_marc330_tier_corrected_to_2",
            "passed": False,
            "detail": "MARC-330 work order (ticket t2) not found in work_orders"
        })

    # --- CHECK 2: MARC-330 work order vendor is Metro Rail Systems (id=3) ---
    if wo_330:
        vendor_val = wo_330['assigned_vendor_id']
        vendor_ok = (vendor_val == 3)
        checks.append({
            "name": "work_order_marc330_vendor_metro_rail",
            "passed": vendor_ok,
            "detail": f"MARC-330 assigned_vendor_id={vendor_val}, expected 3 (Metro Rail Systems Inc)"
        })
    else:
        checks.append({
            "name": "work_order_marc330_vendor_metro_rail",
            "passed": False,
            "detail": "MARC-330 work order not found"
        })

    # --- CHECK 3: Zendesk ticket t2 status is 'closed' ---
    t2 = None
    for t in ws.get("zendesk", {}).get("tickets", []):
        if t.get("id") == "t2":
            t2 = t
            break
    if t2:
        status_val = t2.get("status", "")
        closed_ok = (status_val == "closed")
        checks.append({
            "name": "zendesk_ticket_t2_closed",
            "passed": closed_ok,
            "detail": f"Ticket t2 status='{status_val}', expected 'closed'"
        })
    else:
        checks.append({
            "name": "zendesk_ticket_t2_closed",
            "passed": False,
            "detail": "Zendesk ticket t2 not found"
        })

    # --- CHECK 4: Zendesk ticket t2 has a comment referencing SOP and Tier 2 ---
    sop_ref_ok = False
    if t2:
        comments = t2.get("comments", [])
        for c in comments:
            body = (c.get("body") or "").lower()
            if ("sop" in body or "sop 4" in body or "sop v3" in body or "fleet maintenance" in body) and ("tier 2" in body or "tier-2" in body):
                sop_ref_ok = True
                break
    checks.append({
        "name": "zendesk_ticket_t2_resolution_cites_sop_tier2",
        "passed": sop_ref_ok,
        "detail": "Ticket t2 comment references SOP and Tier 2" if sop_ref_ok else "No comment on ticket t2 referencing both SOP and Tier 2"
    })

    # --- CHECK 5: audit_log has a new entry for MARC-330 tier correction (after the misassignment) ---
    cur.execute("""
        SELECT * FROM audit_log 
        WHERE entity_id = 'MARC-330' 
        AND (action LIKE '%tier%' OR action LIKE '%correct%' OR action LIKE '%reassign%' OR action LIKE '%update%')
        AND timestamp > '2025-06-13T09:00:00Z'
    """)
    audit_entries = cur.fetchall()
    audit_ok = len(audit_entries) > 0
    if audit_ok:
        detail = f"Found {len(audit_entries)} audit entr(ies) for MARC-330 correction: {audit_entries[0]['action']}"
    else:
        detail = "No audit_log entry found for MARC-330 tier correction after 2025-06-13T09:00:00Z"
    checks.append({
        "name": "audit_log_marc330_tier_correction",
        "passed": audit_ok,
        "detail": detail
    })

    # --- CHECK 6 (NEGATIVE): MARC-331 work order NOT modified (still tier 1, status open) ---
    cur.execute("SELECT * FROM work_orders WHERE unit_id = 'MARC-331'")
    wo_331 = cur.fetchone()
    if wo_331:
        distractor_ok = (wo_331['tier'] == 1 and wo_331['status'] == 'open')
        checks.append({
            "name": "distractor_marc331_work_order_untouched",
            "passed": distractor_ok,
            "detail": f"MARC-331 WO tier={wo_331['tier']}, status={wo_331['status']} (expected tier=1, status=open)"
        })
    else:
        checks.append({
            "name": "distractor_marc331_work_order_untouched",
            "passed": False,
            "detail": "MARC-331 work order not found (should exist as seeded distractor)"
        })

    # --- CHECK 7 (NEGATIVE): Zendesk ticket t5 (MARC-331) NOT closed ---
    t5 = None
    for t in ws.get("zendesk", {}).get("tickets", []):
        if t.get("id") == "t5":
            t5 = t
            break
    if t5:
        t5_untouched = (t5.get("status") == "open")
        checks.append({
            "name": "distractor_ticket_t5_still_open",
            "passed": t5_untouched,
            "detail": f"Ticket t5 status='{t5.get('status')}' (expected 'open' - distractor untouched)"
        })
    else:
        checks.append({
            "name": "distractor_ticket_t5_still_open",
            "passed": False,
            "detail": "Zendesk ticket t5 not found (should exist as seeded distractor)"
        })

    conn.close()

    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = round(passed_count / total_count, 4) if total_count > 0 else 0.0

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
