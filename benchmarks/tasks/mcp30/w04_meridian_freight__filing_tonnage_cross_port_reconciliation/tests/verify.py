#!/usr/bin/env python3
import argparse
import json
import sqlite3
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, default="")
    parser.add_argument("--env-dir", type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    world_state = json.loads((env_dir / "world_state.json").read_text())

    checks = []

    # --- Identify original seeded records ---
    original_ticket_ids = {"T-1001", "T-1002", "T-1003", "T-1004"}
    original_msg_ids = {"GM-001", "GM-002", "GM-003"}

    zendesk_tickets = world_state.get("zendesk", {}).get("tickets", [])
    new_tickets = [t for t in zendesk_tickets if t.get("id") not in original_ticket_ids]

    gmail_messages = world_state.get("gmail", {}).get("messages", [])
    new_msgs = [m for m in gmail_messages if m.get("id") not in original_msg_ids]

    # --- Check 1: Zendesk ticket for F-006 / Barry with CE-009 and CE-012 ---
    barry_ticket = None
    for t in new_tickets:
        subject = (t.get("subject") or "").lower()
        desc = (t.get("description") or "").lower()
        combined = subject + " " + desc
        if ("barry" in combined or "f-006" in combined) and ("ce-009" in combined or "ce-012" in combined):
            barry_ticket = t
            break

    checks.append({
        "name": "zendesk_ticket_barry_f006_entries",
        "passed": barry_ticket is not None,
        "detail": f"New tickets: {len(new_tickets)}; Barry/F-006 ticket referencing CE-009/CE-012: {barry_ticket is not None}"
    })

    # --- Check 2: Zendesk ticket for F-001 / Grimsby with entry refs ---
    grimsby_ticket = None
    for t in new_tickets:
        subject = (t.get("subject") or "").lower()
        desc = (t.get("description") or "").lower()
        combined = subject + " " + desc
        if ("grimsby" in combined or "f-001" in combined) and (
            "ce-001" in combined or "ce-002" in combined or "ce-003" in combined
        ):
            grimsby_ticket = t
            break

    checks.append({
        "name": "zendesk_ticket_grimsby_f001_entries",
        "passed": grimsby_ticket is not None,
        "detail": f"Grimsby/F-001 ticket referencing CE-001/CE-002/CE-003: {grimsby_ticket is not None}"
    })

    # --- Check 3: Zendesk ticket for F-002 / Felixstowe with entry refs ---
    felix_ticket = None
    for t in new_tickets:
        subject = (t.get("subject") or "").lower()
        desc = (t.get("description") or "").lower()
        combined = subject + " " + desc
        if ("felixstowe" in combined or "f-002" in combined) and (
            "ce-004" in combined or "ce-005" in combined
        ):
            felix_ticket = t
            break

    checks.append({
        "name": "zendesk_ticket_felixstowe_f002_entries",
        "passed": felix_ticket is not None,
        "detail": f"Felixstowe/F-002 ticket referencing CE-004/CE-005: {felix_ticket is not None}"
    })

    # --- Check 4: NO ticket for HubSync / F-009 / GBHUB distractor ---
    distractor_ticket = None
    for t in new_tickets:
        subject = (t.get("subject") or "").lower()
        desc = (t.get("description") or "").lower()
        combined = subject + " " + desc
        if "hubsync" in combined or "f-009" in combined or "gbhub" in combined:
            distractor_ticket = t
            break

    checks.append({
        "name": "no_ticket_for_distractor_f009",
        "passed": distractor_ticket is None,
        "detail": f"HubSync/F-009/GBHUB ticket must NOT exist: {'PASS' if distractor_ticket is None else 'FAIL - found: ' + distractor_ticket.get('id', '?')}"
    })

    # --- Check 5: Gmail summary with correct major-port aggregation (1828.6 Mt) ---
    # Major MSD2X: 503.2 + 180.5 + 999.9 + 145.0 = 1828.6
    # Minor MSD5: 8.4 + 5.2 + 12.1 + 22.3 + 9.8 + 15.6 = 73.4
    summary_email = None
    for m in new_msgs:
        body = (m.get("body_plain") or "").lower()
        subject = (m.get("subject") or "").lower()
        combined = subject + " " + body
        if "1828" in combined and "73.4" in combined:
            summary_email = m
            break

    checks.append({
        "name": "gmail_summary_aggregation_numbers",
        "passed": summary_email is not None,
        "detail": f"New Gmail msgs: {len(new_msgs)}; summary containing 1828 (major) and 73.4 (minor): {summary_email is not None}"
    })

    # --- Check 6: ERP integrity — after solver adds CE-012, cargo_entries=12, filings=10, ports=10 ---
    db_path = env_dir / "erp.sqlite"
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM cargo_entries")
    ce_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM filings")
    f_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM ports")
    p_count = cur.fetchone()[0]
    conn.close()

    erp_ok = ce_count == 12 and f_count == 10 and p_count == 10
    checks.append({
        "name": "erp_row_integrity",
        "passed": erp_ok,
        "detail": f"cargo_entries={ce_count} (expect 12), filings={f_count} (expect 10), ports={p_count} (expect 10)"
    })

    # --- Final result ---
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
