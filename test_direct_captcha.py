#!/usr/bin/env python3
"""
Direct test of the Node.js captcha solver with visual debugging
This bypasses the bridge and directly calls the Node.js API for testing
"""
import os
import json
import subprocess
import asyncio

async def test_direct_captcha_solver():
    """Test the Node.js captcha solver directly with visual debugging"""

    print("🎭 Direct Visual Test of Node.js Captcha Solver")
    print("=" * 50)

    # Get credentials from environment
    username = os.getenv('VTOP_USERNAME')
    password = os.getenv('VTOP_PASSWORD')
    base_url = os.getenv('VTOP_BASE_URL', 'https://vtop.vit.ac.in')

    if not username or not password:
        print("❌ Please set environment variables:")
        print("   export VTOP_USERNAME='your_username'")
        print("   export VTOP_PASSWORD='your_password'")
        return False

    print(f"✅ Using credentials for: {username}")

    # Create the test request
    request = {
        "action": "login",
        "username": username,
        "password": password,
        "base_url": base_url
    }

    # Test the debug captcha API directly
    debug_api_path = "/Users/rits/development/college_deadlines-mcp-server/captcha_solver/debug_captcha_api.js"

    print(f"\n🚀 Testing debug captcha API...")
    print(f"   API path: {debug_api_path}")
    print(f"   Browser will open in HEADED mode for visual debugging")
    print(f"   Watch the browser window to see:")
    print(f"   - Extension loading")
    print(f"   - VTOP navigation")
    print(f"   - Captcha detection and solving")
    print(f"   - Form submission")

    try:
        # Execute the debug Node.js script
        process = await asyncio.create_subprocess_exec(
            "node", debug_api_path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd="/Users/rits/development/college_deadlines-mcp-server/captcha_solver"
        )

        # Send the request
        input_data = json.dumps(request).encode()
        stdout, stderr = await process.communicate(input=input_data)

        # Print debug output from stderr
        if stderr:
            stderr_text = stderr.decode()
            print(f"\n📺 Debug Output:")
            for line in stderr_text.split('\n'):
                if line.strip():
                    print(f"   {line}")

        # Parse the response
        if stdout:
            response_text = stdout.decode().strip()
            print(f"\n📋 Response:")
            print(f"   Raw: {response_text}")

            try:
                response = json.loads(response_text)
                print(f"\n✅ Parsed Response:")
                print(f"   Success: {response.get('success')}")
                print(f"   Message: {response.get('message')}")
                if response.get('cookies'):
                    cookies = response['cookies']
                    print(f"   Cookies: {cookies[:50]}..." if len(cookies) > 50 else f"   Cookies: {cookies}")

                return response.get('success', False)

            except json.JSONDecodeError as e:
                print(f"❌ Failed to parse JSON response: {e}")
                return False
        else:
            print("❌ No response received")
            return False

    except Exception as e:
        print(f"❌ Error running debug test: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(test_direct_captcha_solver())
    if success:
        print("\n🎉 Direct captcha solver test completed successfully!")
    else:
        print("\n💥 Direct captcha solver test failed!")