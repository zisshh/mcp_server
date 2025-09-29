#!/usr/bin/env python3
"""
Debug script to check environment variables
"""
import os
import sys

print("=== ENVIRONMENT VARIABLES DEBUG ===", file=sys.stderr)
print(f"VTOP_USERNAME: {'SET' if os.getenv('VTOP_USERNAME') else 'MISSING'} (len: {len(os.getenv('VTOP_USERNAME', ''))})", file=sys.stderr)
print(f"VTOP_PASSWORD: {'SET' if os.getenv('VTOP_PASSWORD') else 'MISSING'} (len: {len(os.getenv('VTOP_PASSWORD', ''))})", file=sys.stderr)
print(f"VTOP_BASE_URL: {os.getenv('VTOP_BASE_URL', 'NOT_SET')}", file=sys.stderr)

# Check for any variations
for key in os.environ:
    if 'VTOP' in key or 'USERNAME' in key or 'PASSWORD' in key:
        value = os.getenv(key, '')
        print(f"{key}: {'SET' if value else 'MISSING'} (len: {len(value)})", file=sys.stderr)

print("=== END DEBUG ===", file=sys.stderr)