#!/usr/bin/env python3
"""Regenerate statistics.json from current database."""
import sys
sys.path.insert(0, '.')
from Backend.data_manager import DataManager

print("Regenerating statistics.json from database...")
stats_path = DataManager.export_statistics_report(filename="statistics.json")
if stats_path:
    print(f"✓ Statistics regenerated: {stats_path}")
else:
    print("✗ Failed to generate statistics")
    sys.exit(1)
