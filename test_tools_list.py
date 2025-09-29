#!/usr/bin/env python3
"""
Test tools list in the MCP server
"""
import json

# Test MCP messages to check if tools are registered
test_messages = [
    # Initialize
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1.0"}
        }
    },
    # List tools
    {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {}
    }
]

# Print test sequence
for i, msg in enumerate(test_messages, 1):
    print(json.dumps(msg))
    if i < len(test_messages):
        print()  # Add delay between messages