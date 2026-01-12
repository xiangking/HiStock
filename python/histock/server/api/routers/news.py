"""News API router for A-share market news."""

from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from loguru import logger

from histock.server.api.schemas.base import SuccessResponse


class NewsItem(BaseModel):
    """A single news item."""
    title: str = Field(..., description="News title")
    summary: str = Field(..., description="News summary/content")
    published_at: str = Field(..., description="Publication time")
    url: Optional[str] = Field(None, description="News article URL")
    source: Optional[str] = Field(None, description="News source")


class NewsListData(BaseModel):
    """Response data for news list."""
    items: List[NewsItem] = Field(..., description="List of news items")
    total: int = Field(..., description="Total count of items")
    fetched_at: str = Field(..., description="Timestamp when data was fetched")


def create_news_router() -> APIRouter:
    """Create news router."""
    router = APIRouter(prefix="/news", tags=["News"])
    
    @router.get(
        "/",
        response_model=SuccessResponse[NewsListData],
        summary="Get A-share market news",
        description="Fetch latest 7x24 A-share market news from various sources",
    )
    async def get_news(
        limit: int = Query(50, ge=1, le=200, description="Number of news items to return"),
        source: str = Query("eastmoney", description="News source: eastmoney or caixin"),
    ):
        """Get A-share market news using akshare."""
        try:
            import akshare as ak
            
            items = []
            source_name = "东方财富"
            
            if source == "caixin":
                # Fetch from Caixin Data
                try:
                    df = ak.stock_news_main_cx()
                    source_name = "财新"
                    if not df.empty:
                        df = df.head(limit)
                        for _, row in df.iterrows():
                            items.append(NewsItem(
                                title=row.get("summary", "")[:50] + "..." if len(row.get("summary", "")) > 50 else row.get("summary", ""),
                                summary=row.get("summary", ""),
                                published_at=datetime.now().isoformat(),  # Caixin doesn't provide time
                                url=row.get("url", None),
                                source=f"财新·{row.get('tag', '')}",
                            ))
                except Exception as e:
                    logger.warning(f"Failed to fetch Caixin news: {e}, fallback to eastmoney")
                    source = "eastmoney"
            
            if source == "eastmoney" or not items:
                # Fetch 7x24 fast news from EastMoney (default)
                df = ak.stock_info_global_em()
                source_name = "东方财富"
                
                if not df.empty:
                    df = df.head(limit)
                    for _, row in df.iterrows():
                        items.append(NewsItem(
                            title=row.get("标题", ""),
                            summary=row.get("摘要", ""),
                            published_at=str(row.get("发布时间", "")),
                            url=row.get("链接", None),
                            source=source_name,
                        ))
            
            return SuccessResponse.create(
                data=NewsListData(
                    items=items,
                    total=len(items),
                    fetched_at=datetime.now().isoformat(),
                ),
                msg=f"Fetched {len(items)} news items from {source_name}"
            )
            
        except Exception as e:
            logger.error(f"Failed to fetch news: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to fetch news: {str(e)}")
    
    @router.get(
        "/stock/{symbol}",
        response_model=SuccessResponse[NewsListData],
        summary="Get news for specific stock",
        description="Fetch latest news for a specific stock symbol",
    )
    async def get_stock_news(
        symbol: str,
        limit: int = Query(20, ge=1, le=100, description="Number of news items to return"),
    ):
        """Get news for a specific stock."""
        try:
            import akshare as ak
            
            # Fetch stock-specific news
            df = ak.stock_news_em(symbol=symbol)
            
            if df.empty:
                return SuccessResponse.create(
                    data=NewsListData(
                        items=[],
                        total=0,
                        fetched_at=datetime.now().isoformat(),
                    ),
                    msg=f"No news for {symbol}"
                )
            
            # Limit results
            df = df.head(limit)
            
            # Convert to NewsItem list
            items = []
            for _, row in df.iterrows():
                items.append(NewsItem(
                    title=row.get("新闻标题", ""),
                    summary=row.get("新闻内容", ""),
                    published_at=str(row.get("发布时间", "")),
                    url=row.get("新闻链接", None),
                    source=row.get("文章来源", None),
                ))
            
            return SuccessResponse.create(
                data=NewsListData(
                    items=items,
                    total=len(items),
                    fetched_at=datetime.now().isoformat(),
                ),
                msg=f"Fetched {len(items)} news items for {symbol}"
            )
            
        except Exception as e:
            logger.error(f"Failed to fetch stock news for {symbol}: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to fetch news: {str(e)}")
    
    return router
