#!/usr/bin/env python3
import argparse
import json
import sqlite3
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--env-dir', required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / 'world_state.json'
    db_path = env_dir / 'erp.sqlite'

    with open(ws_path) as f:
        ws = json.load(f)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    checks = []

    # Gather all QuickBooks create_invoice actions (any variant)
    qb_actions = ws.get('quickbooks', {}).get('actions', {})
    all_create_inv = []
    for key, val in qb_actions.items():
        if 'create_invoice' in key.lower():
            if isinstance(val, list):
                all_create_inv.extend(val)

    def get_amount(action):
        params = action.get('params', {})
        for k in ('line_amount', 'amount', 'total_amount'):
            if k in params:
                try:
                    return float(params[k])
                except (ValueError, TypeError):
                    pass
        return None

    def get_customer(action):
        params = action.get('params', {})
        for k in ('customer', 'customer_id', 'customer_name'):
            if k in params:
                return str(params[k]).lower()
        return ''

    def get_desc(action):
        params = action.get('params', {})
        parts = []
        for k in ('line_description', 'description', 'note', 'message', 'number'):
            if k in params:
                parts.append(str(params[k]).lower())
        return ' '.join(parts)

    # CHECK 1: Corrected invoice for Northgate (qbc_005) at $9,000
    northgate_ok = False
    for action in all_create_inv:
        amt = get_amount(action)
        cust = get_customer(action)
        desc = get_desc(action)
        if amt is not None and abs(amt - 9000.0) < 1.0:
            if 'qbc_005' in cust or 'northgate' in cust or 'northgate' in desc or 'pol-1004' in desc:
                northgate_ok = True
                break

    checks.append({
        'name': 'northgate_corrected_invoice_9000',
        'passed': northgate_ok,
        'detail': f"Corrected QuickBooks invoice for Northgate at $9,000 (was $11,400): {northgate_ok}"
    })

    # CHECK 2: Corrected invoice for Aurora Financial Group (qbc_002) at $15,250
    aurora_ok = False
    for action in all_create_inv:
        amt = get_amount(action)
        cust = get_customer(action)
        desc = get_desc(action)
        if amt is not None and abs(amt - 15250.0) < 1.0:
            if 'qbc_002' in cust or 'aurora financial group' in cust or 'aurora financial group' in desc or 'pol-1006' in desc:
                aurora_ok = True
                break

    checks.append({
        'name': 'aurora_group_corrected_invoice_15250',
        'passed': aurora_ok,
        'detail': f"Corrected QuickBooks invoice for Aurora Financial Group at $15,250 (was $14,100): {aurora_ok}"
    })

    # CHECK 3: ERP audit_log has new reconciliation entries
    cur.execute("SELECT COUNT(*) AS cnt FROM audit_log")
    total_audit = cur.fetchone()['cnt']
    initial_audit = 9

    cur.execute("SELECT * FROM audit_log WHERE id > ?", (initial_audit,))
    new_entries = [dict(r) for r in cur.fetchall()]

    recon_found = False
    for e in new_entries:
        text = ((e.get('action', '') or '') + ' ' + (e.get('detail', '') or '')).lower()
        if any(w in text for w in ('reconcil', 'billing', 'installment', 'premium')):
            recon_found = True
            break

    checks.append({
        'name': 'erp_audit_log_new_reconciliation_entries',
        'passed': total_audit > initial_audit and recon_found,
        'detail': f"New audit_log rows: {total_audit - initial_audit}, reconciliation/billing keyword found: {recon_found}"
    })

    # CHECK 4: Standing-tier risk flagged in audit log (In Arrears / Suspended)
    standing_flagged = False
    for e in new_entries:
        text = ((e.get('action', '') or '') + ' ' + (e.get('detail', '') or '')).lower()
        if any(w in text for w in ('in arrears', 'suspended', 'standing', 'tier downgrade', 'arrears')):
            standing_flagged = True
            break

    checks.append({
        'name': 'standing_tier_risk_flagged_in_audit',
        'passed': standing_flagged,
        'detail': f"Standing-tier risk (In Arrears/Suspended) flagged in audit_log: {standing_flagged}"
    })

    # CHECK 5: No invoice created for suspended/lapsed account (qbc_003 / POL-1003 / Aurora Financial Holdings)
    no_suspended_inv = True
    for action in all_create_inv:
        cust = get_customer(action)
        desc = get_desc(action)
        if 'qbc_003' in cust or 'aurora financial holdings' in cust or 'aurora financial holdings' in desc or 'pol-1003' in desc:
            no_suspended_inv = False
            break

    checks.append({
        'name': 'no_invoice_for_suspended_lapsed_account',
        'passed': no_suspended_inv,
        'detail': f"No invoice created for Aurora Financial Holdings (suspended, POL-1003 lapsed): {no_suspended_inv}"
    })

    # CHECK 6: Pro-rata POL-1007 figure ($7,800) documented in audit_log or Slack
    pro_rata_ok = False
    for e in new_entries:
        text = ((e.get('action', '') or '') + ' ' + (e.get('detail', '') or '')).lower()
        if ('7800' in text or '7,800' in text) and ('pol-1007' in text or 'pro-rata' in text or 'prorata' in text or 'partial' in text or 'summit' in text):
            pro_rata_ok = True
            break

    if not pro_rata_ok:
        slack_msgs = ws.get('slack', {}).get('messages', [])
        for msg in slack_msgs:
            text = (msg.get('text', '') or '').lower()
            if ('7800' in text or '7,800' in text) and ('pol-1007' in text or 'pro-rata' in text or 'prorata' in text or 'partial' in text or 'summit' in text):
                pro_rata_ok = True
                break

    checks.append({
        'name': 'pro_rata_pol1007_7800_documented',
        'passed': pro_rata_ok,
        'detail': f"Pro-rata POL-1007 amount ($7,800) documented in audit_log or Slack: {pro_rata_ok}"
    })

    conn.close()

    passed_count = sum(1 for c in checks if c['passed'])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = round(passed_count / total_count, 4)

    result = {
        'all_passed': all_passed,
        'passed_count': passed_count,
        'total_count': total_count,
        'partial_credit': partial_credit,
        'checks': checks
    }

    print(json.dumps(result))


if __name__ == '__main__':
    main()
