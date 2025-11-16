"""
Article Extractor Module

This module provides functionality to fetch and extract article content
from Benzinga news article URLs.
"""

import re
from datetime import datetime
from typing import Dict, Optional
from bs4 import BeautifulSoup
import requests
from .config import requests_retry_session
from .benzinga_errors import BenzingaError


class ArticleExtractionError(BenzingaError):
    """Custom error for article extraction failures."""
    pass


class ArticleExtractor:
    """
    Extracts article content from Benzinga news article URLs.
    
    This class fetches HTML content from article URLs and extracts
    the main article content including title, body text, and metadata.
    """
    
    def __init__(self, timeout: int = 10, log: bool = True):
        """
        Initialize the ArticleExtractor.
        
        Args:
            timeout: Request timeout in seconds (default: 10)
            log: Whether to enable logging (default: True)
        """
        self.timeout = timeout
        self.log = log
        self.session = requests_retry_session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def extract(self, url: str) -> Dict:
        """
        Extract article content from a given URL.
        
        Args:
            url: The URL of the article to extract
            
        Returns:
            Dictionary containing:
                - title: Article title
                - body: Main article body text
                - url: Original URL
                - extracted_at: Timestamp of extraction
                - metadata: Additional metadata (author, publish_date, etc.)
                
        Raises:
            ArticleExtractionError: If extraction fails
        """
        try:
            # Fetch HTML content
            html = self._fetch_html(url)
            
            # Parse and extract content
            result = self._parse_html(html, url)
            
            return result
            
        except requests.exceptions.RequestException as e:
            raise ArticleExtractionError(f"Failed to fetch article from URL: {url}. Error: {str(e)}")
        except Exception as e:
            raise ArticleExtractionError(f"Failed to extract article content: {str(e)}")
    
    def _fetch_html(self, url: str) -> str:
        """
        Fetch HTML content from a URL.
        
        Args:
            url: The URL to fetch
            
        Returns:
            HTML content as string
            
        Raises:
            requests.exceptions.RequestException: If request fails
        """
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.text
    
    def _parse_html(self, html: str, url: str) -> Dict:
        """
        Parse HTML and extract article content.
        
        Args:
            html: HTML content to parse
            url: Original URL of the article
            
        Returns:
            Dictionary with extracted content
        """
        soup = BeautifulSoup(html, 'html.parser')
        
        # Extract title
        title = self._extract_title(soup)
        
        # Extract body
        body = self._extract_body(soup)
        
        # Extract metadata
        metadata = self._extract_metadata(soup)
        
        return {
            'title': title,
            'body': body,
            'url': url,
            'extracted_at': datetime.utcnow().isoformat(),
            'metadata': metadata
        }
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """
        Extract article title from HTML.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            Article title as string
        """
        # Try multiple selectors for title
        title_selectors = [
            'h1.article-title',
            'h1.entry-title',
            'article h1',
            'h1',
            'title'
        ]
        
        for selector in title_selectors:
            element = soup.select_one(selector)
            if element:
                title = element.get_text(strip=True)
                if title:
                    return title
        
        # Fallback to meta title
        meta_title = soup.find('meta', property='og:title')
        if meta_title and meta_title.get('content'):
            return meta_title['content']
        
        # Last resort: use page title
        if soup.title:
            return soup.title.get_text(strip=True)
        
        return ""
    
    def _extract_body(self, soup: BeautifulSoup) -> str:
        """
        Extract main article body text from HTML.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            Article body text as string
        """
        # Try multiple selectors for article body
        body_selectors = [
            'article .article-body',
            'article .entry-content',
            'article .content',
            'div.article-body',
            'div.entry-content',
            'article',
            'main article',
            'main'
        ]
        
        for selector in body_selectors:
            element = soup.select_one(selector)
            if element:
                # Remove script and style elements
                for script in element(["script", "style", "nav", "header", "footer", "aside"]):
                    script.decompose()
                
                # Get text and clean it
                text = element.get_text(separator='\n', strip=True)
                if text and len(text) > 100:  # Ensure we have substantial content
                    return self._clean_text(text)
        
        # Fallback: try to find main content by common patterns
        main_content = soup.find('main') or soup.find('article')
        if main_content:
            for script in main_content(["script", "style", "nav", "header", "footer", "aside"]):
                script.decompose()
            text = main_content.get_text(separator='\n', strip=True)
            if text:
                return self._clean_text(text)
        
        # Last resort: try to get body content, excluding header/footer/nav
        body = soup.find('body')
        if body:
            for script in body(["script", "style", "nav", "header", "footer", "aside"]):
                script.decompose()
            text = body.get_text(separator='\n', strip=True)
            if text and len(text) > 10:  # Lower threshold for last resort
                return self._clean_text(text)
        
        return ""
    
    def _extract_metadata(self, soup: BeautifulSoup) -> Dict:
        """
        Extract additional metadata from HTML.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            Dictionary with metadata
        """
        metadata = {}
        
        # Extract author
        author = self._extract_author(soup)
        if author:
            metadata['author'] = author
        
        # Extract publish date
        publish_date = self._extract_publish_date(soup)
        if publish_date:
            metadata['publish_date'] = publish_date
        
        # Extract description/teaser
        description = self._extract_description(soup)
        if description:
            metadata['description'] = description
        
        return metadata
    
    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract author name from HTML."""
        author_selectors = [
            'meta[name="author"]',
            '.article-author',
            '.author',
            '[rel="author"]',
            'span.author',
            'div.author'
        ]
        
        for selector in author_selectors:
            element = soup.select_one(selector)
            if element:
                if element.name == 'meta':
                    author = element.get('content', '')
                else:
                    author = element.get_text(strip=True)
                if author:
                    return author
        
        return None
    
    def _extract_publish_date(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract publish date from HTML."""
        date_selectors = [
            'meta[property="article:published_time"]',
            'meta[name="publish-date"]',
            'time[datetime]',
            '.article-date',
            '.publish-date',
            'time'
        ]
        
        for selector in date_selectors:
            element = soup.select_one(selector)
            if element:
                if element.name == 'meta':
                    date = element.get('content', '')
                elif element.name == 'time':
                    date = element.get('datetime', '') or element.get_text(strip=True)
                else:
                    date = element.get_text(strip=True)
                if date:
                    return date
        
        return None
    
    def _extract_description(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract article description/teaser from HTML."""
        desc_selectors = [
            'meta[property="og:description"]',
            'meta[name="description"]',
            '.article-teaser',
            '.teaser',
            '.excerpt'
        ]
        
        for selector in desc_selectors:
            element = soup.select_one(selector)
            if element:
                if element.name == 'meta':
                    desc = element.get('content', '')
                else:
                    desc = element.get_text(strip=True)
                if desc:
                    return desc
        
        return None
    
    def _clean_text(self, text: str) -> str:
        """
        Clean extracted text by removing extra whitespace and artifacts.
        
        Args:
            text: Raw text to clean
            
        Returns:
            Cleaned text
        """
        # Split into lines first
        lines = text.split('\n')
        
        # Remove leading/trailing whitespace from each line
        lines = [line.strip() for line in lines]
        
        # Remove empty lines
        lines = [line for line in lines if line]
        
        # Clean up excessive whitespace within each line
        cleaned_lines = []
        for line in lines:
            # Replace multiple spaces with single space
            cleaned_line = re.sub(r' +', ' ', line)
            cleaned_lines.append(cleaned_line)
        
        # Join lines back together
        text = '\n'.join(cleaned_lines)
        
        return text.strip()
    
    def extract_batch(self, urls: list) -> Dict[str, Dict]:
        """
        Extract content from multiple URLs.
        
        Args:
            urls: List of URLs to extract
            
        Returns:
            Dictionary mapping URLs to extracted content (or error messages)
        """
        results = {}
        
        for url in urls:
            try:
                results[url] = self.extract(url)
            except Exception as e:
                results[url] = {
                    'error': str(e),
                    'url': url,
                    'extracted_at': datetime.utcnow().isoformat()
                }
        
        return results

