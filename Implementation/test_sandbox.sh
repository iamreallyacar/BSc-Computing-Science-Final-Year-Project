#!/bin/bash

echo "=== Testing Sandbox Endpoint ==="
echo ""
echo "Before: Checking database state..."
sqlite3 Backend/data/evaluation.db "SELECT COUNT(*) FROM question WHERE type='manual';" | tail -1

echo ""
echo "Sending test request to /api/evaluate/manual..."
curl -X POST "http://localhost:8000/api/evaluate/manual?context_id=1&question_text=What%20is%20the%20account%20deletion%20policy%3F" \
  -H "Content-Type: application/json" \
  -s | python -m json.tool | head -50

echo ""
echo ""
echo "After: Checking database state..."
sqlite3 Backend/data/evaluation.db "SELECT COUNT(*) FROM question WHERE type='manual';" | tail -1

echo ""
echo "=== Test Complete ==="
