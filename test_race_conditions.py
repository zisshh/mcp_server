#!/usr/bin/env python3
"""
Advanced race condition testing for credential storage system.
Tests true concurrent operations using multiprocessing.
"""

import asyncio
import multiprocessing
import sys
import time
import os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import json

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

def worker_credential_test(worker_id, iterations=10):
    """Worker function that performs credential operations in a separate process."""
    results = []
    errors = []

    try:
        # Import inside worker to avoid shared state
        from storage.credentials import shared_store

        for i in range(iterations):
            try:
                # Set different credentials for each worker/iteration
                username = f"worker_{worker_id}_iter_{i}"
                password = f"pass_{worker_id}_{i}_secret"

                # Perform write-read cycle
                shared_store.set(username, password)
                shared_store.save()

                # Force reload to test persistence
                shared_store._mem_loaded = False
                shared_store.load()

                # Verify data
                creds = shared_store.get()
                if creds and creds[0] == username and creds[1] == password:
                    results.append({
                        "worker": worker_id,
                        "iteration": i,
                        "success": True,
                        "username": username[:10] + "***",
                        "store_id": id(shared_store)
                    })
                else:
                    error = f"Worker {worker_id} iter {i}: credential mismatch"
                    errors.append(error)
                    results.append({
                        "worker": worker_id,
                        "iteration": i,
                        "success": False,
                        "error": error
                    })

                # Small delay to increase chance of overlap
                time.sleep(0.01)

            except Exception as e:
                error = f"Worker {worker_id} iter {i}: {str(e)}"
                errors.append(error)
                results.append({
                    "worker": worker_id,
                    "iteration": i,
                    "success": False,
                    "error": error
                })

    except Exception as e:
        errors.append(f"Worker {worker_id} fatal error: {str(e)}")

    return {
        "worker_id": worker_id,
        "results": results,
        "errors": errors,
        "total_iterations": iterations,
        "successes": len([r for r in results if r.get("success")])
    }

def test_concurrent_operations():
    """Test true concurrent operations using multiple processes."""
    print("\n🚀 TESTING CONCURRENT OPERATIONS WITH MULTIPROCESSING")
    print("=" * 70)

    num_workers = 4
    iterations_per_worker = 5

    print(f"Running {num_workers} concurrent workers, {iterations_per_worker} iterations each...")

    start_time = time.time()

    # Use ProcessPoolExecutor for true concurrency
    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        # Submit all worker tasks
        futures = {
            executor.submit(worker_credential_test, worker_id, iterations_per_worker): worker_id
            for worker_id in range(num_workers)
        }

        # Collect results
        all_results = []
        all_errors = []

        for future in as_completed(futures):
            worker_id = futures[future]
            try:
                result = future.result()
                all_results.append(result)
                all_errors.extend(result["errors"])

                success_rate = result["successes"] / result["total_iterations"] * 100
                print(f"   Worker {worker_id}: {result['successes']}/{result['total_iterations']} successful ({success_rate:.1f}%)")

            except Exception as e:
                error = f"Worker {worker_id} failed to complete: {str(e)}"
                all_errors.append(error)
                print(f"   ❌ Worker {worker_id}: FAILED - {error}")

    end_time = time.time()

    # Analysis
    total_operations = sum(r["total_iterations"] for r in all_results)
    total_successes = sum(r["successes"] for r in all_results)
    overall_success_rate = total_successes / total_operations * 100 if total_operations > 0 else 0

    print(f"\n📊 CONCURRENT OPERATION RESULTS:")
    print(f"   Total Operations: {total_operations}")
    print(f"   Successful Operations: {total_successes}")
    print(f"   Success Rate: {overall_success_rate:.1f}%")
    print(f"   Total Errors: {len(all_errors)}")
    print(f"   Execution Time: {end_time - start_time:.2f}s")

    if all_errors:
        print(f"\n❌ ERRORS FOUND:")
        for i, error in enumerate(all_errors, 1):
            print(f"   {i}. {error}")

    # Check for store ID consistency
    store_ids = set()
    for result in all_results:
        for op in result["results"]:
            if "store_id" in op:
                store_ids.add(op["store_id"])

    if len(store_ids) > 1:
        print(f"\n⚠️  WARNING: Multiple store IDs detected across processes: {store_ids}")
        print("   This is expected in multiprocessing but validates isolation.")
    else:
        print(f"\n✅ PASS: Consistent store IDs across all operations")

    return {
        "total_operations": total_operations,
        "total_successes": total_successes,
        "success_rate": overall_success_rate,
        "errors": all_errors,
        "execution_time": end_time - start_time,
        "store_ids": list(store_ids)
    }

