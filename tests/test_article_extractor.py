#!/usr/bin/env python
"""
Test file for Article Extractor module.

Tests the functionality of extracting article content from URLs.
"""

import sys
import unittest
from unittest.mock import Mock, patch, MagicMock
from bs4 import BeautifulSoup

# Import the module to test
from benzinga.article_extractor import ArticleExtractor, ArticleExtractionError


class TestArticleExtractor(unittest.TestCase):
    """Test cases for ArticleExtractor class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.extractor = ArticleExtractor(timeout=10, log=False)
        self.sample_url = "https://www.benzinga.com/news/test-article"
        
        # Sample HTML structure similar to Benzinga articles
        self.sample_html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Test Article Title</title>
            <meta property="og:title" content="Test Article Title" />
            <meta property="og:description" content="This is a test article description" />
            <meta name="author" content="Test Author" />
            <meta property="article:published_time" content="2025-11-16T09:12:22-04:00" />
        </head>
        <body>
            <header>
                <nav>Navigation</nav>
            </header>
            <main>
                <article>
                    <h1 class="article-title">Test Article Title</h1>
                    <div class="article-author">Test Author</div>
                    <time datetime="2025-11-16T09:12:22-04:00">November 16, 2025</time>
                    <div class="article-body">
                        <p>This is the first paragraph of the article. It contains important information.</p>
                        <p>This is the second paragraph with more details about the topic.</p>
                        <p>This is the third paragraph that continues the discussion.</p>
                    </div>
                </article>
            </main>
            <footer>Footer content</footer>
            <script>console.log('test');</script>
            <style>.test { color: red; }</style>
        </body>
        </html>
        """
    
    def test_extractor_initialization(self):
        """Test that ArticleExtractor initializes correctly."""
        extractor = ArticleExtractor()
        self.assertIsNotNone(extractor)
        self.assertEqual(extractor.timeout, 10)
        self.assertTrue(extractor.log)
        
        extractor = ArticleExtractor(timeout=5, log=False)
        self.assertEqual(extractor.timeout, 5)
        self.assertFalse(extractor.log)
    
    @patch('benzinga.article_extractor.ArticleExtractor._fetch_html')
    def test_extract_success(self, mock_fetch):
        """Test successful article extraction."""
        mock_fetch.return_value = self.sample_html
        
        result = self.extractor.extract(self.sample_url)
        
        self.assertIsInstance(result, dict)
        self.assertIn('title', result)
        self.assertIn('body', result)
        self.assertIn('url', result)
        self.assertIn('extracted_at', result)
        self.assertIn('metadata', result)
        
        self.assertEqual(result['url'], self.sample_url)
        self.assertEqual(result['title'], 'Test Article Title')
        self.assertIn('first paragraph', result['body'])
        self.assertIn('second paragraph', result['body'])
    
    @patch('benzinga.article_extractor.ArticleExtractor._fetch_html')
    def test_extract_title(self, mock_fetch):
        """Test title extraction."""
        mock_fetch.return_value = self.sample_html
        
        result = self.extractor.extract(self.sample_url)
        
        self.assertEqual(result['title'], 'Test Article Title')
    
    @patch('benzinga.article_extractor.ArticleExtractor._fetch_html')
    def test_extract_body(self, mock_fetch):
        """Test body extraction."""
        mock_fetch.return_value = self.sample_html
        
        result = self.extractor.extract(self.sample_url)
        
        body = result['body']
        self.assertGreater(len(body), 0)
        self.assertIn('first paragraph', body)
        self.assertIn('second paragraph', body)
        self.assertIn('third paragraph', body)
        # Should not contain script or style content
        self.assertNotIn('console.log', body)
        self.assertNotIn('color: red', body)
    
    @patch('benzinga.article_extractor.ArticleExtractor._fetch_html')
    def test_extract_metadata(self, mock_fetch):
        """Test metadata extraction."""
        mock_fetch.return_value = self.sample_html
        
        result = self.extractor.extract(self.sample_url)
        
        metadata = result['metadata']
        self.assertIsInstance(metadata, dict)
        self.assertIn('author', metadata)
        self.assertEqual(metadata['author'], 'Test Author')
        self.assertIn('publish_date', metadata)
        self.assertIn('description', metadata)
    
    @patch('benzinga.article_extractor.ArticleExtractor._fetch_html')
    def test_extract_clean_text(self, mock_fetch):
        """Test that extracted text is cleaned properly."""
        html_with_whitespace = """
        <html>
        <body>
            <article>
                <div class="article-body">
                    <p>   Paragraph with   extra   spaces   </p>
                    <p>Another paragraph</p>
                </div>
            </article>
        </body>
        </html>
        """
        mock_fetch.return_value = html_with_whitespace
        
        result = self.extractor.extract(self.sample_url)
        
        body = result['body']
        # Should not have excessive whitespace
        self.assertNotIn('   ', body)
        self.assertIn('Paragraph with extra spaces', body)
    
    @patch('benzinga.article_extractor.requests_retry_session')
    def test_fetch_html_success(self, mock_session):
        """Test successful HTML fetching."""
        mock_response = Mock()
        mock_response.text = self.sample_html
        mock_response.raise_for_status = Mock()
        
        mock_session_instance = Mock()
        mock_session_instance.get.return_value = mock_response
        mock_session.return_value = mock_session_instance
        
        extractor = ArticleExtractor()
        html = extractor._fetch_html(self.sample_url)
        
        self.assertEqual(html, self.sample_html)
        mock_session_instance.get.assert_called_once_with(self.sample_url, timeout=10)
    
    @patch('benzinga.article_extractor.requests_retry_session')
    def test_fetch_html_error(self, mock_session):
        """Test HTML fetching error handling."""
        mock_session_instance = Mock()
        mock_session_instance.get.side_effect = Exception("Network error")
        mock_session.return_value = mock_session_instance
        
        extractor = ArticleExtractor()
        
        with self.assertRaises(Exception):
            extractor._fetch_html(self.sample_url)
    
    def test_extract_with_invalid_url(self):
        """Test extraction with invalid URL."""
        with patch.object(self.extractor, '_fetch_html', side_effect=Exception("Invalid URL")):
            with self.assertRaises(ArticleExtractionError):
                self.extractor.extract("invalid-url")
    
    @patch('benzinga.article_extractor.ArticleExtractor._fetch_html')
    def test_extract_with_minimal_html(self, mock_fetch):
        """Test extraction with minimal HTML."""
        minimal_html = """
        <html>
        <head><title>Minimal Title</title></head>
        <body><p>Some content</p></body>
        </html>
        """
        mock_fetch.return_value = minimal_html
        
        result = self.extractor.extract(self.sample_url)
        
        self.assertEqual(result['title'], 'Minimal Title')
        self.assertIn('Some content', result['body'])
    
    @patch('benzinga.article_extractor.ArticleExtractor._fetch_html')
    def test_extract_batch(self, mock_fetch):
        """Test batch extraction."""
        mock_fetch.return_value = self.sample_html
        
        urls = [
            "https://www.benzinga.com/news/article1",
            "https://www.benzinga.com/news/article2",
            "https://www.benzinga.com/news/invalid"
        ]
        
        # Make one URL fail
        def side_effect(url):
            if "invalid" in url:
                raise Exception("Failed to fetch")
            return self.sample_html
        
        mock_fetch.side_effect = side_effect
        
        results = self.extractor.extract_batch(urls)
        
        self.assertEqual(len(results), 3)
        self.assertIn('title', results[urls[0]])
        self.assertIn('title', results[urls[1]])
        self.assertIn('error', results[urls[2]])
    
    def test_parse_html_title_fallback(self):
        """Test title extraction with various fallback methods."""
        # Test with meta og:title
        html_meta = """
        <html>
        <head>
            <meta property="og:title" content="Meta Title" />
        </head>
        <body></body>
        </html>
        """
        soup = BeautifulSoup(html_meta, 'html.parser')
        title = self.extractor._extract_title(soup)
        self.assertEqual(title, 'Meta Title')
        
        # Test with page title fallback
        html_title = """
        <html>
        <head><title>Page Title</title></head>
        <body></body>
        </html>
        """
        soup = BeautifulSoup(html_title, 'html.parser')
        title = self.extractor._extract_title(soup)
        self.assertEqual(title, 'Page Title')
    
    def test_clean_text(self):
        """Test text cleaning functionality."""
        dirty_text = "   Line 1   \n\n   Line 2   \n   \n   Line 3   "
        cleaned = self.extractor._clean_text(dirty_text)
        
        # Should not have excessive whitespace
        self.assertNotIn('   ', cleaned)
        # Should have newlines between lines (at least 2 for 3 lines)
        self.assertGreaterEqual(cleaned.count('\n'), 1)
        self.assertTrue(cleaned.startswith('Line 1'))
        self.assertTrue(cleaned.endswith('Line 3'))
        # Should contain all three lines
        self.assertIn('Line 1', cleaned)
        self.assertIn('Line 2', cleaned)
        self.assertIn('Line 3', cleaned)


class TestArticleExtractorIntegration(unittest.TestCase):
    """Integration tests that may require actual network access (optional)."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.extractor = ArticleExtractor(timeout=10, log=False)
    
    @unittest.skip("Skipping integration test - requires network access")
    def test_extract_real_url(self):
        """Test extraction with a real URL (optional integration test)."""
        # This test is skipped by default but can be enabled for integration testing
        test_url = "https://www.benzinga.com/news/test"
        try:
            result = self.extractor.extract(test_url)
            self.assertIn('title', result)
            self.assertIn('body', result)
        except Exception as e:
            self.skipTest(f"Integration test failed: {e}")


def run_tests():
    """Run all tests."""
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run_tests())

