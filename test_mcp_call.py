#!/usr/bin/env python3
"""
Quick test script to call the MCP server's fetch_digital_assignments function
"""
import json
import sys

# Create MCP call JSON
mcp_call = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
        "name": "fetch_digital_assignments",
        "arguments": {}
    }
}

# Print the JSON to stdout
print(json.dumps(mcp_call))