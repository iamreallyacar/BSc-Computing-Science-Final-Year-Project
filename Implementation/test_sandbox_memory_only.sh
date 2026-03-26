#!/bin/bash

echo "=================================================="
echo "  Sandbox Memory-Only Test"
echo "=================================================="
echo ""

# Navigate to Implementation directory
cd "$(dirname "$0")"

DB_PATH="Backend/data/evaluation.db"

# Check database state before
echo "1. Checking database BEFORE sandbox test..."
BEFORE_QUESTIONS=$(sqlite3 "$DB_PATH" "SELECT COUNT(*) FROM question WHERE type='manual';")
BEFORE_TOTAL=$(sqlite3 "$DB_PATH" "SELECT COUNT(*) FROM question;")
echo "   Total questions: $BEFORE_TOTAL"
echo "   Manual questions: $BEFORE_QUESTIONS"
echo ""

# Run sandbox evaluation
echo "2. Running sandbox evaluation..."
echo "   Endpoint: POST /api/evaluate/manual"
echo "   Context: ID=1"
echo "   Question: 'What is the account deletion policy?'"
echo ""

RESPONSE=$(curl -X POST "http://localhost:8000/api/evaluate/manual?context_id=1&question_text=What%20is%20the%20account%20deletion%20policy%3F" \
  -H "Content-Type: application/json" \
  -s -w "\n%{http_code}")

HTTP_CODE=$(echo "$RESPONSE" | tail -1)
BODY=$(echo "$RESPONSE" | head -n -1)

echo "   HTTP Status: $HTTP_CODE"
echo ""

if [ "$HTTP_CODE" = "200" ]; then
    echo "3. Response received successfully!"
    echo ""
    echo "   Sample fields:"
    echo "$BODY" | python3 -m json.tool | grep -E "(answer|average_score|relevance_score)" | head -5
    echo "   ..."
    echo ""
else
    echo "   ERROR: Request failed"
    echo "   Response:"
    echo "$BODY"
    echo ""
fi

# Check database state after
echo "4. Checking database AFTER sandbox test..."
AFTER_QUESTIONS=$(sqlite3 "$DB_PATH" "SELECT COUNT(*) FROM question WHERE type='manual';")
AFTER_TOTAL=$(sqlite3 "$DB_PATH" "SELECT COUNT(*) FROM question;")
echo "   Total questions: $AFTER_TOTAL"
echo "   Manual questions: $AFTER_QUESTIONS"
echo ""

# Verify no changes
echo "=================================================="
if [ "$BEFORE_QUESTIONS" = "$AFTER_QUESTIONS" ] && [ "$BEFORE_TOTAL" = "$AFTER_TOTAL" ]; then
    echo "  ✓ SUCCESS: No database pollution detected!"
    echo "  Memory-only mode is working correctly."
else
    echo "  ✗ FAILURE: Database was modified!"
    echo "  Before: $BEFORE_TOTAL total, $BEFORE_QUESTIONS manual"
    echo "  After:  $AFTER_TOTAL total, $AFTER_QUESTIONS manual"
fi
echo "=================================================="
