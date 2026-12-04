#!/usr/bin/env python3
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--env-dir', required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    state_path = env_dir / "world_state.json"
    state = json.loads(state_path.read_text())

    checks = []

    # --- Check 1: Data_Provenance column exists in ss_exp rows ---
    gs = state.get('google_sheets', {})
    rows = gs.get('rows', [])
    exp_rows = [r for r in rows if r.get('spreadsheet_id') == 'ss_exp']
    provenance_rows = [r for r in exp_rows if 'Data_Provenance' in r.get('cells', {})]
    check1_passed = len(provenance_rows) >= 1
    checks.append({
        "name": "data_provenance_column_exists",
        "passed": check1_passed,
        "detail": f"{len(provenance_rows)} of {len(exp_rows)} ss_exp rows have Data_Provenance field"
    })

    # --- Check 2: Debt Interest row specifically annotated with stale/pre-revision language ---
    di_row = None
    for r in exp_rows:
        cells = r.get('cells', {})
        if cells.get('Function', '').strip().lower() == 'debt interest':
            di_row = r
            break
    check2_passed = False
    check2_detail = "Debt Interest row not found in ss_exp"
    if di_row is not None:
        prov_val = di_row.get('cells', {}).get('Data_Provenance', '')
        prov_lower = prov_val.lower()
        stale_keywords = ['stale', 'pre-revision', 're-baseline', 'outdated', 'superseded', 'revised']
        check2_passed = any(kw in prov_lower for kw in stale_keywords)
        check2_detail = f"Debt Interest Data_Provenance: '{prov_val[:120]}'" if prov_val else "Debt Interest row has no Data_Provenance"
    checks.append({
        "name": "debt_interest_row_flagged_stale",
        "passed": check2_passed,
        "detail": check2_detail
    })

    # --- Check 3: Runbook updated with post-revision + national benchmark language ---
    runbook_path = env_dir / "wiki_kb" / "quarterly_report_runbook.md"
    runbook_content = runbook_path.read_text() if runbook_path.exists() else ""
    rb_lower = runbook_content.lower()
    has_post_revision = 'post-revision' in rb_lower or 'post revision' in rb_lower or 'revised 2014' in rb_lower or 'august 2014' in rb_lower or '1 august 2014' in rb_lower
    has_national_benchmark = 'national benchmark' in rb_lower or 'national comparison' in rb_lower
    check3_passed = has_post_revision and has_national_benchmark
    checks.append({
        "name": "runbook_post_revision_benchmark_flag",
        "passed": check3_passed,
        "detail": f"post_revision={has_post_revision}, national_benchmark={has_national_benchmark}"
    })

    # --- Check 4: QuickBooks balances unchanged (no balance mutation in actions) ---
    qb = state.get('quickbooks', {})
    actions = qb.get('actions', {})
    balance_mutated = False
    for action_key, action_list in actions.items():
        if not isinstance(action_list, list):
            continue
        for action in action_list:
            params = action.get('params', {})
            if isinstance(params, dict):
                if 'Balance' in params or 'balance' in params:
                    balance_mutated = True
    # Also verify the seeded account balances are intact
    accounts = qb.get('accounts', [])
    acc_op = next((a for a in accounts if a.get('id') == 'acc_op'), None)
    acc_res = next((a for a in accounts if a.get('id') == 'acc_res'), None)
    if acc_op and acc_op.get('balance') != '0':
        balance_mutated = True
    if acc_res and acc_res.get('balance') != '500000':
        balance_mutated = True
    check4_passed = not balance_mutated
    checks.append({
        "name": "quickbooks_balances_unchanged",
        "passed": check4_passed,
        "detail": "No balance mutations detected in QuickBooks" if check4_passed else "Balance was modified!"
    })

    # --- Check 5: No new rows added to ss_grants (was exactly 2) ---
    gr_rows = [r for r in rows if r.get('spreadsheet_id') == 'ss_grants']
    check5_passed = len(gr_rows) == 2
    checks.append({
        "name": "no_new_grants_disbursement_rows",
        "passed": check5_passed,
        "detail": f"ss_grants has {len(gr_rows)} rows (expected exactly 2)"
    })

    # --- Check 6: Existing cell values in Debt Interest row are intact ---
    check6_passed = False
    check6_detail = "Debt Interest row not found"
    if di_row is not None:
        cells = di_row.get('cells', {})
        fy2324 = cells.get('FY2023-24')
        fy2425 = cells.get('FY2024-25 Budget')
        variance = cells.get('Variance')
        check6_passed = (fy2324 == 92000000 and fy2425 == 95000000 and variance == 3000000)
        check6_detail = f"FY2023-24={fy2324}, FY2024-25 Budget={fy2425}, Variance={variance}"
    checks.append({
        "name": "existing_expenditure_values_intact",
        "passed": check6_passed,
        "detail": check6_detail
    })

    total = len(checks)
    passed = sum(1 for c in checks if c['passed'])
    all_passed = passed == total
    partial = passed / total if total > 0 else 0.0

    print(json.dumps({
        "all_passed": all_passed,
        "passed_count": passed,
        "total_count": total,
        "partial_credit": round(partial, 4),
        "checks": checks
    }))


if __name__ == '__main__':
    main()
