#!/usr/bin/env python
"""
Simple script to fetch Apple stock news and analyze sentiment using OpenAI.
"""

import os
from dotenv import load_dotenv
from benzinga.news_data import News
from benzinga.openai_parser import OpenAIParser

# Load API keys from .env file
load_dotenv()
benzinga_api_key = os.getenv("BENZINGA_API_KEY")
openai_api_key = os.getenv("OPENAI_API_KEY")

if not benzinga_api_key:
    print("Error: BENZINGA_API_KEY not found in .env file")
    print("Please create a .env file with: BENZINGA_API_KEY=your_key_here")
    exit(1)

if not openai_api_key:
    print("Error: OPENAI_API_KEY not found in .env file")
    print("Please add to .env file: OPENAI_API_KEY=your_openai_key_here")
    exit(1)

# Get tickers from .env file
tickers_str = os.getenv("TICKERS", "AAPL")  # Default to AAPL if not specified
# Support comma-separated tickers or single ticker
tickers = [ticker.strip().upper() for ticker in tickers_str.split(",") if ticker.strip()]

if not tickers:
    print("Error: No valid tickers found in .env file")
    print("Please add to .env file: TICKERS=AAPL or TICKERS=AAPL,TSLA,MSFT")
    exit(1)

# Initialize clients
news_client = News(api_token=benzinga_api_key, log=False)
parser = OpenAIParser(api_key=openai_api_key, log=False)

# Process each ticker
for ticker in tickers:
    print(f"\n{'=' * 80}")
    print(f"PROCESSING TICKER: {ticker}")
    print(f"{'=' * 80}")
    
    try:
        # Fetch latest news for the ticker
        news_data = news_client.news(
            company_tickers=ticker,
            # base_date="2025-11-16",
            pagesize=10,
            page=0
        )
        
        # news_data is a list of dictionaries
        if news_data and len(news_data) > 0:
            # Print all fetched news titles
            print(f"\n{'=' * 80}")
            print(f"FETCHED NEWS ARTICLES ({len(news_data)} total)")
            print(f"{'=' * 80}")
            for i, article in enumerate(news_data, 1):
                title = article.get('title', 'N/A')
                author = article.get('author', 'N/A')
                created = article.get('created', 'N/A')
                print(f"\n{i}. {title}")
                print(f"   Author: {author}")
                print(f"   Published: {created}")
            print(f"\n{'=' * 80}\n")
            
            # Analyze all articles
            analyses = []
            for i, article in enumerate(news_data, 1):
                article_url = article.get('url')
                article_title = article.get('title', 'N/A')
                
                if not article_url:
                    print(f"⚠️  Article {i}: Skipping - No URL found")
                    continue
                
                print(f"\n{'=' * 80}")
                print(f"ANALYZING ARTICLE {i}/{len(news_data)}")
                print(f"{'=' * 80}")
                print(f"Title: {article_title}")
                print(f"Author: {article.get('author', 'N/A')}")
                print(f"Published: {article.get('created', 'N/A')}")
                print(f"URL: {article_url}")
                print(f"\nAnalyzing sentiment...\n")
                
                try:
                    # Analyze article with OpenAI (pass title to remove content above it)
                    analysis = parser.analyze_article(article_url, ticker=ticker, title=article_title)
                    analyses.append({
                        'article_num': i,
                        'title': article_title,
                        'published': article.get('created', 'N/A'),
                        'analysis': analysis
                    })
                    
                    # Display sentiment analysis results
                    print("=" * 80)
                    print("SENTIMENT ANALYSIS RESULTS")
                    print("=" * 80)
                    print(f"\nPrimary Stock: {analysis['primary_stock']}")
                    print(f"Sentiment: {analysis['sentiment'].upper()}")
                    print(f"Confidence: {analysis['confidence']:.2%}")
                    
                    # Display time of effect with human-readable description
                    time_of_effect = analysis.get('time_of_effect', 'N/A')
                    time_descriptions = {
                        'immediate': 'Immediate (within hours/days)',
                        'short_term': 'Short-term (days to weeks)',
                        'medium_term': 'Medium-term (weeks to months)',
                        'long_term': 'Long-term (months to years)'
                    }
                    time_display = time_descriptions.get(time_of_effect, time_of_effect)
                    print(f"Time of Effect: {time_display}")
                    
                    print(f"\nReasoning:")
                    print(f"{analysis['reasoning']}")
                    
                    if analysis.get('related_stocks'):
                        print(f"\n" + "-" * 80)
                        print("RELATED STOCKS AFFECTED:")
                        print("-" * 80)
                        for stock in analysis['related_stocks']:
                            print(f"\n  {stock['ticker']}: {stock['sentiment'].upper()}")
                            if 'reasoning' in stock:
                                print(f"    Reason: {stock['reasoning']}")
                    
                    print("\n" + "=" * 80)
                    print(f"Source URL: {analysis['url']}")
                    print("=" * 80)
                    
                except Exception as e:
                    print(f"❌ Error analyzing article {i}: {e}")
                    continue
            
            # Summary of all analyses
            if analyses:
                print(f"\n\n{'=' * 80}")
                print(f"SUMMARY - ALL ANALYZED ARTICLES FOR {ticker} ({len(analyses)}/{len(news_data)})")
                print(f"{'=' * 80}")
                for item in analyses:
                    analysis = item['analysis']
                    print(f"\n{item['article_num']}. {item['title']}")
                    print(f"   Published: {item.get('published', 'N/A')}")
                    print(f"   Sentiment: {analysis['sentiment'].upper()} (Confidence: {analysis['confidence']:.2%})")
                    print(f"   Primary Stock: {analysis['primary_stock']}")
                    
                    # Display time of effect
                    time_of_effect = analysis.get('time_of_effect', 'N/A')
                    time_descriptions = {
                        'immediate': 'Immediate',
                        'short_term': 'Short-term',
                        'medium_term': 'Medium-term',
                        'long_term': 'Long-term'
                    }
                    time_display = time_descriptions.get(time_of_effect, time_of_effect)
                    print(f"   Time of Effect: {time_display}")
                    
                    if analysis.get('related_stocks'):
                        related = ', '.join([f"{s['ticker']} ({s['sentiment']})" for s in analysis['related_stocks']])
                        print(f"   Related Stocks: {related}")
                print(f"\n{'=' * 80}")
        
        else:
            print(f"No articles found for {ticker}")
            
    except Exception as e:
        print(f"❌ Error processing ticker {ticker}: {e}")
        continue

