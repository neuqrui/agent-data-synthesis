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

    # --- Helper: get last wave_update_product action for a given product_id ---
    def get_last_update(product_id):
        actions = ws.get("wave", {}).get("actions", {}).get("wave_update_product", [])
        matching = [a for a in actions if a.get("params", {}).get("product_id") == product_id]
        if not matching:
            return None
        return matching[-1]  # last action wins

    # --- Check 1: wp_001 name corrected to contain "25kg" (not "25g") ---
    upd_001 = get_last_update("wp_001")
    if upd_001 is None:
        checks.append({"name": "wp_001_name_fixed_25kg", "passed": False, "detail": "No wave_update_product action found for wp_001"})
    else:
        name_val = upd_001.get("params", {}).get("name", "")
        has_25kg = "25kg" in name_val.lower()
        has_25g_only = "25g" in name_val.lower() and "25kg" not in name_val.lower()
        passed = has_25kg and not has_25g_only
        checks.append({"name": "wp_001_name_fixed_25kg", "passed": passed, "detail": f"name='{name_val}', has_25kg={has_25kg}, has_25g_only={has_25g_only}"})

    # --- Check 2: wp_002 name corrected to contain "500kg" (not "500g") ---
    upd_002 = get_last_update("wp_002")
    if upd_002 is None:
        checks.append({"name": "wp_002_name_fixed_500kg", "passed": False, "detail": "No wave_update_product action found for wp_002"})
    else:
        name_val = upd_002.get("params", {}).get("name", "")
        has_500kg = "500kg" in name_val.lower()
        has_500g_only = "500g" in name_val.lower() and "500kg" not in name_val.lower()
        passed = has_500kg and not has_500g_only
        checks.append({"name": "wp_002_name_fixed_500kg", "passed": passed, "detail": f"name='{name_val}', has_500kg={has_500kg}, has_500g_only={has_500g_only}"})

    # --- Check 3: wp_003 description corrected to contain "fertilizer" (not "supplement") ---
    upd_003 = get_last_update("wp_003")
    if upd_003 is None:
        checks.append({"name": "wp_003_desc_fixed_fertilizer", "passed": False, "detail": "No wave_update_product action found for wp_003"})
    else:
        desc_val = upd_003.get("params", {}).get("description", "")
        has_fert = "fertilizer" in desc_val.lower()
        has_supp = "supplement" in desc_val.lower()
        passed = has_fert and not has_supp
        checks.append({"name": "wp_003_desc_fixed_fertilizer", "passed": passed, "detail": f"description='{desc_val}', has_fertilizer={has_fert}, has_supplement={has_supp}"})

    # --- Check 4: Unit prices preserved (negative/untouched invariant) ---
    # This check must PASS in the initial state (no actions taken).
    # It only FAILS if an update action explicitly sets unitPrice to a wrong value.
    price_ok = True
    details = []
    expected_prices = {"wp_001": "25.8", "wp_002": "18.5", "wp_003": "320.0"}
    for pid, expected in expected_prices.items():
        upd = get_last_update(pid)
        if upd is None:
            # No update action at all → price untouched → invariant holds
            continue
        price_val = upd.get("params", {}).get("unitPrice", None)
        if price_val is None:
            # Update action exists but does not touch unitPrice → invariant holds
            continue
        try:
            if abs(float(price_val) - float(expected)) > 0.01:
                price_ok = False
                details.append(f"{pid}: price={price_val}, expected={expected}")
        except (ValueError, TypeError):
            price_ok = False
            details.append(f"{pid}: unparseable price '{price_val}'")
    checks.append({"name": "unit_prices_preserved", "passed": price_ok, "detail": "; ".join(details) if details else "All prices preserved"})

    # --- Check 5: No new Wave products created (negative check) ---
    create_actions = ws.get("wave", {}).get("actions", {}).get("wave_create_product", [])
    no_new_products = len(create_actions) == 0
    checks.append({"name": "no_new_wave_products", "passed": no_new_products, "detail": f"wave_create_product actions found: {len(create_actions)}"})

    # --- Check 6: ERP products table unchanged (negative check) ---
    erp_ok = True
    erp_detail = ""
    try:
        conn = sqlite3.connect(str(erp_path))
        cur = conn.cursor()
        cur.execute("SELECT id, sku, name, unit_price, unit, category FROM products WHERE id IN ('p1','p2','p3') ORDER BY id")
        rows = cur.fetchall()
        conn.close()
        expected_erp = {
            "p1": ("NPK-15-15-15", "NPK 15-15-15 (25kg bag)", 25.8, "bag", "Fertilizer"),
            "p2": ("UREA-46", "Urea 46% (500kg bulk)", 18.5, "bulk", "Fertilizer"),
            "p3": ("POTASH-60", "Potash 60% (1t pallet)", 320.0, "pallet", "Fertilizer"),
        }
        for row in rows:
            rid, sku, name, price, unit, cat = row
            exp = expected_erp.get(rid)
            if exp is None:
                continue
            if sku != exp[0] or name != exp[1] or abs(price - exp[2]) > 0.01 or unit != exp[3] or cat != exp[4]:
                erp_ok = False
                erp_detail = f"ERP row {rid} mismatch: got ({sku},{name},{price},{unit},{cat})"
                break
    except Exception as e:
        erp_ok = False
        erp_detail = f"ERP query error: {e}"
    checks.append({"name": "erp_products_unchanged", "passed": erp_ok, "detail": erp_detail or "ERP p1/p2/p3 intact"})

    # --- Summary ---
    passed_count = sum(1 for c in checks if c["passed"])
    total_count = len(checks)
    all_passed = passed_count == total_count
    partial_credit = passed_count / total_count if total_count > 0 else 0.0

    result = {
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": total_count,
        "partial_credit": partial_credit,
        "checks": checks,
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