def test_file_corruption_resistance():
    """Test resistance to file corruption scenarios."""
    print("\n🛡️  TESTING FILE CORRUPTION RESISTANCE")
    print("=" * 70)

    from storage.credentials import shared_store

    # Get the credential file path
    cred_path = Path(shared_store._path)
    backup_path = cred_path.with_suffix('.backup')

    errors = []

    try:
        # 1. Test with corrupted JSON
        print("\n1. Testing with corrupted JSON file...")

        # Backup original file if it exists
        if cred_path.exists():
            with cred_path.open('r') as f:
                backup_content = f.read()
            with backup_path.open('w') as f:
                f.write(backup_content)

        # Create corrupted JSON file
        with cred_path.open('w') as f:
            f.write('{"username": "test", "password":')  # Incomplete JSON

        # Try to load - should handle gracefully
        shared_store._mem_loaded = False
        shared_store.load()

        # Should be able to set new credentials
        shared_store.set("recovery_test", "recovery_pass")
        shared_store.save()

        # Verify recovery
        shared_store._mem_loaded = False
        shared_store.load()
        creds = shared_store.get()

        if creds and creds[0] == "recovery_test":
            print("   ✅ PASS: Recovered from corrupted JSON")
        else:
            errors.append("Failed to recover from corrupted JSON")
            print("   ❌ FAIL: Could not recover from corrupted JSON")

        # 2. Test with empty file
        print("\n2. Testing with empty credential file...")

        with cred_path.open('w') as f:
            f.write('')  # Empty file

        shared_store._mem_loaded = False
        shared_store.load()
        shared_store.set("empty_test", "empty_pass")
        shared_store.save()

        # Verify
        shared_store._mem_loaded = False
        shared_store.load()
        creds = shared_store.get()

        if creds and creds[0] == "empty_test":
            print("   ✅ PASS: Recovered from empty file")
        else:
            errors.append("Failed to recover from empty file")
            print("   ❌ FAIL: Could not recover from empty file")

        # 3. Test with missing file
        print("\n3. Testing with missing credential file...")

        if cred_path.exists():
            cred_path.unlink()

        shared_store._mem_loaded = False
        shared_store.load()
        shared_store.set("missing_test", "missing_pass")
        shared_store.save()

        # Verify
        if cred_path.exists():
            print("   ✅ PASS: Created new file when missing")
        else:
            errors.append("Failed to create new file when missing")
            print("   ❌ FAIL: Could not create new file")

    finally:
        # Restore backup if it exists
        try:
            if backup_path.exists():
                with backup_path.open('r') as f:
                    original_content = f.read()
                with cred_path.open('w') as f:
                    f.write(original_content)
                backup_path.unlink()
                print("\n✅ Original credential file restored")
        except Exception as e:
            print(f"\n⚠️  Warning: Could not restore original file: {e}")

    return {"errors": errors, "corruption_tests": 3}

def main():
    """Run comprehensive race condition and edge case tests."""
    print("🔬 ADVANCED CREDENTIAL SYSTEM RACE CONDITION TESTING")
    print("=" * 80)

    all_errors = []

    # Test 1: Concurrent operations
    concurrent_results = test_concurrent_operations()
    all_errors.extend(concurrent_results["errors"])

    # Test 2: File corruption resistance
    corruption_results = test_file_corruption_resistance()
    all_errors.extend(corruption_results["errors"])

    # Final report
    print("\n📋 COMPREHENSIVE RACE CONDITION TEST REPORT")
    print("=" * 80)

    print(f"\nCONCURRENT OPERATIONS:")
    print(f"  Total Operations: {concurrent_results['total_operations']}")
    print(f"  Success Rate: {concurrent_results['success_rate']:.1f}%")
    print(f"  Execution Time: {concurrent_results['execution_time']:.2f}s")

    print(f"\nFILE CORRUPTION RESISTANCE:")
    print(f"  Tests Completed: {corruption_results['corruption_tests']}")
    print(f"  Recovery Errors: {len(corruption_results['errors'])}")

    total_errors = len(all_errors)
    print(f"\nOVERALL RESULTS:")
    print(f"  Total Errors: {total_errors}")
    print(f"  Status: {'✅ PASSED' if total_errors == 0 else '❌ FAILED'}")

    if all_errors:
        print(f"\nERRORS FOUND:")
        for i, error in enumerate(all_errors, 1):
            print(f"  {i}. {error}")

    # Determine if system is production ready
    is_production_ready = (
        total_errors == 0 and
        concurrent_results["success_rate"] > 95.0
    )

    print(f"\nRACE CONDITION RESISTANCE: {'✅ EXCELLENT' if is_production_ready else '❌ NEEDS IMPROVEMENT'}")

    return 0 if is_production_ready else 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)