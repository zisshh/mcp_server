#!/usr/bin/env python3
"""
Test credential flow in the MCP server
"""
import json

# Test MCP messages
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
    # Set credentials
    {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "set_credentials",
            "arguments": {
                "username": "test_user",
                "password": "test_pass"
            }
        }
    },
    # Test login (should use stored credentials)
    {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "login_to_vtop_debug",
            "arguments": {}
        }
    }
]

# Print test sequence
for i, msg in enumerate(test_messages, 1):
    print(f"# Test {i}")
    print(json.dumps(msg))
    print()