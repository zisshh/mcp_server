#!/usr/bin/env python3
"""
Test with proper delays between requests
"""
import json
import time
import sys

# Initialize first
init_msg = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1.0"}
    }
}

print(json.dumps(init_msg))
sys.stdout.flush()
time.sleep(2)  # Wait for initialization

# Test tools list
tools_msg = {
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/list",
    "params": {}
}

print(json.dumps(tools_msg))
sys.stdout.flush()
time.sleep(1)

# Test set credentials
creds_msg = {
    "jsonrpc": "2.0",
    "id": 3,
    "method": "tools/call",
    "params": {
        "name": "set_credentials",
        "arguments": {
            "username": "test_user",
            "password": "test_pass"
        }
    }
}

print(json.dumps(creds_msg))
sys.stdout.flush()