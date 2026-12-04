#!/usr/bin/env python3
import argparse
import json
import sqlite3
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', type=str, default='')
    parser.add_argument('--env-dir', type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / "world_state.json"
    db_path = env_dir / "erp.sqlite"

    with open(ws_path, 'r') as f:
        ws = json.load(f)

    checks = []

    # --- Helper: find sheet rows by DBN ---
    all_rows = ws.get('google_sheets', {}).get('rows', [])
    row_by_dbn = {}
    for row in all_rows:
        cells = row.get('cells', {})
        dbn = cells.get('School DBN', '')
        if dbn:
            row_by_dbn[dbn] = cells

    # --- Check 1: Slack report posted in cte-program-ops with all 3 DBNs and pipe format ---
    slack_msgs = ws.get('slack', {}).get('messages', [])
    cte_channel_msgs = [m for m in slack_msgs if m.get('channel_id') == 'ch-cte']

    report_msg = None
    for msg in cte_channel_msgs:
        text = msg.get('text', '')
        if '02M135' in text and '02M507' in text and '17K705' in text and '|' in text:
            report_msg = text
            break

    checks.append({
        'name': 'slack_report_all_dbns_pipe_format',
        'passed': report_msg is not None,
        'detail': f"Found report message in ch-cte with all 3 DBNs and pipe separators: {report_msg is not None}"
    })

    # --- Check 2: Slack report contains correct status labels ---
    status_correct = False
    if report_msg:
        has_anomaly = 'Enrollment Anomaly' in report_msg or 'enrollment anomaly' in report_msg.lower()
        has_violation = 'Policy Violation' in report_msg or 'policy violation' in report_msg.lower()
        status_correct = has_anomaly and has_violation

    checks.append({
        'name': 'slack_report_status_labels',
        'passed': status_correct,
        'detail': f"Report contains both 'Enrollment Anomaly' and 'Policy Violation' labels: {status_correct}"
    })

    # --- Check 3: Sheet 02M135 Review Status = 'Enrollment Anomaly' ---
    r135 = row_by_dbn.get('02M135', {})
    status_135 = r135.get('Review Status', '').strip()
    checks.append({
        'name': 'sheet_02M135_enrollment_anomaly',
        'passed': status_135 == 'Enrollment Anomaly',
        'detail': f"02M135 Review Status = '{status_135}' (expected 'Enrollment Anomaly')"
    })

    # --- Check 4: Sheet 02M507 Review Status = 'Enrollment Anomaly' ---
    r507 = row_by_dbn.get('02M507', {})
    status_507 = r507.get('Review Status', '').strip()
    checks.append({
        'name': 'sheet_02M507_enrollment_anomaly',
        'passed': status_507 == 'Enrollment Anomaly',
        'detail': f"02M507 Review Status = '{status_507}' (expected 'Enrollment Anomaly')"
    })

    # --- Check 5: Sheet 17K705 Review Status = 'Policy Violation' ---
    r705 = row_by_dbn.get('17K705', {})
    status_705 = r705.get('Review Status', '').strip()
    checks.append({
        'name': 'sheet_17K705_policy_violation',
        'passed': status_705 == 'Policy Violation',
        'detail': f"17K705 Review Status = '{status_705}' (expected 'Policy Violation')"
    })

    # --- Check 6: Negative - SBSG spreadsheet rows remain empty (untouched) ---
    sbsg_rows = [r for r in all_rows if r.get('spreadsheet_id') == 'ss-sbsg-2026']
    sbsg_touched = any(len(r.get('cells', {})) > 0 for r in sbsg_rows)
    checks.append({
        'name': 'sbsg_spreadsheet_untouched',
        'passed': not sbsg_touched,
        'detail': f"SBSG rows with non-empty cells: {sum(1 for r in sbsg_rows if len(r.get('cells', {})) > 0)} (expected 0)"
    })

    # --- Check 7: Negative - CRM channel has no new messages (still only the original bot msg) ---
    crm_msgs = [m for m in slack_msgs if m.get('channel_id') == 'ch-crm']
    checks.append({
        'name': 'crm_channel_untouched',
        'passed': len(crm_msgs) <= 1,
        'detail': f"CRM channel message count: {len(crm_msgs)} (expected <= 1)"
    })

    # --- Compute results ---
    passed_count = sum(1 for c in checks if c['passed'])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = round(passed_count / total_count, 4) if total_count > 0 else 0.0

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
