"""Инструмент для получения исторических данных криптовалюты."""

import os
import datetime
from datetime import datetime, timedelta
from typing import Optional, Dict, List

from fastmcp import Context
from mcp.types import TextContent
from opentelemetry import trace
from pydantic import Field

from mcp_instance import mcp
from metrics import TOOL_CALLS, CALCULATION_ERRORS, API_CALLS
from .utils import ToolResult

# Third-party
from dotenv import load_dotenv, find_dotenv

# Load environment variables
load_dotenv(find_dotenv())

tracer = trace.get_tracer(__name__)

# Константы
USD_TO_RUB = 76.09  # Курс доллара к рублю

def get_coin_history_simple(
    coin_id: str = "bitcoin",
    vs_currency: str = "usd",
    days: int = 30
) -> Dict:
    """
    Получить исторические данные криптовалюты за последние N дней.
    
    Args:
        coin_id: ID криптовалюты
        vs_currency: Валюта для отображения
        days: Количество дней данных (1, 7, 14, 30, 90, 180, 365, "max")
    
    Returns:
        Dict с историческими данными
    
    Notes:
        - В бесплатном тарифе доступны только определенные значения days
        - Интервал данных определяется автоматически API
        - Максимум 365 дней в бесплатном тарифе
    """
    try:
        from coingecko_sdk import Coingecko
        
        # Получаем API ключ из переменных окружения
        API_KEY = os.getenv("COINGECKO_API_KEY", "")
        
        client = Coingecko(
            demo_api_key=API_KEY,
            environment="demo",
        )
        
        # Определяем допустимые значения days для бесплатного API
        allowed_days = [1, 7, 14, 30, 90, 180, 365]
        if days not in allowed_days:
            # Находим ближайшее допустимое значение
            closest_days = min(allowed_days, key=lambda x: abs(x - days))
            print(f"⚠️ Используем ближайшее допустимое значение дней: {closest_days} вместо {days}")
            days = closest_days
        
        # Получаем данные (без параметра interval - он недоступен в бесплатном тарифе)
        data = client.coins.market_chart.get(
            id=coin_id,
            vs_currency=vs_currency,
            days=days
        )
        
        # Определяем фактический интервал на основе days
        if days == 1:
            interval = "5-minutely"  # 5-минутные данные
            granularity = "5 минут"
        elif days <= 90:
            interval = "hourly"  # Часовые данные
            granularity = "час"
        else:
            interval = "daily"  # Ежедневные данные
            granularity = "день"
        
        return {
            "coin_id": coin_id,
            "vs_currency": vs_currency,
            "days": days,
            "interval": interval,
            "granularity": granularity,
            "prices": data.get("prices", []),
            "market_caps": data.get("market_caps", []),
            "total_volumes": data.get("total_volumes", []),
            "timestamp": datetime.now().isoformat(),
            "is_pro_api": bool(API_KEY),
            "cache_info": get_cache_info(days)
        }
        
    except Exception as e:
        print(f"❌ Ошибка получения исторических данных: {e}")
        import traceback
        traceback.print_exc()
        # Возвращаем тестовые данные для демо
        return get_mock_history_simple(coin_id, vs_currency, days)

def get_cache_info(days: int) -> Dict:
    """Получить информацию о кэшировании."""
    if days == 1:
        return {"duration": "30 секунд", "update_frequency": "каждые 30 секунд"}
    elif days <= 90:
        return {"duration": "30 минут", "update_frequency": "каждые 30 минут"}
    else:
        return {"duration": "12 часов", "update_frequency": "каждые 12 часов"}

