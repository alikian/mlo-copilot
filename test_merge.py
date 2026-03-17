#!/usr/bin/env python3
from app.routers.cases import deep_merge

# Test case 1: Simple merge
base = {"a": 1, "b": 2}
updates = {"b": 3, "c": 4}
result = deep_merge(base, updates)
print("Test 1 - Simple merge:")
print(f"  Result: {result}")
print(f"  Expected: {{'a': 1, 'b': 3, 'c': 4}}")
print(f"  Pass: {result == {'a': 1, 'b': 3, 'c': 4}}")
print()

# Test case 2: Nested dict merge
base = {"income": {"monthly_gross_income": 5000}}
updates = {"income": {"income_notes": "Updated"}}
result = deep_merge(base, updates)
print("Test 2 - Nested dict merge:")
print(f"  Result: {result}")
print(f"  Pass: {result == {'income': {'monthly_gross_income': 5000, 'income_notes': 'Updated'}}}")
print()

# Test case 3: List replacement (borrowers with credit score)
base = {"borrowers": [{"borrower_id": "123", "credit_score_mid": 600}]}
updates = {"borrowers": [{"borrower_id": "123", "credit_score_mid": 500}]}
result = deep_merge(base, updates)
print("Test 3 - List replacement (credit score update):")
print(f"  Result: {result}")
print(f"  Credit score: {result['borrowers'][0]['credit_score_mid']}")
print(f"  Pass: {result['borrowers'][0]['credit_score_mid'] == 500}")

