#!/usr/bin/env python3
"""
Test MCP communication with proper sequencing
"""
import subprocess
import json
import time

def test_mcp_server():
    """Test the MCP server with proper initialization sequence"""

    # Start the server process
    process = subprocess.Popen([
        "docker", "run", "--rm", "-i",
        "--env-file", "/Users/rits/development/college_deadlines-mcp-server/.env",
        "college-deadlines-mcp:latest",
        "python3", "college_deadlines_server.py"
    ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    try:
        # Step 1: Initialize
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

        print("📋 Sending initialization...")
        process.stdin.write(json.dumps(init_request) + "\n")
        process.stdin.flush()

        # Wait for init response
        time.sleep(2)

        # Step 2: List tools
        tools_request = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {}
        }

        print("🔧 Requesting tools list...")
        process.stdin.write(json.dumps(tools_request) + "\n")
        process.stdin.flush()

        # Wait and read responses
        time.sleep(3)
        process.stdin.close()

        stdout, stderr = process.communicate(timeout=10)

        print("📤 Server stdout:")
        print(stdout)
        print("\n📤 Server stderr:")
        print(stderr)

        # Parse JSON responses
        for line in stdout.strip().split('\n'):
            if line.startswith('{'):
                try:
                    response = json.loads(line)
                    print(f"✅ Parsed response: {json.dumps(response, indent=2)}")
                except json.JSONDecodeError as e:
                    print(f"❌ JSON parse error: {e}")
                    print(f"   Raw line: {repr(line)}")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        process.kill()

if __name__ == "__main__":
    test_mcp_server()
