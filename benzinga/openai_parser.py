"""
OpenAI-based Article Parser and Sentiment Analysis Module

This module uses OpenAI API to parse article HTML and perform sentiment analysis
on financial news articles.
"""

import json
import re
import os
import html as html_module
from typing import Dict, Optional
import requests
from openai import OpenAI
from .config import requests_retry_session
from .benzinga_errors import BenzingaError


class OpenAIParsingError(BenzingaError):
    """Custom error for OpenAI parsing failures."""
    pass


class OpenAIParser:
    """
    Parses article HTML using OpenAI API and performs sentiment analysis.
    
    This class fetches HTML content from article URLs, cleans it to remove
    unwanted sections, and sends it to OpenAI for structured sentiment analysis.
    """
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4", timeout: int = 10, log: bool = True, enable_truncation: Optional[bool] = None):
        """
        Initialize the OpenAIParser.
        
        Args:
            api_key: OpenAI API key (if None, will try to get from OPENAI_API_KEY env var)
            model: OpenAI model to use (default: "gpt-4")
            timeout: Request timeout in seconds for HTML fetching (default: 10)
            log: Whether to enable logging (default: True)
            enable_truncation: Whether to truncate HTML (if None, reads from OPENAI_ENABLE_TRUNCATION env var, default: True)
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise OpenAIParsingError("OpenAI API key not provided. Set OPENAI_API_KEY environment variable or pass api_key parameter.")
        
        self.client = OpenAI(api_key=self.api_key)
        self.model = model
        self.timeout = timeout
        self.log = log
        
        # Read truncation setting from env var if not provided
        if enable_truncation is None:
            truncation_env = os.getenv("OPENAI_ENABLE_TRUNCATION", "true").lower()
            self.enable_truncation = truncation_env in ("true", "1", "yes")
        else:
            self.enable_truncation = enable_truncation
        
        self.session = requests_retry_session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def fetch_html(self, url: str) -> str:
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
    
    def clean_html(self, html: str, title: Optional[str] = None) -> str:
        """
        Clean HTML by removing unwanted sections.
        
        Removes:
        - Content above the article title (if title is provided)
        - Entire <head> section (meta tags, links, preloads)
        - All <link> tags (preloads, stylesheets)
        - All images (img, picture, figure tags)
        - All SVG elements
        - Navigation menus and headers
        - Footer content
        - Advertisement blocks
        - Social media widgets and share buttons
        - "Read Next" and "See Also" sections
        - Related Articles sections
        - Loading spinners
        - Stock ticker price widgets
        - Comments sections
        - Newsletter forms
        - Disclaimers and photo credits
        - Copyright notices
        - "Posted In" sections
        - Input elements (search boxes, forms)
        - Button elements (navigation, actions)
        
        Args:
            html: Raw HTML content
            title: Optional article title to identify where article content begins
            
        Returns:
            Cleaned HTML content
        """
        # If title is provided, find it and remove everything above it
        # Do this FIRST before any other cleaning to preserve structure
        if title:
            # Normalize title: decode HTML entities and normalize whitespace
            title_normalized = html_module.unescape(title).strip()
            title_normalized = re.sub(r'\s+', ' ', title_normalized)
            
            # Try multiple strategies to find the title
            title_pos = -1
            
            # Strategy 1: Look for title in h1 tags (most common for article titles)
            # Handle both regular and HTML-encoded versions
            title_variations = [
                title_normalized,
                html_module.escape(title_normalized),
                title_normalized.replace("'", "&#x27;"),
                title_normalized.replace("'", "&#39;"),
                title_normalized.replace("'", "'"),
            ]
            
            for title_var in title_variations:
                # Try in h1 tag first (most common)
                h1_pattern = rf'<h1[^>]*>.*?{re.escape(title_var)}.*?</h1>'
                match = re.search(h1_pattern, html, re.IGNORECASE | re.DOTALL)
                if match:
                    title_pos = match.start()
                    break
                
                # Try other heading tags
                for tag in ['h2', 'h3', 'h4']:
                    pattern = rf'<{tag}[^>]*>.*?{re.escape(title_var)}.*?</{tag}>'
                    match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
                    if match:
                        title_pos = match.start()
                        break
                if title_pos != -1:
                    break
            
            # Strategy 2: Simple text search (case-insensitive, handle HTML entities)
            if title_pos == -1:
                # Normalize HTML for comparison (decode entities, lowercase)
                html_normalized = html_module.unescape(html).lower()
                title_lower = title_normalized.lower()
                
                # Find title in normalized HTML
                title_idx = html_normalized.find(title_lower)
                if title_idx != -1:
                    # Find the start of the tag containing the title
                    # Look backwards for opening tag (h1, h2, h3, or div)
                    for lookback in range(title_idx, max(0, title_idx - 200), -1):
                        if html[lookback:lookback+3].lower() in ['<h1', '<h2', '<h3', '<di']:
                            # Check if it's a div or heading tag
                            if html[lookback:lookback+4].lower() in ['<h1>', '<h2>', '<h3>', '<div']:
                                title_pos = lookback
                                break
                    # If no tag found, use the position directly
                    if title_pos == -1:
                        title_pos = title_idx
            
            # If we found the title, remove everything before it
            if title_pos != -1 and title_pos > 0:
                html_before = html
                html = html[title_pos:]
                if self.log:
                    print(f"Removed {title_pos} characters above article title")
                    print(f"HTML length after title removal: {len(html)} characters")
                    print(f"First 500 chars after title: {html[:500]}")
                
                # Safety check: if we somehow only have the title, something went wrong
                # Look for article content indicators (paragraphs, article body, etc.)
                if len(html) < 500 or not re.search(r'<p[^>]*>|<div[^>]*itemProp=["\']articleBody|articleBody', html, re.IGNORECASE):
                    if self.log:
                        print(f"WARNING: HTML after title removal seems too short or missing article content!")
                        print(f"Reverting to original HTML (title removal may have been too aggressive)")
                    html = html_before
            elif self.log:
                print(f"Warning: Could not find title '{title_normalized}' in HTML")
        
        # Remove navigation and header elements, but be very conservative
        # Only remove clearly identifiable navigation that's unlikely to be article content
        # Don't remove anything that might be part of the article
        nav_patterns = [
            r'<nav[^>]*>.*?</nav>',
        ]
        for pattern in nav_patterns:
            html = re.sub(pattern, '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove script and style tags
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove all images
        html = re.sub(r'<img[^>]*>', '', html, flags=re.IGNORECASE)
        html = re.sub(r'<picture[^>]*>.*?</picture>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<figure[^>]*>.*?</figure>', '', html, flags=re.DOTALL | re.IGNORECASE)
        # Remove image-related divs (common pattern for image containers)
        html = re.sub(r'<div[^>]*(?:class|id)=["\'][^"\']*(?:image|img|photo|picture|thumbnail)[^"\']*["\'][^>]*>.*?</div>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove all SVGs
        html = re.sub(r'<svg[^>]*>.*?</svg>', '', html, flags=re.DOTALL | re.IGNORECASE)
        # Remove SVG elements within other tags
        html = re.sub(r'<[^>]*\s+svg[^>]*>', '', html, flags=re.IGNORECASE)
        # Remove divs/sections containing SVG
        html = re.sub(r'<div[^>]*(?:class|id)=["\'][^"\']*svg[^"\']*["\'][^>]*>.*?</div>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<section[^>]*(?:class|id)=["\'][^"\']*svg[^"\']*["\'][^>]*>.*?</section>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove entire head section (meta tags, links, preloads, etc.)
        html = re.sub(r'<head>.*?</head>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove all link tags (preloads, stylesheets, etc.)
        html = re.sub(r'<link[^>]*>', '', html, flags=re.IGNORECASE)
        
        # Remove noscript tags
        html = re.sub(r'<noscript>.*?</noscript>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove loading spinners
        html = re.sub(r'<div[^>]*role=["\']status["\'][^>]*>.*?</div>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove stock ticker widgets (price displays) - be careful not to remove article content
        # Remove divs with price patterns but only if they're likely widgets
        html = re.sub(r'<div[^>]*>.*?\$[\d,]+\.?\d*\s*[+-]?[\d.]+%.*?</div>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove social share buttons
        html = re.sub(r'<button[^>]*(?:aria-label|title)=["\'][^"\']*share[^"\']*["\'][^>]*>.*?</button>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove comments section
        html = re.sub(r'<div[^>]*aria-labelledby=["\']comments[^"\']*["\'][^>]*>.*?</div>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove newsletter forms
        html = re.sub(r'<form[^>]*>.*?</form>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove everything after "Read Next" sections
        # Find "Read Next" and truncate HTML at that point
        read_next_patterns = [
            r'<p><strong>Read Next:?\s*</strong>',
            r'<p>.*?<strong>Read Next:?\s*</strong>',
            r'Read Next:?\s*',
        ]
        
        read_next_pos = -1
        for pattern in read_next_patterns:
            match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
            if match:
                read_next_pos = match.start()
                break
        
        # If we found "Read Next", remove everything from that point onwards
        if read_next_pos != -1:
            removed_length = len(html) - read_next_pos
            html = html[:read_next_pos]
            if self.log:
                print(f"Removed {removed_length} characters after 'Read Next' section")
        
        # Remove disclaimers and photo credits
        html = re.sub(r'<p><em>Photo courtesy:.*?</em></p>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<p><strong>Disclaimer:.*?</strong></p>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove button elements (navigation, actions) - but be careful with article content
        # Only remove buttons that are likely navigation/UI elements
        html = re.sub(r'<button[^>]*aria-label=["\'][^"\']*["\'][^>]*>.*?</button>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<button[^>]*title=["\'][^"\']*["\'][^>]*>.*?</button>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove input elements (search boxes, forms)
        html = re.sub(r'<input[^>]*>', '', html, flags=re.IGNORECASE)
        
        # Remove "See Also" sections
        html = re.sub(r'<p><strong>See Also:.*?</strong>.*?</p>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove copyright and footer text
        html = re.sub(r'<p>©.*?</p>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<p>.*?All Rights Reserved.*?</p>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove "Posted In" sections
        html = re.sub(r'<div[^>]*><strong>Posted In:.*?</div>', '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove common unwanted sections by class/id patterns
        unwanted_patterns = [
            r'<div[^>]*(?:class|id)=["\'][^"\']*(?:read-next|read_next|related-articles|related_articles|recommended|suggested|trending|popular)[^"\']*["\'][^>]*>.*?</div>',
            r'<section[^>]*(?:class|id)=["\'][^"\']*(?:read-next|read_next|related-articles|related_articles|recommended|suggested|trending|popular)[^"\']*["\'][^>]*>.*?</section>',
            r'<aside[^>]*>.*?</aside>',
            # Remove nav elements (all variations)
            r'<nav[^>]*>.*?</nav>',
            r'<div[^>]*(?:class|id)=["\'][^"\']*nav[^"\']*["\'][^>]*>.*?</div>',
            r'<section[^>]*(?:class|id)=["\'][^"\']*nav[^"\']*["\'][^>]*>.*?</section>',
            r'<header[^>]*(?:class|id)=["\'][^"\']*nav[^"\']*["\'][^>]*>.*?</header>',
            # Remove footer elements (all variations)
            r'<footer[^>]*>.*?</footer>',
            r'<div[^>]*(?:class|id)=["\'][^"\']*footer[^"\']*["\'][^>]*>.*?</div>',
            r'<section[^>]*(?:class|id)=["\'][^"\']*footer[^"\']*["\'][^>]*>.*?</section>',
            # Remove header elements (all variations)
            r'<header[^>]*>.*?</header>',
            r'<div[^>]*(?:class|id)=["\'][^"\']*header[^"\']*["\'][^>]*>.*?</div>',
            r'<section[^>]*(?:class|id)=["\'][^"\']*header[^"\']*["\'][^>]*>.*?</section>',
        ]
        
        for pattern in unwanted_patterns:
            html = re.sub(pattern, '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove common advertisement patterns
        ad_patterns = [
            r'<div[^>]*(?:class|id)=["\'][^"\']*ad[^"\']*["\'][^>]*>.*?</div>',
            r'<div[^>]*(?:class|id)=["\'][^"\']*advertisement[^"\']*["\'][^>]*>.*?</div>',
        ]
        
        for pattern in ad_patterns:
            html = re.sub(pattern, '', html, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove excessive whitespace
        html = re.sub(r'\s+', ' ', html)
        html = re.sub(r'>\s+<', '><', html)
        
        # Remove HTML comments
        html = re.sub(r'<!--.*?-->', '', html, flags=re.DOTALL)
        
        # Remove data attributes and other verbose attributes to reduce size
        html = re.sub(r'\s+data-[^=]*="[^"]*"', '', html)
        html = re.sub(r'\s+class="[^"]*"', '', html)  # Remove class attributes
        html = re.sub(r'\s+id="[^"]*"', '', html)    # Remove id attributes
        
        return html.strip()
    
    def load_schema(self, schema_path: str = "sentiment_schema.json") -> Dict:
        """
        Load JSON schema from file.
        
        Args:
            schema_path: Path to the schema JSON file
            
        Returns:
            Schema dictionary
        """
        # Try relative path first, then absolute
        if not os.path.isabs(schema_path):
            # Try in current directory
            if os.path.exists(schema_path):
                with open(schema_path, 'r') as f:
                    return json.load(f)
            # Try in project root (one level up from benzinga/)
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            schema_path = os.path.join(project_root, schema_path)
        
        with open(schema_path, 'r') as f:
            return json.load(f)
    
    def analyze_sentiment(self, html: str, ticker: str, schema: Dict) -> Dict:
        """
        Send HTML and ticker to OpenAI for sentiment analysis.
        
        Args:
            html: Cleaned HTML content
            ticker: Stock ticker symbol (e.g., "AAPL")
            schema: JSON schema for the response format
            
        Returns:
            Dictionary with sentiment analysis results
            
        Raises:
            OpenAIParsingError: If API call fails or response is invalid
        """
        # Truncate HTML if enabled and too long
        if self.enable_truncation:
            # Estimate tokens: roughly 1 token = 4 characters
            # Model has 8192 token limit, need to leave room for prompt and schema (~2000 tokens)
            # So we have ~6000 tokens for HTML = ~24000 characters
            # But to be safe, limit to 15000 characters
            max_html_length = 15000
            
            # Truncate HTML if too long (try to cut at word boundary)
            if len(html) > max_html_length:
                truncated = html[:max_html_length]
                # Try to find a good break point (end of tag or space)
                last_tag = truncated.rfind('>')
                if last_tag > max_html_length * 0.9:  # If we found a tag close to the limit
                    html = truncated[:last_tag + 1] + "... [truncated]"
                else:
                    html = truncated + "... [truncated]"
                if self.log:
                    print(f"HTML truncated to {max_html_length} characters (truncation enabled)")
        else:
            if self.log:
                print(f"HTML truncation disabled. Sending {len(html)} characters.")
        
        # Build the prompt with explicit field requirements
        required_fields = schema.get('required', [])
        prompt = f"""You are a financial news analyst. Analyze the following HTML article content and provide sentiment analysis.

