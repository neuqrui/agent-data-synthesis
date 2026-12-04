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

    # --- Load world_state.json for HubSpot checks ---
    ws_path = env_dir / "world_state.json"
    with open(ws_path, "r") as f:
        ws = json.load(f)

    hubspot_contacts = {c["id"]: c for c in ws.get("hubspot", {}).get("contacts", [])}

    # --- Load ERP database ---
    db_path = env_dir / "erp.sqlite"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # ============================================================
    # CHECK 1: acc-009 vat_registered corrected to 0
    # ============================================================
    cur.execute("SELECT vat_registered, annual_revenue FROM accounts WHERE id = 'acc-009'")
    row = cur.fetchone()
    if row is None:
        checks.append({"name": "erp_acc009_vat_corrected", "passed": False, "detail": "acc-009 not found in ERP"})
    else:
        passed = row["vat_registered"] == 0
        checks.append({
            "name": "erp_acc009_vat_corrected",
            "passed": passed,
            "detail": f"acc-009 vat_registered={row['vat_registered']} (expected 0), revenue={row['annual_revenue']}"
        })

    # ============================================================
    # CHECK 2: acc-010 vat_registered corrected to 0
    # ============================================================
    cur.execute("SELECT vat_registered, annual_revenue FROM accounts WHERE id = 'acc-010'")
    row = cur.fetchone()
    if row is None:
        checks.append({"name": "erp_acc010_vat_corrected", "passed": False, "detail": "acc-010 not found in ERP"})
    else:
        passed = row["vat_registered"] == 0
        checks.append({
            "name": "erp_acc010_vat_corrected",
            "passed": passed,
            "detail": f"acc-010 vat_registered={row['vat_registered']} (expected 0), revenue={row['annual_revenue']}"
        })

    # ============================================================
    # CHECK 3: Legitimate accounts unchanged (negative check)
    # acc-001 (Enterprise, vat=1, 2.4B) and acc-005 (Starter, vat=0, 45k) must be untouched
    # ============================================================
    cur.execute("SELECT vat_registered FROM accounts WHERE id = 'acc-001'")
    r1 = cur.fetchone()
    cur.execute("SELECT vat_registered FROM accounts WHERE id = 'acc-005'")
    r5 = cur.fetchone()
    cur.execute("SELECT vat_registered FROM accounts WHERE id = 'acc-006'")
    r6 = cur.fetchone()

    neg_ok = True
    details = []
    if r1 is None or r1["vat_registered"] != 1:
        neg_ok = False
        details.append(f"acc-001 vat={r1['vat_registered'] if r1 else 'MISSING'} (expected 1)")
    if r5 is None or r5["vat_registered"] != 0:
        neg_ok = False
        details.append(f"acc-005 vat={r5['vat_registered'] if r5 else 'MISSING'} (expected 0)")
    if r6 is None or r6["vat_registered"] != 1:
        neg_ok = False
        details.append(f"acc-006 vat={r6['vat_registered'] if r6 else 'MISSING'} (expected 1, duplicate untouched)")
    checks.append({
        "name": "erp_legitimate_accounts_unchanged",
        "passed": neg_ok,
        "detail": "; ".join(details) if details else "acc-001, acc-005, acc-006 all unchanged"
    })

    # ============================================================
    # CHECK 4: HubSpot contact c6 properties flagged
    # ============================================================
    c6 = hubspot_contacts.get("c6")
    if c6 is None:
        checks.append({"name": "hubspot_c6_vat_flag", "passed": False, "detail": "Contact c6 not found"})
    else:
        props = c6.get("properties", {})
        has_flag = props.get("vat_review") == "corrected" and props.get("original_flag") == 1
        checks.append({
            "name": "hubspot_c6_vat_flag",
            "passed": has_flag,
            "detail": f"c6 properties={json.dumps(props)}"
        })

    # ============================================================
    # CHECK 5: HubSpot contact c7 properties flagged
    # ============================================================
    c7 = hubspot_contacts.get("c7")
    if c7 is None:
        checks.append({"name": "hubspot_c7_vat_flag", "passed": False, "detail": "Contact c7 not found"})
    else:
        props = c7.get("properties", {})
        has_flag = props.get("vat_review") == "corrected" and props.get("original_flag") == 1
        checks.append({
            "name": "hubspot_c7_vat_flag",
            "passed": has_flag,
            "detail": f"c7 properties={json.dumps(props)}"
        })

    # ============================================================
    # CHECK 6: Wiki reconciliation doc exists with required content
    # ============================================================
    wiki_doc_path = env_dir / "wiki_kb" / "VAT_Reconciliation_Q3_2026.md"
    if not wiki_doc_path.exists():
        checks.append({"name": "wiki_reconciliation_doc", "passed": False, "detail": "VAT_Reconciliation_Q3_2026.md not found"})
    else:
        content = wiki_doc_path.read_text().lower()
        has_acc009 = "acc-009" in content
        has_acc010 = "acc-010" in content
        has_revenue_52k = "52000" in content or "52,000" in content or "52k" in content
        has_revenue_78k = "78000" in content or "78,000" in content or "78k" in content
        has_policy_ref = "lsbs" in content or "90" in content or "vat" in content
        passed = has_acc009 and has_acc010 and has_revenue_52k and has_revenue_78k and has_policy_ref
        missing = []
        if not has_acc009: missing.append("acc-009")
        if not has_acc010: missing.append("acc-010")
        if not has_revenue_52k: missing.append("52000 revenue")
        if not has_revenue_78k: missing.append("78000 revenue")
        if not has_policy_ref: missing.append("policy reference")
        checks.append({
            "name": "wiki_reconciliation_doc",
            "passed": passed,
            "detail": f"Missing: {missing}" if missing else "All required elements present"
        })

    conn.close()

    # --- Final output ---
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
