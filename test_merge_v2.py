#!/usr/bin/env python3
import sys
sys.path.insert(0, '/Users/alikianzadeh/git/mlo-copilot')

try:
    from app.routers.cases import deep_merge
    print("✅ Import successful")

    # Test 1
    result = deep_merge({"a": 1}, {"b": 2})
    print(f"Test 1: {result}")
    assert result == {"a": 1, "b": 2}, "Test 1 failed"
    print("✅ Test 1 passed")

    # Test 2
    result = deep_merge(
        {"income": {"monthly_gross_income": 5000}},
        {"income": {"income_notes": "Updated"}}
    )
    print(f"Test 2: {result}")
    assert result == {"income": {"monthly_gross_income": 5000, "income_notes": "Updated"}}, "Test 2 failed"
    print("✅ Test 2 passed")

    # Test 3 - Credit score update
    result = deep_merge(
        {"borrowers": [{"borrower_id": "123", "credit_score_mid": 600}]},
        {"borrowers": [{"borrower_id": "123", "credit_score_mid": 500}]}
    )
    print(f"Test 3: {result}")
    print(f"Credit score: {result['borrowers'][0]['credit_score_mid']}")
    assert result["borrowers"][0]["credit_score_mid"] == 500, "Test 3 failed"
    print("✅ Test 3 passed - Credit score properly updated to 500")

    print("\n✅ All tests passed!")

except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