The article is about the stock ticker: {ticker}

IMPORTANT: Ignore any "Read Next", "Related Articles", "Recommended", or similar sections in the HTML. Focus only on the main article content.

You MUST provide a JSON response with ALL of these required fields:
- primary_stock: The main stock ticker symbol (string, e.g., "{ticker}")
- sentiment: One of "rise", "fall", or "neutral" (string)
- confidence: A number between 0.0 and 1.0 (number)
- reasoning: Brief explanation (keep concise)
- related_stocks: Array of related stocks, each with "ticker", "sentiment", and "reasoning" fields (array, can be empty [])
- time_of_effect: Estimated time frame for when this news will affect the stock price. Must be one of: "immediate" (within hours/days), "short_term" (days to weeks), "medium_term" (weeks to months), or "long_term" (months to years)

Example JSON format:
{{
  "primary_stock": "{ticker}",
  "sentiment": "rise",
  "confidence": 0.85,
  "reasoning": "Positive developments in product demand and leadership",
  "time_of_effect": "short_term",
  "related_stocks": [
    {{
      "ticker": "MSFT",
      "sentiment": "rise",
      "reasoning": "Related company mentioned positively"
    }}
  ]
}}

Your response must be valid JSON only, no additional text or markdown formatting. Return ONLY the JSON object.