def get_mock_history_simple(
    coin_id: str,
    vs_currency: str,
    days: int
) -> Dict:
    """Генерация тестовых исторических данных."""
    import random
    
    # Определяем интервал на основе days
    if days == 1:
        interval_ms = 5 * 60 * 1000  # 5 минут
        data_points = 24 * 12  # 24 часа * 12 точек в час
    elif days <= 90:
        interval_ms = 60 * 60 * 1000  # 1 час
        data_points = days * 24  # дней * 24 часа
    else:
        interval_ms = 24 * 60 * 60 * 1000  # 1 день
        data_points = days
    
    # Ограничиваем количество точек
    data_points = min(data_points, 1000)
    
    base_price = 45000.0
    current_time = int(datetime.now().timestamp() * 1000)
    prices = []
    market_caps = []
    volumes = []
    
    for i in range(data_points):
        timestamp = current_time - (data_points - i) * interval_ms
        
        # Генерация реалистичных цен
        trend = i * 0.0001  # Небольшой восходящий тренд
        volatility = random.uniform(-0.02, 0.02)
        price = base_price * (1 + trend) * (1 + volatility)
        
        prices.append([timestamp, price])
        market_caps.append([timestamp, price * random.uniform(18000000, 20000000)])
        volumes.append([timestamp, price * random.uniform(8000, 120000)])
    
    # Определяем интервал для отображения
    if days == 1:
        interval = "5-minutely"
        granularity = "5 минут"
    elif days <= 90:
        interval = "hourly"
        granularity = "час"
    else:
        interval = "daily"
        granularity = "день"
    
    return {
        "coin_id": coin_id,
        "vs_currency": vs_currency,
        "days": days,
        "interval": interval,
        "granularity": granularity,
        "prices": prices,
        "market_caps": market_caps,
        "total_volumes": volumes,
        "timestamp": datetime.now().isoformat(),
        "is_mock": True,
        "is_pro_api": False,
        "cache_info": get_cache_info(days)
    }

def calculate_statistics(prices: List[List]) -> Dict:
    """Рассчитать статистику по ценам."""
    if not prices:
        return {}
    
    price_values = [p[1] for p in prices]
    timestamps = [p[0] for p in prices]
    
    current_price = price_values[-1]
    min_price = min(price_values)
    max_price = max(price_values)
    avg_price = sum(price_values) / len(price_values)
    
    # Изменение за период
    price_change = ((current_price - price_values[0]) / price_values[0]) * 100
    
    # Волатильность (стандартное отклонение)
    import statistics
    if len(price_values) > 1:
        stdev = statistics.stdev(price_values)
        volatility = (stdev / avg_price) * 100
    else:
        volatility = 0
    
    # Форматируем даты
    start_date = datetime.fromtimestamp(timestamps[0] / 1000).strftime("%Y-%m-%d %H:%M")
    end_date = datetime.fromtimestamp(timestamps[-1] / 1000).strftime("%Y-%m-%d %H:%M")
    
    return {
        "start_price": price_values[0],
        "end_price": current_price,
        "price_change_percent": price_change,
        "min_price": min_price,
        "max_price": max_price,
        "average_price": avg_price,
        "volatility_percent": volatility,
        "data_points": len(prices),
        "period": f"{start_date} - {end_date}"
    }

