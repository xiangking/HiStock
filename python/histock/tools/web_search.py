"""Shared web search tools for all agents."""

import os
import urllib.parse
from typing import Dict

from agno.agent import Agent
from loguru import logger


from histock.adapters.models import create_model
from histock.utils.i18n_utils import get_current_language

# Try to import beautifulsoup4
try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    requests = None
    BeautifulSoup = None

# Configurable timeout for search requests (default: 10 seconds)
SEARCH_TIMEOUT = int(os.getenv("SEARCH_TIMEOUT", "10"))


async def is_search_api_available() -> bool:
    """Check if a valid search API key is configured and functional.
    
    Verifies existence of GOOGLE_API_KEY or OPENROUTER_API_KEY.
    Does NOT perform a live network call to save latency, assumes key is valid if present.
    To make it robust as requested, checking key pattern or simple length is a good heuristic.
    """
    google_key = os.getenv("GOOGLE_API_KEY")
    if google_key and len(google_key) > 20:
        return True
        
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    if openrouter_key and len(openrouter_key) > 20:
        return True
        
    return False




def _get_accept_language_header() -> str:
    """Get Accept-Language header based on current system language."""
    lang_code = get_current_language()
    
    if lang_code == "zh_CN":
        return "zh-CN,zh;q=0.9,en;q=0.8"
    elif lang_code == "zh_TW":
        return "zh-TW,zh;q=0.9,en;q=0.8"
    elif lang_code == "ja":
        return "ja-JP,ja;q=0.9,en;q=0.8"
    else:
        # Default to English
        return "en-US,en;q=0.9"


def _get_browser_headers() -> Dict[str, str]:
    """Get robust browser headers to mimic real user traffic."""
    return {
        # Use Edge User-Agent which seems less prone to blocking
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": _get_accept_language_header(),
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }


async def web_search(query: str) -> str:
    """Search web for the given query and return a summary of the top results.

    This function uses the centralized configuration system to create model instances.
    It supports multiple search providers:
    - Google (Gemini with search enabled) - when WEB_SEARCH_PROVIDER=google and GOOGLE_API_KEY is set
    - Perplexity (via OpenRouter) - default fallback

    Args:
        query: The search query string.

    Returns:
        A summary of the top search results.
    """
    logger.debug(f"web_search called with query: '{query}'")

    # Check API availability first
    if not await is_search_api_available():
        logger.warning("No valid search API key found. Using Baidu search scraper.")
        # Try Baidu first 
        baidu_result = _baidu_search_fallback(query)
        if "No search results found" not in baidu_result and "Search functionality unavailable" not in baidu_result and "Local search failed" not in baidu_result:
            return baidu_result
            
        return f"Baidu search failed: {baidu_result}"

    # 1. Try Google Search (Primary)
    if os.getenv("WEB_SEARCH_PROVIDER", "google").lower() == "google" and os.getenv("GOOGLE_API_KEY"):
        try:
            return await _web_search_google(query)
        except Exception as e:
            logger.warning(f"Google search failed: {e}. Falling back to Perplexity.")
            # Continue to Perplexity fallback

    # 2. Try Perplexity Search (Secondary/Fallback)
    if os.getenv("OPENROUTER_API_KEY") or os.getenv("PERPLEXITY_API_KEY"):
        try:
            model = create_model(
                provider="openrouter",
                model_id="perplexity/sonar",
                max_tokens=None,
            )
            response = await Agent(model=model).arun(query)
            return response.content
        except Exception as e:
            logger.warning(f"Perplexity search failed: {e}. Falling back to Baidu.")
            # Continue to Baidu fallback

    # 3. Try Baidu Search (Preferred fallback for Chinese context)
    logger.warning("Commercial search APIs unavailable or failed. Trying Baidu scraper.")
    baidu_result = _baidu_search_fallback(query)
    
    # If Baidu succeeds, return it
    if "No search results found" not in baidu_result and "Search functionality unavailable" not in baidu_result and "Local search failed" not in baidu_result:
        return baidu_result
        
    logger.warning(f"Baidu search failed ({baidu_result[:50]}...). Trying Bing fallback.")
    
    # 4. Try Bing Search (Last resort fallback)
    bing_result = _bing_search_fallback(query)
    if "No search results found" not in bing_result and "Search functionality unavailable" not in bing_result and "Local search failed" not in bing_result:
        return bing_result

    return f"All search methods failed. Baidu error: {baidu_result}. Bing error: {bing_result}"