Article HTML:
{html}
"""
        
        # Print the exact content being sent for debugging
        print("=" * 80)
        print("CONTENT BEING SENT TO OPENAI:")
        print("=" * 80)
        print(f"HTML Length: {len(html)} characters")
        print(f"Truncation Enabled: {self.enable_truncation}")
        # print("\nHTML Content:")
        # print("-" * 80)
        # print(html)
        # print("-" * 80)
        print(f"\nFull Prompt Length: {len(prompt)} characters")
        print("=" * 80)
        print()
        
        try:
            # Don't use response_format as it's not supported by all models
            # Instead, rely on the prompt to get JSON and parse it from the text response
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a financial analyst expert at analyzing news articles and predicting stock price movements. You MUST respond with valid JSON only. Do not include any markdown code blocks, explanations, or additional text. Return ONLY the JSON object."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,  # Lower temperature for more consistent, analytical responses
                max_tokens=1000  # Allow enough tokens for complete JSON response
            )
            
            # Extract JSON from response
            content = response.choices[0].message.content.strip()
            finish_reason = response.choices[0].finish_reason
            
            # Print raw response for debugging
            print("=" * 80)
            print("RAW OPENAI RESPONSE:")
            print("=" * 80)
            print(f"Response length: {len(content)} characters")
            print(f"Finish reason: {finish_reason}")
            if finish_reason != "stop":
                print(f"WARNING: Response may be incomplete! Finish reason: {finish_reason}")
            print("\nFull response content:")
            print("-" * 80)
            print(content)
            print("-" * 80)
            print("=" * 80)
            print()
            
            # Check if response was truncated
            if finish_reason != "stop":
                raise OpenAIParsingError(
                    f"OpenAI response was truncated. Finish reason: {finish_reason}. "
                    f"This usually means the response exceeded the token limit. "
                    f"Response received: {content[:500]}"
                )
            
            # Remove markdown code blocks if present
            if content.startswith("```json"):
                content = content[7:]  # Remove ```json
            elif content.startswith("```"):
                content = content[3:]   # Remove ```
            if content.endswith("```"):
                content = content[:-3]  # Remove closing ```
            content = content.strip()
            
            # Try to find JSON object in the response (in case there's extra text)
            # Look for content between first { and last }
            start_idx = content.find('{')
            end_idx = content.rfind('}')
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                content = content[start_idx:end_idx + 1]
            
            # Try to parse JSON
            try:
                parsed_response = json.loads(content)
            except json.JSONDecodeError as json_err:
                # If JSON parsing fails, try to repair common truncation issues
                # Check if it's an unterminated string or missing closing brace
                if '"reasoning"' in content and content.count('"') % 2 != 0:
                    # Unterminated string - try to close it and the JSON
                    # Find the last incomplete field
                    if '"reasoning": "' in content:
                        # Try to close the reasoning string and object
                        # Find where reasoning starts
                        reasoning_start = content.find('"reasoning": "')
                        if reasoning_start != -1:
                            # Try to extract what we have and close it properly
                            # Remove the incomplete reasoning and add a placeholder
                            before_reasoning = content[:reasoning_start]
                            # Try to close the JSON properly
                            # Count open braces
                            open_braces = content.count('{')
                            close_braces = content.count('}')
                            missing_braces = open_braces - close_braces
                            if missing_braces > 0:
                                # Missing closing braces
                                content = before_reasoning + '"reasoning": "Analysis truncated"' + '}' * missing_braces
                            else:
                                content = before_reasoning + '"reasoning": "Analysis truncated"}'
                            try:
                                parsed_response = json.loads(content)
                            except:
                                pass  # Will raise original error below
                
                # If repair didn't work, raise original error with more context
                raise OpenAIParsingError(
                    f"Failed to parse OpenAI response as JSON: {str(json_err)}\n"
                    f"Response may be truncated or malformed.\n"
                    f"Response length: {len(content)} characters\n"
                    f"First 1000 chars: {content[:1000]}\n"
                    f"Last 500 chars: {content[-500:] if len(content) > 500 else content}"
                )
            
            # Log what we got for debugging
            if self.log:
                print(f"DEBUG: Received response with keys: {list(parsed_response.keys())}")
            
            return parsed_response
            
        except OpenAIParsingError:
            raise  # Re-raise our custom errors
        except json.JSONDecodeError as e:
            raise OpenAIParsingError(
                f"Failed to parse OpenAI response as JSON: {str(e)}\n"
                f"Response content (first 1000 chars): {content[:1000]}\n"
                f"Response content (last 500 chars): {content[-500:] if len(content) > 500 else content}"
            )
        except Exception as e:
            raise OpenAIParsingError(f"OpenAI API error: {str(e)}")
    
    def parse_response(self, response: Dict, schema: Dict) -> Dict:
        """
        Parse and validate OpenAI JSON response.
        
        Args:
            response: OpenAI API response dictionary
            schema: Expected schema for validation
            
        Returns:
            Validated and parsed response
            
        Raises:
            OpenAIParsingError: If response doesn't match schema
        """
        # Basic validation
        required_fields = schema.get('required', [])
        missing_fields = []
        for field in required_fields:
            if field not in response:
                missing_fields.append(field)
        
        if missing_fields:
            # Show what we actually got
            received_fields = list(response.keys())
            raise OpenAIParsingError(
                f"Missing required fields in response: {', '.join(missing_fields)}\n"
                f"Received fields: {', '.join(received_fields)}\n"
                f"Full response: {json.dumps(response, indent=2)[:1000]}"
            )
        
        # Validate primary_stock
        if 'primary_stock' not in response or not response['primary_stock']:
            raise OpenAIParsingError("Response missing or invalid primary_stock field")
        
        # Validate sentiment enum
        valid_sentiments = ['rise', 'fall', 'neutral']
        if response.get('sentiment') not in valid_sentiments:
            raise OpenAIParsingError(f"Invalid sentiment value. Must be one of: {valid_sentiments}")
        
        # Validate confidence range
        confidence = response.get('confidence', 0)
        if not isinstance(confidence, (int, float)) or not (0 <= confidence <= 1):
            raise OpenAIParsingError("Confidence must be a number between 0 and 1")
        
        # Validate time_of_effect enum
        valid_time_effects = ['immediate', 'short_term', 'medium_term', 'long_term']
        if response.get('time_of_effect') not in valid_time_effects:
            raise OpenAIParsingError(f"Invalid time_of_effect value. Must be one of: {valid_time_effects}")
        
        # Validate related_stocks structure
        if 'related_stocks' in response:
            if not isinstance(response['related_stocks'], list):
                raise OpenAIParsingError("related_stocks must be a list")
            for stock in response['related_stocks']:
                if not isinstance(stock, dict):
                    raise OpenAIParsingError("Each item in related_stocks must be a dictionary")
                if 'ticker' not in stock or 'sentiment' not in stock:
                    raise OpenAIParsingError("Each related stock must have 'ticker' and 'sentiment' fields")
                if stock.get('sentiment') not in valid_sentiments:
                    raise OpenAIParsingError(f"Related stock sentiment must be one of: {valid_sentiments}")
        
        return response
    
    def analyze_article(self, url: str, ticker: str, title: Optional[str] = None, schema_path: str = "sentiment_schema.json") -> Dict:
        """
        Main method that orchestrates the full analysis process.
        
        Args:
            url: Article URL to analyze
            ticker: Stock ticker symbol (e.g., "AAPL")
            title: Optional article title to identify where article content begins
            schema_path: Path to JSON schema file
            
        Returns:
            Dictionary with sentiment analysis results including:
            - primary_stock: Main stock ticker
            - sentiment: rise/fall/neutral
            - confidence: Confidence score (0-1)
            - related_stocks: List of related stocks and their sentiments
            - reasoning: Explanation of the analysis
            
        Raises:
            OpenAIParsingError: If any step fails
        """
        try:
            # Load schema
            schema = self.load_schema(schema_path)
            
            # Fetch HTML
            html = self.fetch_html(url)
            
            # Clean HTML (pass title to remove content above it)
            cleaned_html = self.clean_html(html, title=title)
            
            # Analyze sentiment
            response = self.analyze_sentiment(cleaned_html, ticker, schema)
            
            # Parse and validate response
            validated_response = self.parse_response(response, schema)
            
            # Add metadata
            validated_response['url'] = url
            validated_response['ticker_analyzed'] = ticker
            
            return validated_response
            
        except requests.exceptions.RequestException as e:
            raise OpenAIParsingError(f"Failed to fetch article from URL: {url}. Error: {str(e)}")
        except Exception as e:
            if isinstance(e, OpenAIParsingError):
                raise
            raise OpenAIParsingError(f"Failed to analyze article: {str(e)}")