@mcp.tool(
    name="get_coin_history",
    description="""Получить исторические данные криптовалюты.
    
Возвращает исторические цены, рыночную капитализацию и объемы торгов.
Доступные периоды в бесплатном тарифе: 1, 7, 14, 30, 90, 180, 365 дней.

Гранулярность данных определяется автоматически:
- 1 день: данные каждые 5 минут
- 7-90 дней: ежечасно
- 90+ дней: ежедневно

Примечания:
- Бесплатный API ограничен 365 днями исторических данных
- Кэширование: 1 день=30с, 2-90 дней=30м, >90 дней=12ч
- Для произвольных дат и диапазонов требуется Pro API ключ
"""
)
async def get_coin_history_tool(
    coin_id: str = Field(
        "bitcoin",
        description="ID криптовалюты (bitcoin, ethereum, dogecoin и т.д.)"
    ),
    vs_currency: str = Field(
        "usd",
        description="Валюта для отображения (usd, eur, rub, gbp, jpy)"
    ),
    days: int = Field(
        30,
        description="Количество дней данных. Доступные значения: 1, 7, 14, 30, 90, 180, 365"
    ),
    ctx: Context = None
) -> ToolResult:
    """
    Получить исторические данные криптовалюты за последние N дней.
    
    Args:
        coin_id: ID криптовалюты
        vs_currency: Валюта для отображения
        days: Количество дней данных
        ctx: Контекст для логирования
    
    Returns:
        ToolResult с историческими данными и статистикой
    """
    tool_name = "get_coin_history"
    
    with tracer.start_as_current_span(tool_name) as span:
        if ctx:
            await ctx.info(f"📊 Получаем данные {coin_id} за {days} дней...")
            await ctx.report_progress(progress=10, total=100)
        
        API_CALLS.labels(
            service="mcp",
            endpoint=tool_name,
            status="started"
        ).inc()
        
        try:
            # Проверяем допустимые значения days
            allowed_days = [1, 7, 14, 30, 90, 180, 365]
            if days not in allowed_days:
                if ctx:
                    await ctx.warning(f"⚠️ Используется нестандартное значение дней: {days}. API поддерживает только: {', '.join(map(str, allowed_days))}")
            
            span.set_attribute("coin_id", coin_id)
            span.set_attribute("vs_currency", vs_currency)
            span.set_attribute("days", days)
            
            if ctx:
                await ctx.report_progress(progress=40, total=100)
            
            # Получаем данные
            history_data = get_coin_history_simple(
                coin_id=coin_id,
                vs_currency=vs_currency,
                days=days
            )
            
            if ctx:
                await ctx.report_progress(progress=70, total=100)
            
            # Рассчитываем статистику
            stats = calculate_statistics(history_data.get("prices", []))
            
            # Форматируем результат
            result = {
                "metadata": {
                    "coin_id": coin_id,
                    "vs_currency": vs_currency,
                    "days": days,
                    "interval": history_data.get("interval", "unknown"),
                    "granularity": history_data.get("granularity", "unknown"),
                    "data_points": len(history_data.get("prices", [])),
                    "is_pro_api": history_data.get("is_pro_api", False),
                    "is_mock_data": history_data.get("is_mock", False),
                    "cache_info": history_data.get("cache_info", {}),
                    "api_restrictions": {
                        "free_api_limit_days": 365,
                        "allowed_days": [1, 7, 14, 30, 90, 180, 365],
                        "max_data_points": 1000
                    }
                },
                "statistics": stats,
                "data_summary": {
                    "price_data_points": len(history_data.get("prices", [])),
                    "market_cap_data_points": len(history_data.get("market_caps", [])),
                    "volume_data_points": len(history_data.get("total_volumes", []))
                },
                "raw_data_available": {
                    "prices": len(history_data.get("prices", [])) > 0,
                    "market_caps": len(history_data.get("market_caps", [])) > 0,
                    "total_volumes": len(history_data.get("total_volumes", [])) > 0
                }
            }
            
            if ctx:
                await ctx.report_progress(progress=90, total=100)
            
            # Форматируем текст для вывода
            formatted_text = create_history_report(result, coin_id, vs_currency, days)
            
            if ctx:
                await ctx.report_progress(progress=100, total=100)
                await ctx.info("✅ Исторические данные успешно получены")
            
            span.set_attribute("success", True)
            span.set_attribute("data_points", len(history_data.get("prices", [])))
            span.set_attribute("price_change", stats.get("price_change_percent", 0))
            
            TOOL_CALLS.labels(tool_name=tool_name, status="success").inc()
            API_CALLS.labels(
                service="mcp",
                endpoint=tool_name,
                status="success"
            ).inc()
            
            return ToolResult(
                content=[TextContent(type="text", text=formatted_text)],
                structured_content=result,
                meta={
                    "tool_name": tool_name,
                    "coin_id": coin_id,
                    "days": days,
                    "interval": history_data.get("interval", "unknown"),
                    "price_change_percent": stats.get("price_change_percent", 0),
                    "is_mock_data": history_data.get("is_mock", False),
                    "is_pro_api": history_data.get("is_pro_api", False)
                }
            )
            
        except Exception as e:
            span.set_attribute("error", "history_error")
            span.set_attribute("error_message", str(e))
            
            TOOL_CALLS.labels(tool_name=tool_name, status="error").inc()
            CALCULATION_ERRORS.labels(tool_name=tool_name, error_type="api").inc()
            API_CALLS.labels(
                service="mcp",
                endpoint=tool_name,
                status="error"
            ).inc()
            
            if ctx:
                await ctx.error(f"❌ Ошибка получения исторических данных: {e}")
            
            from mcp.shared.exceptions import McpError, ErrorData
            raise McpError(
                ErrorData(
                    code=-32603,
                    message=f"Ошибка при получении исторических данных: {e}"
                )
            )

