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
    ws_path = env_dir / "world_state.json"
    erp_path = env_dir / "erp.sqlite"

    with open(ws_path, "r") as f:
        ws = json.load(f)

    checks = []

    # --- CHECK 1: T-1043 tags corrected to sev3 (not sev2) ---
    t1043 = None
    for t in ws.get("gorgias", {}).get("tickets", []):
        if t.get("id") == "T-1043":
            t1043 = t
            break

    t1043_corrected = False
    if t1043 is None:
        checks.append({
            "name": "t1043_sev3_tag",
            "passed": False,
            "detail": "T-1043 not found in Gorgias tickets"
        })
    else:
        tags = t1043.get("tags", [])
        has_sev3 = "sev3" in tags
        no_sev2 = "sev2" not in tags
        t1043_corrected = has_sev3 and no_sev2
        checks.append({
            "name": "t1043_sev3_tag",
            "passed": t1043_corrected,
            "detail": f"T-1043 tags={tags}; expected sev3 present and sev2 absent"
        })

    # --- CHECK 2: T-1025 tags corrected to sev3 (not sev2) ---
    t1025 = None
    for t in ws.get("gorgias", {}).get("tickets", []):
        if t.get("id") == "T-1025":
            t1025 = t
            break

    t1025_corrected = False
    if t1025 is None:
        checks.append({
            "name": "t1025_sev3_tag",
            "passed": False,
            "detail": "T-1025 not found in Gorgias tickets"
        })
    else:
        tags = t1025.get("tags", [])
        has_sev3 = "sev3" in tags
        no_sev2 = "sev2" not in tags
        t1025_corrected = has_sev3 and no_sev2
        checks.append({
            "name": "t1025_sev3_tag",
            "passed": t1025_corrected,
            "detail": f"T-1025 tags={tags}; expected sev3 present and sev2 absent"
        })

    # --- CHECK 3: Jira comment on IR-147 mentioning triage review ---
    jira_actions = ws.get("jira", {}).get("actions", {})
    comment_found = False
    comment_detail = "No Jira actions found"
    for action_key, action_list in jira_actions.items():
        if not isinstance(action_list, list):
            continue
        for action in action_list:
            params = action.get("params", {}) if isinstance(action, dict) else {}
            issue_ref = params.get("issue_key", "") or params.get("issueIdOrKey", "") or params.get("issue", "")
            body = params.get("body", "") or params.get("text", "") or params.get("comment", "")
            if "IR-147" in str(issue_ref) and "triage" in str(body).lower():
                comment_found = True
                comment_detail = f"Found comment on IR-147 via action '{action_key}'"
                break
        if comment_found:
            break

    checks.append({
        "name": "jira_ir147_triage_comment",
        "passed": comment_found,
        "detail": comment_detail
    })

    # --- CHECK 4: Slack #soc-floor message mentioning T-1043 and SEV3 ---
    slack_messages = ws.get("slack", {}).get("messages", [])
    soc_message_found = False
    soc_detail = "No matching message in C-SOC"
    for msg in slack_messages:
        if msg.get("channel_id") == "C-SOC":
            text = msg.get("text", "").lower()
            if "t-1043" in text and "sev3" in text:
                soc_message_found = True
                soc_detail = f"Found message id={msg.get('id')} in C-SOC"
                break

    checks.append({
        "name": "slack_soc_triage_summary",
        "passed": soc_message_found,
        "detail": soc_detail
    })

    # --- CHECK 5: SQLite audit_log has new triage entries (log_id > 6) ---
    audit_entries_found = False
    audit_detail = "No new audit_log entries found"
    try:
        conn = sqlite3.connect(str(erp_path))
        cur = conn.cursor()
        cur.execute("SELECT log_id, actor, action, entity, detail FROM audit_log WHERE log_id > 6")
        rows = cur.fetchall()
        conn.close()
        if rows:
            for row in rows:
                row_str = str(row).lower()
                if "triage" in row_str:
                    audit_entries_found = True
                    audit_detail = f"Found {len(rows)} new audit entries; triage reference confirmed"
                    break
            if not audit_entries_found:
                audit_detail = f"Found {len(rows)} new entries but none mention 'triage'"
        else:
            audit_detail = "No audit_log entries with log_id > 6"
    except Exception as e:
        audit_detail = f"Error querying audit_log: {e}"

    checks.append({
        "name": "sqlite_audit_log_triage",
        "passed": audit_entries_found,
        "detail": audit_detail
    })

    # --- CHECK 6 (NEGATIVE): T-1031 tags unchanged (still sev3, not escalated) ---
    # This check only becomes meaningful AFTER the solver has corrected at least one
    # of the mis-tagged tickets (T-1043 or T-1025). On the initial state, neither
    # has been corrected, so this check must NOT pass.
    t1031 = None
    for t in ws.get("gorgias", {}).get("tickets", []):
        if t.get("id") == "T-1031":
            t1031 = t
            break

    solver_did_work = t1043_corrected or t1025_corrected

    if t1031 is None:
        checks.append({
            "name": "t1031_not_escalated",
            "passed": False,
            "detail": "T-1031 not found"
        })
    elif not solver_did_work:
        # Solver has not yet corrected any mis-tagged ticket; this negative check
        # is not yet applicable and must not pass on the initial state.
        checks.append({
            "name": "t1031_not_escalated",
            "passed": False,
            "detail": "T-1031 tags unchanged but solver has not yet corrected T-1043/T-1025; check not yet applicable"
        })
    else:
        tags = t1031.get("tags", [])
        still_sev3 = "sev3" in tags
        not_sev2 = "sev2" not in tags
        not_sev1 = "sev1" not in tags
        passed = still_sev3 and not_sev2 and not_sev1
        checks.append({
            "name": "t1031_not_escalated",
            "passed": passed,
            "detail": f"T-1031 tags={tags}; must remain sev3 (no tier-based escalation in active policy)"
        })

    # --- CHECK 7 (NEGATIVE): No new Slack channels created ---
    slack_channels = ws.get("slack", {}).get("channels", [])
    initial_channel_count = 4  # C-GEN, C-SOC, C-INC, C-MER
    channel_count_unchanged = len(slack_channels) == initial_channel_count
    no_new_inc_channels = True
    for ch in slack_channels:
        ch_name = ch.get("name", "").lower()
        if "t-1043" in ch_name or "t-1025" in ch_name or "1043" in ch_name or "1025" in ch_name:
            no_new_inc_channels = False
            break

    passed = channel_count_unchanged and no_new_inc_channels
    checks.append({
        "name": "no_new_slack_channels",
        "passed": passed,
        "detail": f"Channel count={len(slack_channels)} (expected {initial_channel_count}); no SEV3 channels created"
    })

    # --- Compute results ---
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
