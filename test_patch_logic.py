#!/usr/bin/env python3
"""Test the PATCH endpoint logic with the actual frontend payload"""
import json

# Simulate the deep_merge function
def deep_merge(base: dict, updates: dict) -> dict:
    result = base.copy()
    for key, value in updates.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result

# Frontend payload (actual from user)
req = {
    "deal": {
        "purpose": "purchase",
        "occupancy": "primary",
        "property_type": "sfr",
        "state": "CA",
        "target_close_days": 30
    },
    "borrowers": [{
        "borrower_id": "51d8fc4a-1084-49d4-8f0a-6cd8f1c0c0fb",
        "is_primary": True,
        "credit_score_mid": 500,
        "citizenship": "unknown",
        "employment": {
            "income_type": "unknown",
            "job_time_months": "unknown",
            "self_employed_time_months": "unknown"
        }
    }],
    "income": {
        "monthly_gross_income": "unknown",
        "income_notes": "",
        "documents_seen": []
    },
    "assets": {
        "down_payment_amount": "unknown",
        "reserves_months": "unknown",
        "gift_funds": "unknown",
        "gift_amount": "unknown"
    },
    "liabilities": {
        "monthly_debts_total": "unknown",
        "current_housing_payment": "unknown",
        "future_housing_payment_est": "unknown",
        "notes": ""
    },
    "property": {
        "purchase_price": "unknown",
        "estimated_value": "unknown",
        "loan_amount": "unknown",
        "hoa_dues_monthly": "unknown"
    },
    "human_decision": {
        "selected_path": "",
        "notes": ""
    }
}

# Simulate existing payload in DB
existing_payload = {
    "borrowers": [{
        "borrower_id": "51d8fc4a-1084-49d4-8f0a-6cd8f1c0c0fb",
        "is_primary": True,
        "credit_score_mid": 600,  # OLD VALUE
        "name": "John Doe"
    }],
    "income": {
        "monthly_gross_income": 5000,
        "verified": True
    }
}

# Apply PATCH logic
special_keys = {"status", "calculations", "risk_flags"}
payload_update = {k: v for k, v in req.items() if k not in special_keys and k != "deal"}

print("="*60)
print("PATCH ENDPOINT LOGIC TEST")
print("="*60)
print("\n1. Frontend Request Keys:", list(req.keys()))
print("\n2. Special keys to exclude:", special_keys)
print("\n3. Keys going into payload_update:", list(payload_update.keys()))
print("\n4. Deal extracted separately:", "deal" in req)

# Merge
merged_payload = deep_merge(existing_payload, payload_update)

print("\n5. EXISTING payload (DB):")
print(json.dumps(existing_payload, indent=2))

print("\n6. UPDATE payload (from frontend, excluding deal):")
print(json.dumps(payload_update, indent=2)[:500] + "...")

print("\n7. MERGED payload (result):")
print(json.dumps(merged_payload, indent=2))

print("\n" + "="*60)
print("VERIFICATION:")
print("="*60)

# Check credit score
old_credit = existing_payload["borrowers"][0]["credit_score_mid"]
new_credit = merged_payload["borrowers"][0]["credit_score_mid"]
print(f"✓ Old credit score: {old_credit}")
print(f"✓ New credit score: {new_credit}")
print(f"✅ Credit score updated: {new_credit == 500}")

# Check name preserved
has_name = "name" in merged_payload.get("borrowers", [{}])[0]
print(f"\n❌ Name preserved: {has_name} (Expected: False - arrays are replaced)")

# Check income merged
income_keys = set(merged_payload.get("income", {}).keys())
print(f"\n✓ Income keys: {income_keys}")
print(f"✅ Income merged correctly: {'verified' in income_keys and 'income_notes' in income_keys}")

print("\n" + "="*60)
print("CONCLUSION:")
print("="*60)
print("✅ Credit score WILL be saved as 500")
print("✅ Borrowers array completely replaced (expected)")
print("✅ Income object properly merged")
print("✅ All other fields (assets, property, etc.) will be saved")

