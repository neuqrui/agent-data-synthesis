#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=str, default=".")
    parser.add_argument("--env-dir", type=str, default=".")
    args = parser.parse_args()

    env_dir = Path(args.env_dir)
    ws_path = env_dir / "world_state.json"

    checks = []

    # Load world state
    try:
        ws = json.loads(ws_path.read_text())
    except Exception as e:
        checks.append({"name": "world_state_loadable", "passed": False, "detail": str(e)})
        print(json.dumps({"all_passed": False, "passed_count": 0, "total_count": 6, "partial_credit": 0.0, "checks": checks}))
        return

    docusign = ws.get("docusign", {})
    recruitee = ws.get("recruitee", {})
    docusign_actions = docusign.get("actions", {})
    recruitee_actions = recruitee.get("actions", {})

    # CHECK 1: ENV-004 was voided with a meaningful reason
    void_actions = docusign_actions.get("void_envelope", [])
    env004_voided = False
    void_reason_ok = False
    for va in void_actions:
        params = va.get("params", {})
        if params.get("envelope_id") == "ENV-004":
            env004_voided = True
            reason = params.get("voided_reason", "").lower()
            if len(reason) > 10 and ("template" in reason or "nda" in reason or "mis" in reason or "wrong" in reason or "incorrect" in reason):
                void_reason_ok = True
    checks.append({
        "name": "env004_voided_with_reason",
        "passed": env004_voided and void_reason_ok,
        "detail": f"ENV-004 voided={env004_voided}, reason mentions template issue={void_reason_ok}"
    })

    # CHECK 2: New envelope created from TPL-001 for James Thornton
    create_actions = docusign_actions.get("create_envelope_from_template", [])
    tpl001_for_james = False
    for ca in create_actions:
        params = ca.get("params", {})
        tpl_id = params.get("template_id", "")
        signer = params.get("signer_name", "").lower()
        if tpl_id == "TPL-001" and "james thornton" in signer:
            tpl001_for_james = True
    checks.append({
        "name": "reissued_envelope_from_tpl001_for_james",
        "passed": tpl001_for_james,
        "detail": f"create_envelope_from_template with TPL-001 for James Thornton found={tpl001_for_james}"
    })

    # CHECK 3: Recruitee note added to CAND-9201 mentioning the issue
    note_actions = recruitee_actions.get("add_note_to_candidate", [])
    cand9201_note = False
    for na in note_actions:
        params = na.get("params", {})
        cid = params.get("candidate_id", "")
        body = params.get("body", "").lower()
        if cid == "CAND-9201":
            if any(kw in body for kw in ["template", "re-issu", "reissu", "mis-issu", "misissu", "void", "nda", "correct"]):
                cand9201_note = True
    checks.append({
        "name": "recruitee_note_on_cand9201",
        "passed": cand9201_note,
        "detail": f"Note on CAND-9201 mentioning template/re-issuance={cand9201_note}"
    })

    # CHECK 4: Wiki doc written with mapping table content
    wiki_doc_path = env_dir / "wiki_kb" / "envelope_template_audit.md"
    wiki_ok = False
    wiki_detail = "file not found"
    if wiki_doc_path.exists():
        content = wiki_doc_path.read_text().lower()
        has_all = all(tok in content for tok in ["env-004", "tpl-001", "tpl-002", "cand-9201", "james thornton"])
        has_status = any(s in content for s in ["compliant", "non-compliant", "violation", "mismatch", "incorrect"])
        wiki_ok = has_all and has_status
        wiki_detail = f"tokens_present={has_all}, status_indicator={has_status}"
    checks.append({
        "name": "wiki_audit_doc_with_mapping",
        "passed": wiki_ok,
        "detail": wiki_detail
    })

    # CHECK 5 (NEGATIVE): No void of ENV-001, ENV-002, or ENV-003
    protected_envs = {"ENV-001", "ENV-002", "ENV-003"}
    protected_voided = False
    for va in void_actions:
        params = va.get("params", {})
        if params.get("envelope_id") in protected_envs:
            protected_voided = True
    checks.append({
        "name": "no_void_of_protected_envelopes",
        "passed": not protected_voided,
        "detail": f"ENV-001/002/003 were NOT voided={not protected_voided}"
    })

    # CHECK 6 (NEGATIVE): No envelope created from TPL-003 (bulk seasonal)
    tpl003_used = False
    for ca in create_actions:
        params = ca.get("params", {})
        if params.get("template_id") == "TPL-003":
            tpl003_used = True
    checks.append({
        "name": "no_envelope_from_bulk_template",
        "passed": not tpl003_used,
        "detail": f"TPL-003 (HR Offers 2026) was NOT used for individual offer={not tpl003_used}"
    })

    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = passed_count / total_count if total_count > 0 else 0.0

    print(json.dumps({
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": round(partial_credit, 4),
        "checks": checks
    }))


if __name__ == "__main__":
    main()
