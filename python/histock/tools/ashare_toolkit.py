"""A股数据工具箱 - 基于 AkShare

提供A股市场数据获取能力，包括：
- 实时行情数据
- 估值数据
- 新闻资讯

所有数据硬编码获取，严禁 LLM 编造。
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

# 重试配置
MAX_RETRIES = 3
RETRY_DELAY = 1.0  # 秒


@dataclass
class RealtimeQuote:
    """实时行情数据"""
    code: str                    # 股票代码
    name: str                    # 股票名称
    price: float                 # 现价
    change: float                # 涨跌额
    change_pct: float            # 涨跌幅 (%)
    volume: float                # 成交量 (手)
    amount: float                # 成交额 (元)
    turnover_rate: float         # 换手率 (%)
    high: float                  # 最高价
    low: float                   # 最低价
    open: float                  # 开盘价
    prev_close: float            # 昨收价
    timestamp: datetime          # 数据时间


@dataclass
class Valuation:
    """估值数据"""
    code: str                    # 股票代码
    name: str                    # 股票名称
    pe_ttm: Optional[float]      # 市盈率 (TTM)
    pb: Optional[float]          # 市净率
    ps_ttm: Optional[float]      # 市销率 (TTM)
    dividend_yield: Optional[float]  # 股息率 (%)
    market_cap: float            # 总市值 (亿元)
    circulating_cap: float       # 流通市值 (亿元)


@dataclass
class NewsItem:
    """新闻条目"""
    title: str                   # 标题
    summary: str                 # 摘要
    source: str                  # 来源
    publish_time: datetime       # 发布时间
    url: Optional[str] = None    # 链接


@dataclass
class NewsSentiment:
    """新闻情绪分析"""
    code: str
    name: str
    news_count: int              # 新闻数量
    news_list: List[NewsItem]    # 新闻列表
    sentiment_summary: str       # 情绪摘要 (由 LLM 生成)


class AShareToolkit:
    """A股数据工具箱
    
    使用 AkShare 获取A股市场数据。
    所有方法都支持异步调用和自动重试。
    """
    
    def __init__(self):
        self._ak = None
        self._initialized = False
    
    def _ensure_akshare(self):
        """延迟加载 AkShare"""
        if self._ak is None:
            try:
                import akshare as ak
                self._ak = ak
                self._initialized = True
            except ImportError:
                raise ImportError(
                    "AkShare 未安装，请运行: pip install akshare"
                )
        return self._ak
    
    async def _retry_async(self, func, *args, **kwargs) -> Any:
        """通用重试包装器"""
        last_error = None
        for attempt in range(MAX_RETRIES):
            try:
                # AkShare 是同步的，用 run_in_executor 转异步
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(
                    None, lambda: func(*args, **kwargs)
                )
                return result
            except Exception as e:
                last_error = e
                logger.warning(
                    f"AkShare 调用失败 (尝试 {attempt + 1}/{MAX_RETRIES}): {e}"
                )
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY * (attempt + 1))
        
        raise last_error
    
    def _normalize_code(self, code: str) -> str:
        """标准化股票代码
        
        输入: 600519, SH600519, 600519.SH 等
        输出: 600519 (纯数字)
        """
        code = str(code).strip().upper()
        # 移除交易所前缀/后缀
        for prefix in ["SH", "SZ", "BJ"]:
            code = code.replace(prefix, "")
        # 移除点号和后续内容
        if "." in code:
            code = code.split(".")[0]
        return code.strip()
    
    async def get_realtime_quote(self, code: str) -> RealtimeQuote:
        """获取实时行情数据
        
        Args:
            code: 股票代码，如 "600519" 或 "SH600519"
            
        Returns:
            RealtimeQuote 对象
            
        Raises:
            ValueError: 股票代码无效
            RuntimeError: 数据获取失败
        """
        ak = self._ensure_akshare()
        original_input = code
        code = self._normalize_code(code)
        
        try:
            # 使用 stock_zh_a_spot_em 获取实时行情
            df = await self._retry_async(ak.stock_zh_a_spot_em)
            
            # 首先按代码查找
            row = df[df["代码"] == code]
            
            # 如果代码找不到，尝试按名称查找
            if row.empty:
                # Check if original input might be a stock name
                row = df[df["名称"] == original_input.strip()]
                if row.empty:
                    # Try partial match
                    name_matches = df[df["名称"].str.contains(original_input.strip(), na=False)]
                    if not name_matches.empty:
                        row = name_matches.head(1)
            
            if row.empty:
                raise ValueError(f"未找到股票代码或名称: {original_input}")
            
            row = row.iloc[0]
            
            return RealtimeQuote(
                code=code,
                name=str(row.get("名称", "")),
                price=float(row.get("最新价", 0)),
                change=float(row.get("涨跌额", 0)),
                change_pct=float(row.get("涨跌幅", 0)),
                volume=float(row.get("成交量", 0)),
                amount=float(row.get("成交额", 0)),
                turnover_rate=float(row.get("换手率", 0)),
                high=float(row.get("最高", 0)),
                low=float(row.get("最低", 0)),
                open=float(row.get("今开", 0)),
                prev_close=float(row.get("昨收", 0)),
                timestamp=datetime.now(),
            )
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"获取实时行情失败: {e}")
            raise RuntimeError(f"获取实时行情失败: {e}")
    
    async def get_valuation(self, code: str) -> Valuation:
        """获取估值数据
        
        Args:
            code: 股票代码
            
        Returns:
            Valuation 对象
        """
        ak = self._ensure_akshare()
        original_input = code
        code = self._normalize_code(code)
        
        try:
            # 使用 stock_zh_a_spot_em 获取基础估值数据
            df = await self._retry_async(ak.stock_zh_a_spot_em)
            
            # 首先按代码查找
            row = df[df["代码"] == code]
            
            # 如果代码找不到，尝试按名称查找
            if row.empty:
                row = df[df["名称"] == original_input.strip()]
                if row.empty:
                    name_matches = df[df["名称"].str.contains(original_input.strip(), na=False)]
                    if not name_matches.empty:
                        row = name_matches.head(1)
            
            if row.empty:
                raise ValueError(f"未找到股票代码或名称: {original_input}")
            
            row = row.iloc[0]
            
            # 市值单位转换：元 -> 亿元
            market_cap = float(row.get("总市值", 0)) / 1e8
            circulating_cap = float(row.get("流通市值", 0)) / 1e8
            
            return Valuation(
                code=code,
                name=str(row.get("名称", "")),
                pe_ttm=self._safe_float(row.get("市盈率-动态")),
                pb=self._safe_float(row.get("市净率")),
                ps_ttm=None,  # 需要额外接口
                dividend_yield=None,  # 需要额外接口
                market_cap=market_cap,
                circulating_cap=circulating_cap,
            )
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"获取估值数据失败: {e}")
            raise RuntimeError(f"获取估值数据失败: {e}")
    
    async def get_news(self, code: str, limit: int = 10) -> List[NewsItem]:
        """获取股票相关新闻
        
        Args:
            code: 股票代码
            limit: 返回新闻条数
            
        Returns:
            NewsItem 列表
        """
        ak = self._ensure_akshare()
        code = self._normalize_code(code)
        
        try:
            # 获取个股新闻
            df = await self._retry_async(
                ak.stock_news_em, 
                symbol=code
            )
            
            if df is None or df.empty:
                return []
            
            news_list = []
            for _, row in df.head(limit).iterrows():
                news_list.append(NewsItem(
                    title=str(row.get("新闻标题", "")),
                    summary=str(row.get("新闻内容", ""))[:200],  # 截取摘要
                    source=str(row.get("文章来源", "东方财富")),
                    publish_time=self._parse_datetime(row.get("发布时间")),
                    url=str(row.get("新闻链接", "")),
                ))
            
            return news_list
        except Exception as e:
            logger.warning(f"获取新闻失败: {e}")
            return []  # 新闻获取失败不阻塞主流程
    
    async def get_stock_info(self, code: str) -> Dict[str, Any]:
        """获取股票综合信息 (行情 + 估值)
        
        这是一个便捷方法，一次性获取辩论所需的所有数据。
        
        Args:
            code: 股票代码
            
        Returns:
            包含行情和估值的字典
        """
        quote = await self.get_realtime_quote(code)
        valuation = await self.get_valuation(code)
        news = await self.get_news(code, limit=5)
        
        return {
            "code": quote.code,
            "name": quote.name,
            "price": quote.price,
            "change_pct": quote.change_pct,
            "volume": quote.volume,
            "amount": quote.amount,
            "turnover_rate": quote.turnover_rate,
            "pe_ttm": valuation.pe_ttm,
            "pb": valuation.pb,
            "market_cap": valuation.market_cap,
            "news": [
                {"title": n.title, "source": n.source}
                for n in news
            ],
            "timestamp": quote.timestamp.isoformat(),
        }
    
    def format_for_prompt(self, info: Dict[str, Any]) -> str:
        """将股票信息格式化为 Prompt 友好的文本
        
        用于注入到 Agent 的 Context 中。
        """
        news_text = ""
        if info.get("news"):
            news_items = [f"  - {n['title']}" for n in info["news"][:3]]
            news_text = "\n近期新闻:\n" + "\n".join(news_items)
        
        return f"""
【{info['name']} ({info['code']}) 实时数据】
- 现价: {info['price']:.2f} 元
- 涨跌幅: {info['change_pct']:+.2f}%
- 成交额: {info['amount']/1e8:.2f} 亿元
- 换手率: {info['turnover_rate']:.2f}%
- 市盈率(TTM): {info['pe_ttm'] or 'N/A'}
- 市净率: {info['pb'] or 'N/A'}
- 总市值: {info['market_cap']:.2f} 亿元
- 数据时间: {info['timestamp']}
{news_text}
""".strip()
    
    @staticmethod
    def _safe_float(value) -> Optional[float]:
        """安全的浮点数转换"""
        if value is None or value == "" or value == "-":
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None
    
    @staticmethod
    def _parse_datetime(value) -> datetime:
        """解析日期时间"""
        if value is None:
            return datetime.now()
        if isinstance(value, datetime):
            return value
        try:
            return datetime.fromisoformat(str(value))
        except Exception:
            return datetime.now()


# 降级模式提示词
DEGRADED_MODE_PROMPT = """
由于行情数据暂时不可用，我将仅基于一般性的商业逻辑和公开信息进行分析。
请注意，以下分析不包含实时市场数据，仅供参考。
"""
