#!/usr/bin/env python3
"""
Test script to verify MCP Gateway integration with the college deadlines server
"""
import subprocess
import json
import sys
import os

def test_mcp_gateway():
    """Test the MCP server through Docker MCP Gateway"""
    try:
        # Test basic MCP initialization
        init_request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {
                    "name": "test-client",
                    "version": "1.0.0"
                }
            }
        }

        print("🧪 Testing MCP Gateway integration...")
        print("📋 Sending initialization request...")

        # Send to MCP Gateway
        process = subprocess.Popen([
            "docker", "run", "-i", "--rm",
            "--env-file", "/Users/rits/development/college_deadlines-mcp-server/.env",
            "-v", "/var/run/docker.sock:/var/run/docker.sock",
            "-v", "/Users/rits/.docker/mcp:/mcp",
            "docker/mcp-gateway",
            "--catalog=/mcp/catalogs/college-deadlines-catalog.yaml",
            "--transport=stdio"
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        # Send initialization
        stdout, stderr = process.communicate(input=json.dumps(init_request) + "\n")

        print(f"📤 Response: {stdout}")
        if stderr:
            print(f"❌ Errors: {stderr}")

        return process.returncode == 0

    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

if __name__ == "__main__":
    success = test_mcp_gateway()
    sys.exit(0 if success else 1)