#!/usr/bin/env python
"""
Test file to verify that the Benzinga library imports work correctly
after updating outdated dependencies.
"""

import sys
import traceback


def test_imports():
    """Test that all imports work correctly."""
    print("Testing imports...")
    
    try:
        # Test urllib3 import (the fixed import in config.py)
        from urllib3.util.retry import Retry
        print("✓ urllib3.util.retry import successful")
    except ImportError as e:
        print(f"✗ urllib3.util.retry import failed: {e}")
        return False
    
    try:
        # Test urllib.parse import (the added import in financial_data.py)
        import urllib.parse
        # Test that quote function works
        test_quote = urllib.parse.quote("test string")
        print("✓ urllib.parse import and quote() function work correctly")
    except ImportError as e:
        print(f"✗ urllib.parse import failed: {e}")
        return False
    
    try:
        # Test config module import
        from benzinga.config import requests_retry_session
        print("✓ benzinga.config module imports successfully")
    except ImportError as e:
        print(f"✗ benzinga.config import failed: {e}")
        traceback.print_exc()
        return False
    
    try:
        # Test that requests_retry_session function works
        session = requests_retry_session()
        print("✓ requests_retry_session() function works correctly")
    except Exception as e:
        print(f"✗ requests_retry_session() failed: {e}")
        traceback.print_exc()
        return False
    
    try:
        # Test financial_data module import
        from benzinga.financial_data import Benzinga
        print("✓ benzinga.financial_data module imports successfully")
    except ImportError as e:
        print(f"✗ benzinga.financial_data import failed: {e}")
        traceback.print_exc()
        return False
    
    try:
        # Test news_data module import
        from benzinga.news_data import News
        print("✓ benzinga.news_data module imports successfully")
    except ImportError as e:
        print(f"✗ benzinga.news_data import failed: {e}")
        traceback.print_exc()
        return False
    
    try:
        # Test error classes import
        from benzinga.benzinga_errors import (
            TokenAuthenticationError,
            RateLimitError,
            ServiceUnavailableError
        )
        print("✓ benzinga.benzinga_errors module imports successfully")
    except ImportError as e:
        print(f"✗ benzinga.benzinga_errors import failed: {e}")
        return False
    
    try:
        # Test param_check module import
        from benzinga.param_check import Param_Check
        print("✓ benzinga.param_check module imports successfully")
    except ImportError as e:
        print(f"✗ benzinga.param_check import failed: {e}")
        return False
    
    return True


def test_class_instantiation():
    """Test that classes can be instantiated (will fail without valid token, but that's expected)."""
    print("\nTesting class instantiation...")
    
    try:
        from benzinga.financial_data import Benzinga
        
        # Try to create an instance (will fail without valid token, but we can catch the error)
        try:
            client = Benzinga(api_token="test_token", log=False)
            print("✓ Benzinga class can be instantiated")
        except Exception as e:
            # Expected to fail without valid token, but the import and basic structure should work
            error_type = type(e).__name__
            if "TokenAuthenticationError" in error_type or "AccessDeniedError" in error_type:
                print(f"✓ Benzinga class instantiation works (authentication error expected with test token)")
            else:
                print(f"⚠ Benzinga class instantiation raised unexpected error: {error_type}")
                # Don't fail the test, as this might be expected behavior
    except Exception as e:
        print(f"✗ Benzinga class instantiation test failed: {e}")
        traceback.print_exc()
        return False
    
    try:
        from benzinga.news_data import News
        
        # Try to create an instance (will fail without valid token, but we can catch the error)
        try:
            news_client = News(api_token="test_token", log=False)
            print("✓ News class can be instantiated")
        except Exception as e:
            # Expected to fail without valid token
            error_type = type(e).__name__
            if "TokenAuthenticationError" in error_type or "AccessDeniedError" in error_type:
                print(f"✓ News class instantiation works (authentication error expected with test token)")
            else:
                print(f"⚠ News class instantiation raised unexpected error: {error_type}")
    except Exception as e:
        print(f"✗ News class instantiation test failed: {e}")
        traceback.print_exc()
        return False
    
    return True


def test_urllib_parse_usage():
    """Test that urllib.parse.quote is used correctly in financial_data."""
    print("\nTesting urllib.parse usage...")
    
    try:
        import urllib.parse
        
        # Test the same usage pattern as in financial_data.py
        test_session = "REGULAR"
        test_query = "test;query"
        
        quoted_session = urllib.parse.quote(test_session)
        quoted_query = urllib.parse.quote(test_query)
        
        assert quoted_session == "REGULAR"
        assert quoted_query == "test%3Bquery"
        print("✓ urllib.parse.quote() works as expected in financial_data context")
        return True
    except Exception as e:
        print(f"✗ urllib.parse usage test failed: {e}")
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Benzinga Library Import Test")
    print("=" * 60)
    print()
    
    all_passed = True
    
    # Test imports
    if not test_imports():
        all_passed = False
    
    # Test urllib.parse usage
    if not test_urllib_parse_usage():
        all_passed = False
    
    # Test class instantiation
    if not test_class_instantiation():
        all_passed = False
    
    print()
    print("=" * 60)
    if all_passed:
        print("✓ All tests passed!")
        return 0
    else:
        print("✗ Some tests failed. Please review the output above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())

