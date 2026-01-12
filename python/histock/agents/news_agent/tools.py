"""News-related tools for the News Agent."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from loguru import logger

from histock.tools.web_search import is_search_api_available, web_search

# Try to import akshare and beautifulsoup4
try:
    import akshare as ak
except ImportError:
    ak = None


def _akshare_breaking_news() -> str:
    """Fetch breaking news using AKShare 7x24 global financial news."""
    if not ak:
        return "AKShare library not available for breaking news fallback."
        
    try:
        logger.info("Using AKShare fallback for breaking news")
        df = ak.stock_info_global_em()
        if df.empty:
            return "No breaking news found via AKShare."
            
        results = []
        for _, row in df.head(20).iterrows():
            time_str = row.get("发布时间", "")
            title = row.get("标题", "")
            content = row.get("摘要", "") or row.get("内容", "")
            url = row.get("链接", "")
            
            # Simple format
            results.append(f"**{time_str} {title}**\n{content}\n")
            
        return "### 7x24 Global Financial News (Source: EastMoney/AKShare)\n\n" + "\n".join(results)
        
    except Exception as e:
        logger.error(f"AKShare breaking news failed: {e}")
        return f"Error fetching breaking news: {e}"


def _akshare_financial_news(ticker: Optional[str] = None) -> str:
    """Fetch financial news using AKShare."""
    if not ak:
        return "AKShare library not available for financial news fallback."
        
    try:
        logger.info(f"Using AKShare fallback for financial news. Ticker: {ticker}")
        
        if ticker:
            # Try to get individual stock news
            try:
                # Remove exchange prefix if present (e.g. SH600519 -> 600519)
                symbol = ticker
                for prefix in ["SH", "SZ", "BJ"]:
                    symbol = symbol.replace(prefix, "")
                if "." in symbol:
                    symbol = symbol.split(".")[0]
                    
                df = ak.stock_news_em(symbol=symbol)
                title_col = "新闻标题"
                content_col = "新闻内容"
                date_col = "发布时间"
            except Exception:
                # Fallback to general news if stock specific fails
                df = ak.stock_info_global_em()
                title_col = "标题"
                content_col = "摘要"
                date_col = "发布时间"
        else:
            # General financial news
            df = ak.stock_info_global_em()
            title_col = "标题"
            content_col = "摘要"
            date_col = "发布时间"
            
        if df is None or df.empty:
            return "No financial news found via AKShare."
            
        results = []
        for _, row in df.head(15).iterrows():
            date_val = row.get(date_col, "")
            title = row.get(title_col, "")
            content = row.get(content_col, "")
            
            item = f"**{title}**"
            if date_val:
                item += f" ({date_val})"
            if content:
                item += f"\n{content}"
            results.append(item + "\n")
            
        return f"### Financial News (Source: EastMoney/AKShare)\n\n" + "\n".join(results)
        
    except Exception as e:
        logger.error(f"AKShare financial news failed: {e}")
        return f"Error fetching financial news: {e}"


async def get_breaking_news() -> str:
    """Get breaking news and urgent updates.

    Returns:
        Formatted string containing breaking news
    """
    try:
        search_query = "今日 突发新闻 财经大事 urgent news"
        logger.info("Fetching breaking news")

        if not await is_search_api_available():
            return _akshare_breaking_news()

        news_content = await web_search(search_query)
        return news_content

    except Exception as e:
        logger.error(f"Error fetching breaking news: {e}")
        return f"Error fetching breaking news: {str(e)}"


async def get_financial_news(
    ticker: Optional[str] = None,
    sector: Optional[str] = None,
    date: Optional[str] = None,
) -> str:
    """Get financial and market news.

    Args:
        ticker: Stock ticker symbol for company-specific news
        sector: Industry sector for sector-specific news
        date: Specific date for news (YYYY-MM-DD format). If not provided, uses today's date.

    Returns:
        Formatted string containing financial news
    """
    try:
        # User implies Chinese market context ("A股"), so we should use Chinese keywords
        # to index into Chinese financial portals (EastMoney, Sina, etc.)
        search_query = "A股 财经新闻 股市行情"

        if ticker:
            search_query = f"{ticker} A股 股票新闻 动态"
        elif sector:
            search_query = f"{sector} A股 板块新闻 行业动态"

        # Add time constraint for recent news
        if date:
            today = date
        else:
            # Use UTC+8 for Beijing time
            beijing_tz = timezone(timedelta(hours=8))
            today = datetime.now(beijing_tz).strftime("%Y-%m-%d")

        search_query += f" {today}"

        logger.info(f"Searching for financial news with query: {search_query}")

        if not await is_search_api_available():
            return _akshare_financial_news(ticker=ticker)

        news_content = await web_search(search_query)
        return news_content

    except Exception as e:
        logger.error(f"Error fetching financial news: {e}")
        return f"Error fetching financial news: {str(e)}"


def _akshare_market_indices() -> str:
    """Fetch current market indices using AKShare."""
    if not ak:
        return "AKShare library not available for market indices."
        
    try:
        logger.info("Using AKShare for market indices")
        # stock_zh_index_spot_em returns all indices from EastMoney
        df = ak.stock_zh_index_spot_em()
        if df.empty:
            return "No market index data found via AKShare."
            
        # Filter for key indices: Upper Composite, Shenzhen Component, GEM, etc.
        # Key codes usually: sh000001 (上证指数), sz399001 (深证成指), sz399006 (创业板指)
        # Note: akshare output columns often: 代码, 名称, 最新价, 涨跌额, 涨跌幅, 成交量, 成交额
        
        key_indices = ["上证指数", "深证成指", "创业板指", "科创50", "沪深300", "中证500"]
        results = []
        
        for _, row in df.iterrows():
            name = row.get("名称", "")
            if name in key_indices:
                code = row.get("代码", "")
                price = row.get("最新价", "")
                change = row.get("涨跌幅", "")
                amount = row.get("成交额", "")
                
                # Format change with sign
                try:
                    change_float = float(change)
                    change_str = f"+{change}%" if change_float > 0 else f"{change}%"
                except:
                    change_str = str(change)
                    
                results.append(f"- **{name}** ({code}): {price} ({change_str})")
        
        if not results:
            # Fallback if names don't match exactly or we want top ones
            return "Could not filter key indices, raw top 5:\n" + df.head(5).to_markdown()

        return "### Current Market Indices (Source: AKShare)\n" + "\n".join(results)
        
    except Exception as e:
        logger.error(f"AKShare market indices failed: {e}")
        return f"Error fetching market indices: {e}"


async def get_market_indices() -> str:
    """Get current market index status (e.g. Shanghai Composite, Shenzhen Component).
    
    Returns:
        Formatted string containing current values of major market indices.
    """
    # Prefer AKShare for structured index data as it's more reliable than scraping
    return _akshare_market_indices()