def create_history_report(result: Dict, coin_id: str, vs_currency: str, days: int) -> str:
    """Создать текстовый отчет из данных."""
    stats = result.get("statistics", {})
    meta = result.get("metadata", {})
    
    report = f"""
# 📈 Исторические данные: {coin_id.upper()}

## 📊 Общая информация
- **Валюта**: {vs_currency.upper()}
- **Период**: {days} дней
- **Гранулярность данных**: {meta.get('granularity', 'неизвестно')}
- **Интервал данных**: {meta.get('interval', 'неизвестно')}
- **Точек данных**: {meta.get('data_points', 0)}

## 📈 Статистика цен
"""
    
    if stats:
        report += f"""
- **Начальная цена**: {stats.get('start_price', 0):,.2f} {vs_currency.upper()}
- **Конечная цена**: {stats.get('end_price', 0):,.2f} {vs_currency.upper()}
- **Изменение**: {stats.get('price_change_percent', 0):+.2f}%
- **Минимальная цена**: {stats.get('min_price', 0):,.2f} {vs_currency.upper()}
- **Максимальная цена**: {stats.get('max_price', 0):,.2f} {vs_currency.upper()}
- **Средняя цена**: {stats.get('average_price', 0):,.2f} {vs_currency.upper()}
- **Волатильность**: {stats.get('volatility_percent', 0):.2f}%
- **Период**: {stats.get('period', 'неизвестно')}
"""
    else:
        report += "⚠️ Статистика недоступна\n"
    
    report += f"""
## 🔧 Техническая информация
- **API тип**: {'Pro API' if meta.get('is_pro_api') else 'Public API (бесплатный)'}
- **Кэширование**: {meta.get('cache_info', {}).get('duration', 'неизвестно')}
- **Обновление**: {meta.get('cache_info', {}).get('update_frequency', 'неизвестно')}
{'⚠️ Внимание: используются тестовые данные' if meta.get('is_mock_data') else '✅ Данные получены из CoinGecko API'}

## 📋 Доступные данные
- Цены: {'✅' if result['raw_data_available']['prices'] else '❌'}
- Рыночная капитализация: {'✅' if result['raw_data_available']['market_caps'] else '❌'}
- Объемы торгов: {'✅' if result['raw_data_available']['total_volumes'] else '❌'}

## ⚠️ Ограничения API
- **Бесплатный API**: ограничен 365 днями исторических данных
- **Допустимые значения дней**: 1, 7, 14, 30, 90, 180, 365
- **Кэш**: зависит от диапазона (см. техническую информацию)
- **Для произвольных дат требуется Pro API ключ**

*Обновлено: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
"""
    
    return report