def _baidu_search_fallback(query: str) -> str:
    """Fallback search using Baidu.
    
    Args:
        query: Search query
        
    Returns:
        Formatted search results
    """
    if not requests or not BeautifulSoup:
        return "Search functionality unavailable: Missing 'requests' or 'beautifulsoup4' libraries."

    try:
        headers = _get_browser_headers()
        headers["Referer"] = "https://www.baidu.com/"
        
        encoded_query = urllib.parse.quote(query)
        url = f"https://www.baidu.com/s?wd={encoded_query}"
        response = requests.get(url, headers=headers, timeout=SEARCH_TIMEOUT)
        
        # Check for CAPTCHA/Security verify
        if "安全验证" in response.text or "wappass" in response.url:
             return "Local search failed: Baidu CAPTCHA/Security Verification triggered."

        soup = BeautifulSoup(response.text, "html.parser")
        results = []
        
        # Parse Baidu search results
        for item in soup.select(".result.c-container")[:5]:
            title_elem = item.select_one(".t")
            
            # Try multiple selectors for description as Baidu changes classes frequently
            desc_elem = (
                item.select_one(".c-abstract") 
                or item.select_one(".content-right_8Zs40")
                or item.select_one('[data-module="abstract"]')
                or item.select_one('[class*="summary-text"]')
            )
            
            if title_elem:
                title = title_elem.get_text(strip=True)
                desc = desc_elem.get_text(strip=True) if desc_elem else "No description"
                link = title_elem.select_one("a")["href"] if title_elem.select_one("a") else "#"
                results.append(f"**[{title}]({link})**\n{desc}\n")
                
        if not results:
            return f"No search results found on Baidu for: {query}"
            
        return "### Baidu Search Results (Fallback)\n\n" + "\n".join(results)
        
    except Exception as e:
        logger.error(f"Baidu fallback search failed: {e}")
        return f"Local search failed: {str(e)}"


def _bing_search_fallback(query: str) -> str:
    """Fallback search using Bing.
    
    Args:
        query: Search query
        
    Returns:
        Formatted search results
    """
    if not requests or not BeautifulSoup:
        return "Search functionality unavailable: Missing 'requests' or 'beautifulsoup4' libraries."

    try:
        headers = _get_browser_headers()
        # Bing specific headers can be helpful but standard robust headers often work
        
        encoded_query = urllib.parse.quote(query)
        url = f"https://www.bing.com/search?q={encoded_query}"
        response = requests.get(url, headers=headers, timeout=SEARCH_TIMEOUT)
        
        soup = BeautifulSoup(response.text, "html.parser")
        results = []
        
        # Parse Bing search results (#b_results > li.b_algo)
        for item in soup.select("#b_results > li.b_algo")[:5]:
            title_elem = item.select_one("h2 > a")
            
            # Description typically in .b_caption p or .b_algoSlug
            desc_elem = item.select_one(".b_caption p") or item.select_one(".b_algoSlug")
            
            if title_elem:
                title = title_elem.get_text(strip=True)
                desc = desc_elem.get_text(strip=True) if desc_elem else "No description"
                link = title_elem["href"]
                results.append(f"**[{title}]({link})**\n{desc}\n")
                
        if not results:
            return f"No search results found on Bing for: {query}"
            
        return "### Bing Search Results (Fallback)\n\n" + "\n".join(results)
        
    except Exception as e:
        logger.error(f"Bing fallback search failed: {e}")
        return f"Local search failed: {str(e)}"


async def _web_search_google(query: str) -> str:
    """Search Google for the given query and return a summary of the top results.

    Uses Google Gemini with search grounding enabled for real-time web information.

    Args:
        query: The search query string.

    Returns:
        A summary of the top search results.
    """
    # Use Google Gemini with search enabled
    # The search=True parameter enables Google Search grounding for real-time information
    model = create_model(
        provider="google",
        model_id="gemini-2.5-flash",
        search=True,  # Enable Google Search grounding
    )
    response = await Agent(model=model).arun(query)
    return response.content
