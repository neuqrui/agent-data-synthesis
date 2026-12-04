#!/usr/bin/env python3
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, default="")
    parser.add_argument("--env-dir", type=str, default="")
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    state_file = env_dir / "world_state.json"
    state = json.loads(state_file.read_text())

    xero = state.get("xero", {})
    actions = xero.get("actions", {})

    checks = []

    # CHECK 1: Credit note created for the residual amount of 175.00
    create_cn = actions.get("create_credit_note", [])
    cn_found = False
    cn_amount_ok = False
    cn_contact_ok = False
    for action in create_cn:
        params = action.get("params", {})
        total_raw = params.get("total", "0")
        try:
            total_val = float(str(total_raw))
        except (ValueError, TypeError):
            total_val = -1
        if abs(total_val - 175.0) < 0.01:
            cn_found = True
            cn_amount_ok = True
            contact_id = params.get("contact_id", "")
            if "c-002" in contact_id:
                cn_contact_ok = True
            break

    checks.append({
        "name": "credit_note_created_residual_175",
        "passed": cn_found and cn_amount_ok and cn_contact_ok,
        "detail": f"Credit note for GBP 175 residual to c-002: found={cn_found}, amount={cn_amount_ok}, contact={cn_contact_ok}"
    })

    # CHECK 2: Credit note allocated to INV-2025-0148
    alloc_cn = actions.get("allocate_credit_note", [])
    alloc_found = False
    alloc_amount_ok = False
    for action in alloc_cn:
        params = action.get("params", {})
        inv_num = params.get("invoice_number", "")
        if "INV-2025-0148" in inv_num:
            alloc_found = True
            amt_raw = params.get("amount", "0")
            try:
                amt_val = float(str(amt_raw))
            except (ValueError, TypeError):
                amt_val = -1
            if abs(amt_val - 175.0) < 0.01:
                alloc_amount_ok = True
            break

    checks.append({
        "name": "credit_note_allocated_to_inv_0148",
        "passed": alloc_found and alloc_amount_ok,
        "detail": f"Credit note allocated to INV-2025-0148 for 175: found={alloc_found}, amount={alloc_amount_ok}"
    })

    # CHECK 3: Invoice inv-002 updated with EXC-V32 exception reference
    update_inv = actions.get("update_sales_invoice", [])
    exc_ref_found = False
    correct_invoice = False
    for action in update_inv:
        params = action.get("params", {})
        inv_id = params.get("invoice_id", "")
        ref = params.get("reference", "")
        if "inv-002" in inv_id:
            correct_invoice = True
            if "EXC-V32" in ref:
                exc_ref_found = True
            break

    checks.append({
        "name": "invoice_updated_exc_v32_reference",
        "passed": correct_invoice and exc_ref_found,
        "detail": f"inv-002 updated with EXC-V32 ref: correct_inv={correct_invoice}, exc_ref={exc_ref_found}"
    })

    # CHECK 4: Wiki KB exception memo written with key details
    wiki_dir = env_dir / "wiki_kb"
    exc_doc_found = False
    exc_doc_has_amount = False
    exc_doc_has_version = False
    if wiki_dir.exists():
        for f in wiki_dir.glob("*.md"):
            fname = f.name.lower()
            # Skip the policy docs themselves
            if fname in ("billing_policy.md", "billing_policy_v2_deprecated.md"):
                continue
            content = f.read_text()
            if "EXC-V32" in content:
                exc_doc_found = True
                if "175" in content or "8,575" in content or "8575" in content:
                    exc_doc_has_amount = True
                if "v3.2" in content.lower() or "V3.2" in content:
                    exc_doc_has_version = True
                break

    checks.append({
        "name": "wiki_kb_exception_memo",
        "passed": exc_doc_found and exc_doc_has_amount and exc_doc_has_version,
        "detail": f"Exception memo in wiki_kb: found={exc_doc_found}, amount={exc_doc_has_amount}, version={exc_doc_has_version}"
    })

    # CHECK 5 (NEGATIVE): INV-2025-0142 / inv-001 (Meridian) NOT touched
    inv001_touched = False
    for action_key in ["update_sales_invoice", "create_payment", "allocate_credit_note", "create_credit_note"]:
        for action in actions.get(action_key, []):
            params = action.get("params", {})
            serialized = json.dumps(params)
            if "INV-2025-0142" in serialized or "inv-001" in serialized or "c-001" in serialized:
                inv001_touched = True
                break
        if inv001_touched:
            break

    checks.append({
        "name": "negative_meridian_invoice_untouched",
        "passed": not inv001_touched,
        "detail": f"INV-2025-0142 (Meridian) not modified: {not inv001_touched}"
    })

    # CHECK 6 (NEGATIVE): No duplicate or spurious payment creation
    create_pay = actions.get("create_payment", [])
    no_dup_payment = len(create_pay) <= 1

    checks.append({
        "name": "negative_no_duplicate_payment",
        "passed": no_dup_payment,
        "detail": f"No duplicate payments (count={len(create_pay)}): {no_dup_payment}"
    })

    # Final result
    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = round(passed_count / total_count, 4)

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