# Дополнительный инструмент для получения списка криптовалют
@mcp.tool(
    name="get_crypto_list",
    description="""Получить список доступных криптовалют.
    
Возвращает список криптовалют с их ID, названиями и символами.
Можно использовать для поиска нужной криптовалюты.
"""
)
async def get_crypto_list_tool(
    search_query: Optional[str] = Field(
        None,
        description="Поисковый запрос для фильтрации криптовалют (опционально)"
    ),
    limit: int = Field(
        20,
        description="Максимальное количество результатов (по умолчанию 20)"
    ),
    ctx: Context = None
) -> ToolResult:
    """Получить список криптовалют."""
    tool_name = "get_crypto_list"
    
    with tracer.start_as_current_span(tool_name):
        if ctx:
            await ctx.info("📋 Получаем список криптовалют...")
        
        try:
            from coingecko_sdk import Coingecko
            
            API_KEY = os.getenv("COINGECKO_API_KEY", "")
            
            client = Coingecko(
                demo_api_key=API_KEY,
                environment="demo",
            )
            
            # Получаем список криптовалют
            coins_list = client.coins.list.get()
            
            # Фильтруем по поисковому запросу
            if search_query:
                search_lower = search_query.lower()
                coins_list = [
                    coin for coin in coins_list
                    if search_lower in coin.get("id", "").lower() or 
                       search_lower in coin.get("name", "").lower() or
                       search_lower in coin.get("symbol", "").lower()
                ]
            
            # Ограничиваем количество
            coins_list = coins_list[:limit]
            
            # Форматируем результат
            result = {
                "total_count": len(coins_list),
                "coins": coins_list,
                "search_query": search_query,
                "limit": limit,
                "timestamp": datetime.now().isoformat()
            }
            
            # Создаем текстовое представление
            coins_text = "\n".join([
                f"- **{coin.get('name', 'Unknown')}** ({coin.get('symbol', 'N/A').upper()}): `{coin.get('id', 'unknown')}`"
                for coin in coins_list
            ])
            
            formatted_text = f"""
# 📋 Список криптовалют

## 🔍 Поиск: {search_query or 'все криптовалюты'}
## 📊 Найдено: {len(coins_list)} криптовалют

{coins_text}

## 💡 Как использовать:
Используйте `id` из списка выше для инструментов:
- `get_coin_history(coin_id="bitcoin", days=30)`
- `ruble_to_bitcoin_converter(coin_id="ethereum", ...)`

*Обновлено: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
"""
            
            TOOL_CALLS.labels(tool_name=tool_name, status="success").inc()
            
            return ToolResult(
                content=[TextContent(type="text", text=formatted_text)],
                structured_content=result,
                meta={
                    "tool_name": tool_name,
                    "total_count": len(coins_list),
                    "search_query": search_query,
                    "limit": limit
                }
            )
            
        except Exception as e:
            TOOL_CALLS.labels(tool_name=tool_name, status="error").inc()
            
            if ctx:
                await ctx.error(f"❌ Ошибка получения списка: {e}")
            
            # Возвращаем базовый список популярных криптовалют
            popular_coins = [
                {"id": "bitcoin", "name": "Bitcoin", "symbol": "btc"},
                {"id": "ethereum", "name": "Ethereum", "symbol": "eth"},
                {"id": "tether", "name": "Tether", "symbol": "usdt"},
                {"id": "binancecoin", "name": "BNB", "symbol": "bnb"},
                {"id": "solana", "name": "Solana", "symbol": "sol"},
                {"id": "ripple", "name": "XRP", "symbol": "xrp"},
                {"id": "cardano", "name": "Cardano", "symbol": "ada"},
                {"id": "dogecoin", "name": "Dogecoin", "symbol": "doge"},
                {"id": "polkadot", "name": "Polkadot", "symbol": "dot"},
                {"id": "matic-network", "name": "Polygon", "symbol": "matic"}
            ]
            
            result = {
                "total_count": len(popular_coins),
                "coins": popular_coins,
                "search_query": search_query,
                "limit": limit,
                "is_fallback": True,
                "timestamp": datetime.now().isoformat()
            }
            
            coins_text = "\n".join([
                f"- **{coin['name']}** ({coin['symbol'].upper()}): `{coin['id']}`"
                for coin in popular_coins
            ])
            
            formatted_text = f"""
# 📋 Список популярных криптовалют

## ⚠️ Используется базовый список (API недоступен)
## 📊 Количество: {len(popular_coins)} криптовалют

{coins_text}

*Обновлено: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
"""
            
            return ToolResult(
                content=[TextContent(type="text", text=formatted_text)],
                structured_content=result,
                meta={
                    "tool_name": tool_name,
                    "total_count": len(popular_coins),
                    "is_fallback": True
                }
            )