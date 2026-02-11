#!/usr/bin/env python3
"""
Test script for XML Validator API
"""

import requests
import json
from pathlib import Path


def print_separator():
    print("\n" + "=" * 80 + "\n")


def test_api(base_url="http://localhost:8000"):
    """Run comprehensive API tests"""
    
    print("🧪 XML Validator API - Test Suite")
    print_separator()
    
    # Test 1: Root endpoint
    print("TEST 1: Root endpoint")
    response = requests.get(f"{base_url}/")
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))
    print_separator()
    
    # Test 2: Health check
    print("TEST 2: Health check")
    response = requests.get(f"{base_url}/health")
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))
    print_separator()
    
    # Test 3: List schemas
    print("TEST 3: List available schemas")
    response = requests.get(f"{base_url}/schemas")
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))
    print_separator()
    
    # Test 4: Valid XML
    print("TEST 4: Validate CORRECT XML file")
    test_file = Path("test_data/valid_catalog.xml")
    if test_file.exists():
        with open(test_file, 'rb') as f:
            response = requests.post(
                f"{base_url}/validate",
                files={'file': ('valid_catalog.xml', f, 'application/xml')}
            )
        print(f"Status: {response.status_code}")
        result = response.json()
        print(f"✓ Valid: {result['is_valid']}")
        print(f"✓ Errors: {result['total_errors']}")
        print(f"✓ Schemas checked: {', '.join(result['schemas_checked'])}")
    else:
        print(f"❌ File not found: {test_file}")
    print_separator()
    
    # Test 5: Invalid XML (schema errors)
    print("TEST 5: Validate INVALID XML file (multiple schema errors)")
    test_file = Path("test_data/invalid_catalog.xml")
    if test_file.exists():
        with open(test_file, 'rb') as f:
            response = requests.post(
                f"{base_url}/validate",
                files={'file': ('invalid_catalog.xml', f, 'application/xml')}
            )
        print(f"Status: {response.status_code}")
        result = response.json()
        print(f"✗ Valid: {result['is_valid']}")
        print(f"✗ Total errors: {result['total_errors']}")
        print(f"✗ Schemas checked: {', '.join(result['schemas_checked'])}")
        print("\nFirst 5 errors:")
        for i, error in enumerate(result['errors'][:5], 1):
            print(f"  {i}. Line {error['line']}: {error['message']}")
            print(f"     Schema: {error['schema_file']}")
    else:
        print(f"❌ File not found: {test_file}")
    print_separator()
    
    # Test 6: Malformed XML
    print("TEST 6: Validate MALFORMED XML (not well-formed)")
    test_file = Path("test_data/malformed.xml")
    if test_file.exists():
        with open(test_file, 'rb') as f:
            response = requests.post(
                f"{base_url}/validate",
                files={'file': ('malformed.xml', f, 'application/xml')}
            )
        print(f"Status: {response.status_code}")
        result = response.json()
        print(f"✗ Valid: {result['is_valid']}")
        print(f"✗ Total errors: {result['total_errors']}")
        if result['errors']:
            error = result['errors'][0]
            print(f"\nError type: {error['error_type']}")
            print(f"Message: {error['message']}")
    else:
        print(f"❌ File not found: {test_file}")
    print_separator()
    
    # Test 7: Wrong file type
    print("TEST 7: Upload non-XML file (error handling)")
    response = requests.post(
        f"{base_url}/validate",
        files={'file': ('test.txt', b'Not XML', 'text/plain')}
    )
    print(f"Status: {response.status_code}")
    if response.status_code == 400:
        print("✓ Correctly rejected non-XML file")
        print(f"Error: {response.json()['detail']}")
    print_separator()
    
    print("✅ All tests completed!")


if __name__ == "__main__":
    try:
        test_api()
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API. Make sure the server is running:")
        print("   python main.py")
    except Exception as e:
        print(f"❌ Test failed: {e}")
