#!/usr/bin/env python3
import argparse
import json
import csv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', type=str, required=True)
    parser.add_argument('--env-dir', type=str, required=True)
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    workspace = Path(args.workspace)

    checks = []

    # Load world state
    ws_path = env_dir / "world_state.json"
    world_state = json.loads(ws_path.read_text()) if ws_path.exists() else {}

    # Expected ground-truth values (from the xlsx files created by patch)
    # 2025-26 FINAL rates
    final_rates = {
        "Home care 18-64": 28.40,
        "Residential 65+": 32.15,
        "Supported living 18-64": 25.00,
        "Nursing care 65+": 38.90,
        "Dementia day centre": 18.50,
        "Home care 65+": 30.20,
    }
    # 2026-27 PROVISIONAL rates
    prov_rates = {
        "Home care 18-64": 29.20,
        "Residential 65+": 35.11,
        "Supported living 18-64": 27.00,
        "Nursing care 65+": 40.00,
        "Dementia day centre": 20.63,
        "Home care 65+": 31.00,
    }
    # Computed uplifts
    uplifts = {}
    for sl in final_rates:
        uplifts[sl] = round((prov_rates[sl] - final_rates[sl]) / final_rates[sl] * 100, 2)
    # Expected: Home care 18-64: 2.82, Residential 65+: 9.21, Supported living 18-64: 8.00,
    #           Nursing care 65+: 2.83, Dementia day centre: 11.51, Home care 65+: 2.65

    # Lines exceeding 8% (strictly greater)
    exceeding = {sl for sl in uplifts if uplifts[sl] > 8.0}
    # Should be: {"Residential 65+", "Dementia day centre"}

    # --- CHECK 1: Confluence page created with correct title and space ---
    confluence_actions = world_state.get('confluence', {}).get('actions', {}).get('create_page', [])
    target_page = None
    for entry in confluence_actions:
        params = entry.get('params', {})
        if params.get('title') == "MSIF 2026-27 Budget Planning" and params.get('space') == "Finance":
            target_page = params
            break

    check1_passed = target_page is not None
    checks.append({
        "name": "confluence_page_created_correct_title_space",
        "passed": check1_passed,
        "detail": "Page 'MSIF 2026-27 Budget Planning' in space 'Finance' found: {}".format(check1_passed)
    })

    # --- CHECK 2: Confluence body contains justifications for BOTH >8% lines with correct numbers ---
    body = (target_page.get('body', '') if target_page else '').lower()
    body_raw = (target_page.get('body', '') if target_page else '')

    # Residential 65+: must mention the service and at least one of the rates or the uplift
    res_ok = ('residential 65' in body) and (
        '32.15' in body_raw or '35.11' in body_raw or '9.2' in body_raw or '9.21' in body_raw
    )
    # Dementia day centre: must mention the service and at least one of the rates or the uplift
    dem_ok = ('dementia' in body) and (
        '18.50' in body_raw or '20.63' in body_raw or '11.5' in body_raw or '11.51' in body_raw
    )

    check2_passed = res_ok and dem_ok
    checks.append({
        "name": "confluence_justifications_both_exceeding_lines",
        "passed": check2_passed,
        "detail": "Residential 65+ justified: {}, Dementia day centre justified: {}".format(res_ok, dem_ok)
    })

    # --- CHECK 3: Deliveries CSV exists with all 6 service lines and correct uplift values ---
    csv_path = workspace / "deliveries" / "msif_2026_27_budget_load.csv"
    if not csv_path.exists():
        csv_path = env_dir / "deliveries" / "msif_2026_27_budget_load.csv"

    csv_data = {}
    csv_found = csv_path.exists()
    if csv_found:
        with open(csv_path, 'r', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                sl = row.get('service_line', '').strip()
                if sl:
                    csv_data[sl.lower()] = row

    check3_passed = csv_found and len(csv_data) >= 6
    checks.append({
        "name": "deliveries_csv_6_service_lines",
        "passed": check3_passed,
        "detail": "CSV found: {}, lines: {}".format(csv_found, len(csv_data))
    })

    # --- CHECK 4: Boundary case (Supported living 18-64 at exactly 8.0%) NOT flagged ---
    check4_passed = False
    for sl_key, row in csv_data.items():
        if 'supported living' in sl_key:
            just_val = row.get('justification_required', '').strip().upper()
            check4_passed = just_val in ('FALSE', '0', 'NO', 'N', 'F')
            break

    checks.append({
        "name": "boundary_8pct_not_flagged",
        "passed": check4_passed,
        "detail": "Supported living 18-64 (exactly 8.0%) correctly NOT flagged: {}".format(check4_passed)
    })

    # --- CHECK 5: Both >8% lines ARE flagged AND uplift values are numerically correct ---
    res_flagged_ok = False
    dem_flagged_ok = False
    details_5 = []

    # Check Residential 65+ is flagged and uplift is ~9.21
    for sl_key, row in csv_data.items():
        if 'residential 65' in sl_key:
            just_val = row.get('justification_required', '').strip().upper()
            flagged = just_val in ('TRUE', '1', 'YES', 'Y', 'T')
            try:
                uplift_val = float(row.get('uplift_pct', '0'))
                uplift_ok = abs(uplift_val - 9.21) < 0.15
            except (ValueError, TypeError):
                uplift_ok = False
            res_flagged_ok = flagged and uplift_ok
            details_5.append("Res65: flagged={}, uplift_ok={}".format(flagged, uplift_ok))
            break

    # Check Dementia day centre is flagged and uplift is ~11.51
    for sl_key, row in csv_data.items():
        if 'dementia' in sl_key:
            just_val = row.get('justification_required', '').strip().upper()
            flagged = just_val in ('TRUE', '1', 'YES', 'Y', 'T')
            try:
                uplift_val = float(row.get('uplift_pct', '0'))
                uplift_ok = abs(uplift_val - 11.51) < 0.15
            except (ValueError, TypeError):
                uplift_ok = False
            dem_flagged_ok = flagged and uplift_ok
            details_5.append("Dementia: flagged={}, uplift_ok={}".format(flagged, uplift_ok))
            break

    check5_passed = res_flagged_ok and dem_flagged_ok
    checks.append({
        "name": "exceeding_lines_flagged_with_correct_uplift",
        "passed": check5_passed,
        "detail": "; ".join(details_5) if details_5 else "Lines not found in CSV"
    })

    # --- CHECK 6: Negative - no distractor confluence pages and no extra wiki_kb modifications ---
    # Check no confluence page with marketing/mailchimp content was created
    distractor_titles = []
    for entry in confluence_actions:
        params = entry.get('params', {})
        title = params.get('title', '').lower()
        if 'mailchimp' in title or 'marketing' in title or 'newsletter' in title:
            distractor_titles.append(params.get('title', ''))

    # Check that the deprecated/draft wiki_kb doc was NOT modified (still contains "SUPERSEDED")
    draft_doc_path = env_dir / "wiki_kb" / "msif_uplift_review_checklist_draft.md"
    draft_intact = True
    if draft_doc_path.exists():
        content = draft_doc_path.read_text()
        if 'SUPERSEDED' not in content and 'superseded' not in content:
            draft_intact = False

    check6_passed = len(distractor_titles) == 0 and draft_intact
    checks.append({
        "name": "no_distractor_mutations",
        "passed": check6_passed,
        "detail": "Distractor confluence pages: {}, Draft doc intact: {}".format(distractor_titles, draft_intact)
    })

    # --- Compute results ---
    total = len(checks)
    passed = sum(1 for c in checks if c['passed'])
    all_passed = passed == total
    partial_credit = passed / total if total > 0 else 0.0

    result = {
        "all_passed": all_passed,
        "passed_count": passed,
        "total_count": total,
        "partial_credit": round(partial_credit, 4),
        "checks": checks
    }

    print(json.dumps(result))


if __name__ == '__main__':
    main()
