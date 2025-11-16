#!/usr/bin/env python
"""
Test file to pull news data from Benzinga API.
Requires a .env file with BENZINGA_API_KEY set.
"""

from ast import Dict
from typing import Any


import os
import sys
import json
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Import Benzinga News class
from benzinga.news_data import News


def test_news_basic():
    """Test basic news retrieval."""
    print("=" * 60)
    print("Testing Benzinga News API - Basic News Retrieval")
    print("=" * 60)
    print()
    
    # Get API key from environment
    api_key = os.getenv("BENZINGA_API_KEY")
    
    if not api_key:
        print("✗ Error: BENZINGA_API_KEY not found in .env file")
        print("\nPlease create a .env file with the following content:")
        print("BENZINGA_API_KEY=your_api_key_here")
        return False
    
    print(f"✓ API key loaded (length: {len(api_key)} characters)")
    print()
    
    try:
        # Initialize News client
        print("Initializing News client...")
        news_client = News(api_token=api_key, log=True)
        print("✓ News client initialized successfully")
        print()
        
        # Test 1: Get latest news (default)
        print("Test 1: Fetching latest news (default parameters)...")
        try:
            result = news_client.news(pagesize=5, page=0)
            print(f"✓ Successfully retrieved news data")
            print(f"  Response: {list[Dict](result)}")
            
            if 'news' in result:
                articles = result['news']
                print(f"  Number of articles: {len(articles)}")
                if articles:
                    print(f"\n  First article preview:")
                    first = articles[0]
                    print(f"    Title: {first.get('title', 'N/A')[:80]}...")
                    print(f"    Author: {first.get('author', 'N/A')}")
                    print(f"    Created: {first.get('created', 'N/A')}")
                    print(f"    URL: {first.get('url', 'N/A')[:80]}...")
            else:
                print(f"  Full response structure: {json.dumps(result, indent=2)[:500]}...")
            print()
        except Exception as e:
            print(f"✗ Failed to fetch news: {e}")
            print(f"  Error type: {type(e).__name__}")
            return False
        
        # Test 2: Get news for a specific ticker
        print("Test 2: Fetching news for AAPL...")
        try:
            result = news_client.news(
                pagesize=3,
                page=0,
                company_tickers="AAPL",
                display_output="headline"
            )
            print(f"✓ Successfully retrieved AAPL news")
            if 'news' in result:
                articles = result['news']
                print(f"  Number of articles: {len(articles)}")
                if articles:
                    print(f"\n  Sample AAPL article:")
                    first = articles[0]
                    print(f"    Title: {first.get('title', 'N/A')[:80]}...")
            print()
        except Exception as e:
            print(f"⚠ Failed to fetch AAPL news: {e}")
            print(f"  Error type: {type(e).__name__}")
            # Don't fail the test, as this might be expected if no news available
        
        # Test 3: Get news with date range
        print("Test 3: Fetching news with date range (last 7 days)...")
        try:
            from datetime import datetime, timedelta
            date_to = datetime.now().strftime('%Y-%m-%d')
            date_from = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
            
            result = news_client.news(
                pagesize=3,
                date_from=date_from,
                date_to=date_to,
                display_output="abstract"
            )
            print(f"✓ Successfully retrieved news from {date_from} to {date_to}")
            if 'news' in result:
                articles = result['news']
                print(f"  Number of articles: {len(articles)}")
            print()
        except Exception as e:
            print(f"⚠ Failed to fetch news with date range: {e}")
            print(f"  Error type: {type(e).__name__}")
        
        print("=" * 60)
        print("✓ All tests completed!")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"✗ Error initializing News client: {e}")
        print(f"  Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        return False


def test_news_detailed():
    """Test detailed news retrieval with more options."""
    print("\n" + "=" * 60)
    print("Testing Benzinga News API - Detailed Options")
    print("=" * 60)
    print()
    
    api_key = os.getenv("BENZINGA_API_KEY")
    if not api_key:
        return False
    
    try:
        news_client = News(api_token=api_key, log=True)
        
        # Test with multiple options
        print("Fetching news with multiple filters...")
        result = news_client.news(
            pagesize=2,
            page=0,
            display_output="full",
            company_tickers="TSLA",
        )
        
        print(f"✓ Successfully retrieved detailed news")
        if 'news' in result and result['news']:
            article = result['news'][0]
            print(f"\n  Full article details:")
            print(f"    Title: {article.get('title', 'N/A')}")
            print(f"    Author: {article.get('author', 'N/A')}")
            print(f"    Created: {article.get('created', 'N/A')}")
            print(f"    Updated: {article.get('updated', 'N/A')}")
            print(f"    Teaser: {article.get('teaser', 'N/A')[:100]}...")
            print(f"    URL: {article.get('url', 'N/A')}")
            if 'stocks' in article:
                print(f"    Stocks: {article.get('stocks', [])}")
            if 'channels' in article:
                print(f"    Channels: {article.get('channels', [])}")
        
        return True
        
    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def main():
    """Run all tests."""
    # Check if python-dotenv is installed
    try:
        import dotenv
    except ImportError:
        print("✗ Error: python-dotenv is not installed")
        print("\nPlease install it using:")
        print("  pip install python-dotenv")
        print("\nOr add it to your requirements:")
        print("  pip install python-dotenv")
        return 1
    
    # Run basic tests
    if not test_news_basic():
        return 1
    
    # Run detailed tests
    test_news_detailed()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

