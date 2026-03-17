#!/bin/bash
# Test script for PATCH endpoint with flat format payload

TENANT_ID="demo-tenant"
CASE_ID="654c4d1c-36c5-416b-927d-527d2c1a4157"
BASE_URL="http://localhost:8080"

echo "=================================="
echo "Testing PATCH Endpoint"
echo "=================================="
echo ""

echo "1. Creating test case..."
CREATE_RESPONSE=$(curl -s -X POST "${BASE_URL}/tenants/${TENANT_ID}/cases" \
  -H "Content-Type: application/json" \
  -d '{
    "payload": {
      "borrowers": [{
        "borrower_id": "test-123",
        "credit_score_mid": 600,
        "name": "Test User"
      }]
    }
  }')

CASE_ID=$(echo "$CREATE_RESPONSE" | python3 -c "import sys, json; print(json.load(sys.stdin).get('case_id', 'ERROR'))" 2>/dev/null || echo "ERROR")

if [ "$CASE_ID" = "ERROR" ]; then
    echo "   Using existing case ID: $CASE_ID"
else
    echo "   ✅ Case created: $CASE_ID"
fi

echo ""
echo "2. Patching with flat format (credit score = 500)..."
PATCH_RESPONSE=$(curl -s -X PATCH "${BASE_URL}/tenants/${TENANT_ID}/cases/${CASE_ID}" \
  -H "Content-Type: application/json" \
  -d '{
    "deal": {
      "purpose": "purchase",
      "occupancy": "primary",
      "property_type": "sfr",
      "state": "CA",
      "target_close_days": 30
    },
    "borrowers": [{
      "borrower_id": "51d8fc4a-1084-49d4-8f0a-6cd8f1c0c0fb",
      "is_primary": true,
      "credit_score_mid": 500,
      "citizenship": "unknown"
    }],
    "income": {
      "monthly_gross_income": "unknown"
    }
  }')

echo "   Response received"

echo ""
echo "3. Verifying credit score..."
GET_RESPONSE=$(curl -s "${BASE_URL}/tenants/${TENANT_ID}/cases/${CASE_ID}")

CREDIT_SCORE=$(echo "$GET_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('payload', {}).get('borrowers', [{}])[0].get('credit_score_mid', 'NOT FOUND'))" 2>/dev/null || echo "ERROR")

echo "   Credit score in DB: $CREDIT_SCORE"

if [ "$CREDIT_SCORE" = "500" ]; then
    echo "   ✅ SUCCESS: Credit score saved correctly!"
else
    echo "   ❌ FAILED: Credit score is $CREDIT_SCORE (expected 500)"
fi

echo ""
echo "=================================="
echo "Test Complete"
echo "=================================="

