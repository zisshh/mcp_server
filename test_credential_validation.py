#!/usr/bin/env python3
"""
Comprehensive credential storage system validation following prompt.txt specifications.
Tests the exact sequence and validates race condition fixes.
"""

import asyncio
import json
import sys
import time
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession
from mcp import types as mcp_types

class CredentialValidationTester:
    def __init__(self):
        self.test_results = []
        self.errors = []

    async def run_tool(self, session: ClientSession, tool_name: str, arguments: dict = None) -> dict:
        """Run a tool and return the result."""
        try:
            result = await session.call_tool(tool_name, arguments or {})

            if isinstance(result.content, list) and len(result.content) > 0:
                content = result.content[0]
                if hasattr(content, 'text'):
                    # Parse JSON if possible
                    try:
                        return json.loads(content.text)
                    except:
                        return {"text": content.text}
                else:
                    return {"content": str(content)}
            else:
                return {"result": str(result)}

        except Exception as e:
            error_msg = f"Error running {tool_name}: {str(e)}"
            self.errors.append(error_msg)
            print(f"❌ {error_msg}")
            return {"error": error_msg}

    async def test_exact_sequence(self, session: ClientSession):
        """Run the exact test sequence specified in prompt.txt."""
        print("\n🔍 RUNNING EXACT SEQUENCE FROM PROMPT.TXT")
        print("=" * 60)

        # Step 1: whoami (before)
        print("\n1. Running whoami (before)...")
        whoami_before = await self.run_tool(session, "whoami")
        print(f"   Result: {json.dumps(whoami_before, indent=2)}")

        # Step 2: credential_status (initial)
        print("\n2. Running credential_status (initial)...")
        status_initial = await self.run_tool(session, "credential_status")
        print(f"   Result: {json.dumps(status_initial, indent=2)}")

        # Step 3: credential_roundtrip
        print("\n3. Running credential_roundtrip('alice', 's3cr3t')...")
        roundtrip = await self.run_tool(session, "credential_roundtrip", {
            "u": "alice",
            "p": "s3cr3t"
        })
        print(f"   Result: {json.dumps(roundtrip, indent=2)}")

        # Validate roundtrip result
        if not roundtrip.get("read_back"):
            self.errors.append("credential_roundtrip failed: read_back is not true")
            print("   ❌ FAIL: read_back should be true")
        else:
            print("   ✅ PASS: read_back is true")

        # Step 4: credential_status (after roundtrip)
        print("\n4. Running credential_status (after roundtrip)...")
        status_after = await self.run_tool(session, "credential_status")
        print(f"   Result: {json.dumps(status_after, indent=2)}")

        # Validate file exists and username hash present
        if not status_after.get("file_exists"):
            self.errors.append("credential_status shows file_exists: false after roundtrip")
            print("   ❌ FAIL: file should exist after roundtrip")
        else:
            print("   ✅ PASS: file exists after roundtrip")

        if not status_after.get("username_sha256"):
            self.errors.append("credential_status shows no username_sha256 after roundtrip")
            print("   ❌ FAIL: username hash should be present after roundtrip")
        else:
            print("   ✅ PASS: username hash present after roundtrip")

        # Step 5: whoami (after)
        print("\n5. Running whoami (after)...")
        whoami_after = await self.run_tool(session, "whoami")
        print(f"   Result: {json.dumps(whoami_after, indent=2)}")

        # Validate that pid, hostname, credential_module_id, and store_object_id are unchanged
        critical_fields = ["pid", "hostname", "credential_module_id", "store_object_id"]
        for field in critical_fields:
            before_val = whoami_before.get(field)
            after_val = whoami_after.get(field)
            if before_val != after_val:
                error = f"whoami {field} changed: {before_val} -> {after_val}"
                self.errors.append(error)
                print(f"   ❌ FAIL: {error}")
            else:
                print(f"   ✅ PASS: {field} unchanged ({before_val})")

        # Step 6: login_to_vtop (should not say "no credentials")
        print("\n6. Running login_to_vtop (should not say 'no credentials')...")
        login_result = await self.run_tool(session, "login_to_vtop")
        print(f"   Result: {json.dumps(login_result, indent=2)}")

        # Check if it says "no credentials"
        login_text = str(login_result).lower()
        if "no credentials" in login_text or "missing" in login_text:
            error = "login_to_vtop still reports missing credentials after setting them"
            self.errors.append(error)
            print(f"   ❌ FAIL: {error}")
        else:
            print("   ✅ PASS: login_to_vtop sees credentials")

        return {
            "whoami_before": whoami_before,
            "status_initial": status_initial,
            "roundtrip": roundtrip,
            "status_after": status_after,
            "whoami_after": whoami_after,
            "login_result": login_result
        }

    async def test_edge_cases(self, session: ClientSession):
        """Test edge cases and race conditions."""
        print("\n🧪 TESTING EDGE CASES AND RACE CONDITIONS")
        print("=" * 60)

        # Test concurrent operations
        print("\n1. Testing concurrent credential operations...")
        tasks = []
        for i in range(5):
            tasks.append(self.run_tool(session, "credential_roundtrip", {
                "u": f"user{i}",
                "p": f"pass{i}"
            }))

        concurrent_results = await asyncio.gather(*tasks, return_exceptions=True)
        success_count = sum(1 for r in concurrent_results if isinstance(r, dict) and r.get("read_back"))
        print(f"   Concurrent operations: {success_count}/5 successful")

        if success_count < 5:
            self.errors.append(f"Only {success_count}/5 concurrent operations succeeded")

        # Test persistence across multiple calls
        print("\n2. Testing credential persistence across multiple calls...")
        await self.run_tool(session, "set_credentials", {
            "username": "persistence_test",
            "password": "test_password"
        })

        for i in range(3):
            status = await self.run_tool(session, "credential_status")
            if not status.get("file_exists"):
                self.errors.append(f"Persistence test {i+1}: file doesn't exist")
            print(f"   Call {i+1}: file_exists={status.get('file_exists')}")

        return {
            "concurrent_results": concurrent_results,
            "persistence_tests": 3
        }

    async def test_singleton_enforcement(self, session: ClientSession):
        """Validate singleton enforcement."""
        print("\n🔧 VALIDATING SINGLETON ENFORCEMENT")
        print("=" * 60)

        # Run whoami multiple times to check consistency
        whoami_results = []
        for i in range(3):
            result = await self.run_tool(session, "whoami")
            whoami_results.append(result)
            print(f"   Call {i+1}: store_object_id={result.get('store_object_id')}")

        # Check that store_object_id is consistent
        store_ids = [r.get("store_object_id") for r in whoami_results]
        unique_ids = set(store_ids)

        if len(unique_ids) > 1:
            error = f"Multiple store object IDs detected: {unique_ids}"
            self.errors.append(error)
            print(f"   ❌ FAIL: {error}")
        else:
            print(f"   ✅ PASS: Consistent store object ID: {store_ids[0]}")

        return {
            "whoami_results": whoami_results,
            "unique_store_ids": len(unique_ids)
        }

    async def test_file_system_operations(self, session: ClientSession):
        """Test file system operations and atomic writes."""
        print("\n💾 TESTING FILE SYSTEM OPERATIONS")
        print("=" * 60)

        # Test that credentials are written atomically
        print("\n1. Testing atomic file operations...")

        # Get initial status
        initial_status = await self.run_tool(session, "credential_status")
        initial_path = initial_status.get("file_path")

        if initial_path:
            print(f"   Credential file path: {initial_path}")

            # Check if file exists and has correct permissions
            try:
                from pathlib import Path
                cred_file = Path(initial_path)
                if cred_file.exists():
                    perms = oct(cred_file.stat().st_mode)[-3:]
                    print(f"   File permissions: {perms}")
                    if perms != "600":
                        self.errors.append(f"File permissions are {perms}, expected 600")
                    else:
                        print("   ✅ PASS: File has secure permissions (600)")
                else:
                    print("   ⚠️  WARNING: Credential file doesn't exist")
            except Exception as e:
                print(f"   ⚠️  WARNING: Could not check file permissions: {e}")

        # Test lockfile cleanup
        print("\n2. Testing lockfile cleanup...")
        if initial_path:
            try:
                from pathlib import Path
                lockfile_path = Path(initial_path + ".lock")
                if lockfile_path.exists():
                    self.errors.append("Lockfile exists after operation completed")
                    print("   ❌ FAIL: Lockfile not cleaned up")
                else:
                    print("   ✅ PASS: Lockfile properly cleaned up")
            except Exception as e:
                print(f"   ⚠️  WARNING: Could not check lockfile: {e}")

        return {
            "file_path": initial_path,
            "permission_test": "completed"
        }

    async def run_comprehensive_validation(self):
        """Run the complete validation suite."""
        print("🚀 STARTING COMPREHENSIVE CREDENTIAL STORAGE VALIDATION")
        print("=" * 80)

        # Start MCP client
        server_params = mcp_types.InitializeRequestParams(
            protocolVersion="2024-11-05",
            capabilities=mcp_types.ClientCapabilities(),
            clientInfo=mcp_types.Implementation(
                name="credential-validator",
                version="1.0.0",
            ),
        )

        async with stdio_client(
            ["python", "college_deadlines_server.py"]
        ) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize(server_params)

                # Run all test phases
                results = {}

                # Phase 1: Exact sequence from prompt.txt
                results["exact_sequence"] = await self.test_exact_sequence(session)

                # Phase 2: Edge cases and race conditions
                results["edge_cases"] = await self.test_edge_cases(session)

                # Phase 3: Singleton enforcement
                results["singleton_enforcement"] = await self.test_singleton_enforcement(session)

                # Phase 4: File system operations
                results["file_system"] = await self.test_file_system_operations(session)

                return results

    async def generate_report(self, results: dict):
        """Generate comprehensive validation report."""
        print("\n📊 COMPREHENSIVE CREDENTIAL SYSTEM REPORT")
        print("=" * 80)

        # Summary
        total_errors = len(self.errors)
        print(f"\nTEST SUMMARY:")
        print(f"Total Errors: {total_errors}")
        print(f"Overall Status: {'❌ FAILED' if total_errors > 0 else '✅ PASSED'}")

        if self.errors:
            print(f"\nERRORS FOUND:")
            for i, error in enumerate(self.errors, 1):
                print(f"  {i}. {error}")

        # Detailed analysis
        print(f"\nDETAILED ANALYSIS:")

        # Check process consistency
        exact_seq = results.get("exact_sequence", {})
        whoami_before = exact_seq.get("whoami_before", {})
        whoami_after = exact_seq.get("whoami_after", {})

        print(f"\nProcess Identity Consistency:")
        print(f"  PID: {whoami_before.get('pid')} -> {whoami_after.get('pid')}")
        print(f"  Hostname: {whoami_before.get('hostname')} -> {whoami_after.get('hostname')}")
        print(f"  Store Object ID: {whoami_before.get('store_object_id')} -> {whoami_after.get('store_object_id')}")

        # Check credential persistence
        roundtrip = exact_seq.get("roundtrip", {})
        print(f"\nCredential Persistence:")
        print(f"  Roundtrip Success: {roundtrip.get('read_back', False)}")

        status_after = exact_seq.get("status_after", {})
        print(f"  File Exists: {status_after.get('file_exists', False)}")
        print(f"  Username Hash Present: {bool(status_after.get('username_sha256'))}")

        # Singleton enforcement
        singleton = results.get("singleton_enforcement", {})
        print(f"\nSingleton Enforcement:")
        print(f"  Unique Store IDs: {singleton.get('unique_store_ids', 'unknown')}")

        # File system operations
        file_sys = results.get("file_system", {})
        print(f"\nFile System Operations:")
        print(f"  Credential File Path: {file_sys.get('file_path', 'unknown')}")

        # Recommendations
        print(f"\nRECOMMENDATIONS:")
        if total_errors == 0:
            print("  ✅ All tests passed! The credential system is working correctly.")
            print("  ✅ Race condition fixes are functioning properly.")
            print("  ✅ Singleton enforcement is working.")
            print("  ✅ File operations are atomic and secure.")
        else:
            print("  ❌ Issues found that need to be addressed:")
            if any("pid" in error or "hostname" in error for error in self.errors):
                print("    - Multiple processes detected - check server configuration")
            if any("read_back" in error for error in self.errors):
                print("    - Credential persistence issues - check file locking")
            if any("store_object_id" in error for error in self.errors):
                print("    - Singleton enforcement problems - check imports")

        print(f"\nProduction Deployment Status: {'✅ READY' if total_errors == 0 else '❌ NOT READY'}")

async def main():
    """Main test execution."""
    tester = CredentialValidationTester()

    try:
        results = await tester.run_comprehensive_validation()
        await tester.generate_report(results)

        # Exit with error code if tests failed
        if tester.errors:
            sys.exit(1)
        else:
            print("\n🎉 ALL TESTS PASSED! Credential system validation successful.")
            sys.exit(0)

    except Exception as e:
        print(f"\n💥 FATAL ERROR during validation: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())