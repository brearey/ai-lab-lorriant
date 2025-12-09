"""Инструмент для конвертации рублей в биткоины."""

import os
import datetime

from fastmcp import Context
from mcp.types import TextContent
from opentelemetry import trace
from pydantic import Field
from typing import Optional

from mcp_instance import mcp
from metrics import TOOL_CALLS, CALCULATION_ERRORS, API_CALLS
from .utils import ToolResult, format_calculation_result

# Third-party
from dotenv import load_dotenv, find_dotenv

# Load environment variables
load_dotenv(find_dotenv())

tracer = trace.get_tracer(__name__)

# Константы
USD_TO_RUB = 76.09  # Курс доллара к рублю

def get_bitcoin_price() -> float:
    """Получить текущую цену биткоина в USD."""
    try:
        from coingecko_sdk import Coingecko
        
        # Получаем API ключ из переменных окружения
        API_KEY = os.getenv("COINGECKO_API_KEY", "")
        
        client = Coingecko(
            demo_api_key=API_KEY if API_KEY else None,
            environment="demo" if not API_KEY else "production",
        )

        price_data = client.simple.price.get(
            vs_currencies="usd",
            ids="bitcoin",
        )
        return price_data["bitcoin"]["usd"]
    except Exception as e:
        # Если не удалось получить актуальный курс, используем запасной вариан
        fallback_price = float(os.getenv("BITCOIN_FALLBACK_PRICE", "45000.0"))
        print(f"⚠️ Не удалось получить актуальный курс биткоина, используем запасной: {fallback_price} USD. Ошибка: {e}")
        return fallback_price

@mcp.tool(
    name="ruble_to_bitcoin_converter",
    description="""Конвертер рублей в биткоины.

Конвертирует указанную сумму в рублях в биткоины по текущему курсу.
Учитывает курс доллара к рублю и текущую цену биткоина в USD.
Показывает подробную информацию о конвертации и расчетах.
"""
)
async def ruble_to_bitcoin_converter(
    ruble_amount: float = Field(
        ...,
        description="Сумма в рублях для конвертации в биткоины (≥ 0, ≤ лимита)"
    ),
    bitcoin_price_usd: Optional[float] = Field(
        None,
        description="Цена биткоина в USD (опционально, если не указано - берется актуальный курс)"
    ),
    usd_to_rub_rate: Optional[float] = Field(
        None,
        description="Курс USD к RUB (опционально, по умолчанию 76.09)"
    ),
    ctx: Context = None
) -> ToolResult:
    """
    Конвертер рублей в биткоины.

    Конвертирует указанную сумму в рублях в биткоины по текущему курсу.
    Учитывает курс доллара к рублю и текущую цену биткоина в USD.

    Args:
        ruble_amount: Сумма в рублях для конвертации в биткоины (≥ 0, ≤ лимита).
        bitcoin_price_usd: Цена биткоина в USD (опционально).
        usd_to_rub_rate: Курс USD к RUB (опционально).
        ctx: Контекст для логирования и прогресс-отчетов.

    Returns:
        ToolResult: Результат конвертации с деталями расчета.

    Raises:
        McpError: При неверных параметрах или ошибках расчета.
    """
    tool_name = "ruble_to_bitcoin_converter"
    
    with tracer.start_as_current_span(tool_name) as span:
        span.set_attribute("ruble_amount", ruble_amount)
        span.set_attribute("bitcoin_price_usd", bitcoin_price_usd or 0)
        span.set_attribute("usd_to_rub_rate", usd_to_rub_rate or USD_TO_RUB)
        
        if ctx:
            await ctx.info(f"💱 Конвертируем {ruble_amount} RUB в биткоины...")
            await ctx.report_progress(progress=0, total=100)
        
        API_CALLS.labels(
            service="mcp",
            endpoint=tool_name,
            status="started"
        ).inc()
        
        try:
            # Валидация параметров
            if ruble_amount < 0:
                from mcp.shared.exceptions import McpError, ErrorData
                raise McpError(
                    ErrorData(
                        code=-32602,
                        message="Сумма в рублях не может быть отрицательной."
                    )
                )
            
            if ruble_amount > 1000000000:  # 1 миллиард рублей
                if ctx:
                    await ctx.warning(f"⚠️ Сумма {ruble_amount} RUB очень большая, проверьте правильность ввода.")
            
            # Устанавливаем курсы
            usd_rate = usd_to_rub_rate if usd_to_rub_rate is not None else USD_TO_RUB
            btc_price = bitcoin_price_usd
            
            if ctx:
                await ctx.report_progress(progress=30, total=100)
            
            # Получаем актуальную цену биткоина, если не указана
            if btc_price is None:
                if ctx:
                    await ctx.info("📊 Получаем актуальный курс биткоина...")
                btc_price = get_bitcoin_price()
            
            if ctx:
                await ctx.report_progress(progress=60, total=100)
                await ctx.info(f"✅ Курсы: 1 USD = {usd_rate} RUB, 1 BTC = {btc_price} USD")
            
            # Выполняем расчеты
            # 1. Рубли → Доллары
            usd_amount = ruble_amount / usd_rate
            
            # 2. Доллары → Биткоины
            bitcoin_amount = usd_amount / btc_price
            
            # 3. Обратный расчет (1 биткоин в рублях)
            one_btc_in_rub = btc_price * usd_rate
            
            # 4. Процент от 1 биткоина
            percentage_of_btc = (bitcoin_amount / 1) * 100
            
            if ctx:
                await ctx.report_progress(progress=90, total=100)
            
            # Формируем результат
            result = {
                "summary": {
                    "ruble_amount": ruble_amount,
                    "bitcoin_amount": bitcoin_amount,
                    "usd_amount": usd_amount,
                    "one_btc_in_rub": one_btc_in_rub,
                    "percentage_of_btc": percentage_of_btc,
                    "exchange_rates": {
                        "usd_to_rub": usd_rate,
                        "btc_to_usd": btc_price,
                        "btc_to_rub": one_btc_in_rub
                    }
                },
                "conversion_details": {
                    "steps": [
                        {
                            "step": 1,
                            "description": "Конвертация RUB → USD",
                            "formula": f"{ruble_amount} RUB / {usd_rate} (курс USD/RUB)",
                            "result": f"{usd_amount:.2f} USD"
                        },
                        {
                            "step": 2,
                            "description": "Конвертация USD → BTC",
                            "formula": f"{usd_amount:.2f} USD / {btc_price} (цена BTC в USD)",
                            "result": f"{bitcoin_amount:.8f} BTC"
                        }
                    ]
                },
                "comparison": {
                    "percentage_of_one_btc": f"{percentage_of_btc:.6f}%",
                    "satoshi_amount": bitcoin_amount * 100_000_000,  # 1 BTC = 100,000,000 сатоши
                    "micro_btc": bitcoin_amount * 1_000_000  # 1 BTC = 1,000,000 μBTC
                }
            }
            
            if ctx:
                await ctx.report_progress(progress=100, total=100)
                await ctx.info(f"✅ Конвертация завершена: {ruble_amount} RUB = {bitcoin_amount:.8f} BTC")
            
            # Форматируем текст для вывода
            formatted_text = f"""
# 💱 Конвертация рублей в биткоины

## 📊 Исходные данные
- Сумма в рублях: **{ruble_amount:,.2f} RUB**
- Курс USD/RUB: **{usd_rate} RUB** за 1 USD
- Цена биткоина: **{btc_price:,.2f} USD** за 1 BTC

## 📈 Результат конвертации
**{ruble_amount:,.2f} RUB** = **{bitcoin_amount:.8f} BTC** (≈ {bitcoin_amount:.2e} BTC)

### 💰 Промежуточные значения:
1. **{ruble_amount:,.2f} RUB** → **{usd_amount:,.2f} USD**
2. **{usd_amount:,.2f} USD** → **{bitcoin_amount:.8f} BTC**

### 🔄 Обратные курсы:
- 1 BTC = **{one_btc_in_rub:,.2f} RUB**
- 1 BTC = **{btc_price:,.2f} USD**
- 1 USD = **{usd_rate} RUB**

### 📊 Сравнение:
- Это **{percentage_of_btc:.6f}%** от 1 биткоина
- В сатоши: **{result['comparison']['satoshi_amount']:,.0f} sat** (1 BTC = 100M sat)
- В микро-биткоинах: **{result['comparison']['micro_btc']:,.2f} μBTC**

## 💡 Дополнительная информация
{'⚠️ Использован ручной курс биткоина' if bitcoin_price_usd is not None else '✅ Использован актуальный курс с CoinGecko'}
{'⚠️ Использован ручной курс USD/RUB' if usd_to_rub_rate is not None else '✅ Использован стандартный курс USD/RUB'}

*Обновлено: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
"""
            
            span.set_attribute("success", True)
            span.set_attribute("bitcoin_amount", bitcoin_amount)
            span.set_attribute("usd_amount", usd_amount)
            span.set_attribute("percentage_of_btc", percentage_of_btc)
            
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
                    "ruble_amount": ruble_amount,
                    "bitcoin_amount": bitcoin_amount,
                    "bitcoin_price_usd": btc_price,
                    "usd_to_rub_rate": usd_rate,
                    "one_btc_in_rub": one_btc_in_rub,
                    "percentage_of_btc": percentage_of_btc,
                }
            )
            
        except Exception as e:
            span.set_attribute("error", "conversion_error")
            span.set_attribute("error_message", str(e))
            
            TOOL_CALLS.labels(tool_name=tool_name, status="error").inc()
            CALCULATION_ERRORS.labels(tool_name=tool_name, error_type="conversion").inc()
            API_CALLS.labels(
                service="mcp",
                endpoint=tool_name,
                status="error"
            ).inc()
            
            if ctx:
                await ctx.error(f"❌ Ошибка конвертации: {e}")
            
            from mcp.shared.exceptions import McpError, ErrorData
            raise McpError(
                ErrorData(
                    code=-32603,
                    message=f"Ошибка при конвертации: {e}"
                )
            )


# Дополнительный инструмент для получения текущего курса биткоина
@mcp.tool(
    name="get_bitcoin_price",
    description="""Получить текущую цену биткоина в USD и RUB.
    
Показывает актуальную цену биткоина с использованием CoinGecko API.
"""
)
async def get_bitcoin_price_tool(
    ctx: Context = None
) -> ToolResult:
    """
    Получить текущую цену биткоина.
    
    Args:
        ctx: Контекст для логирования.
        
    Returns:
        ToolResult: Текущая цена биткоина.
    """
    tool_name = "get_bitcoin_price"
    
    with tracer.start_as_current_span(tool_name):
        if ctx:
            await ctx.info("📊 Получаем текущий курс биткоина...")
        
        try:
            # Получаем цену биткоина
            btc_price_usd = get_bitcoin_price()
            btc_price_rub = btc_price_usd * USD_TO_RUB
            
            result = {
                "bitcoin_price": {
                    "usd": btc_price_usd,
                    "rub": btc_price_rub,
                    "usd_to_rub_rate": USD_TO_RUB,
                    "timestamp": datetime.datetime.now().isoformat()
                }
            }
            
            formatted_text = f"""
# ₿ Текущий курс биткоина

## 📊 Курсы на {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

### 💵 В долларах (USD):
**1 BTC = {btc_price_usd:,.2f} USD**

### ₽ В рублях (RUB):
**1 BTC = {btc_price_rub:,.2f} RUB**

### 🔄 Курс обмена:
- 1 USD = {USD_TO_RUB} RUB
- 1 BTC = {btc_price_usd:,.2f} USD
- 1 BTC = {btc_price_rub:,.2f} RUB

## 💡 Информация:
- Данные получены через CoinGecko API
- Цена обновляется в реальном времени
- Курс USD/RUB фиксирован: {USD_TO_RUB}

*Для конвертации рублей в биткоины используйте инструмент `ruble_to_bitcoin_converter`*
"""
            
            TOOL_CALLS.labels(tool_name=tool_name, status="success").inc()
            
            return ToolResult(
                content=[TextContent(type="text", text=formatted_text)],
                structured_content=result,
                meta={
                    "tool_name": tool_name,
                    "bitcoin_price_usd": btc_price_usd,
                    "bitcoin_price_rub": btc_price_rub,
                    "timestamp": datetime.datetime.now().isoformat()
                }
            )
            
        except Exception as e:
            TOOL_CALLS.labels(tool_name=tool_name, status="error").inc()
            CALCULATION_ERRORS.labels(tool_name=tool_name, error_type="api").inc()
            
            if ctx:
                await ctx.error(f"❌ Ошибка получения курса: {e}")
            
            from mcp.shared.exceptions import McpError, ErrorData
            raise McpError(
                ErrorData(
                    code=-32603,
                    message=f"Ошибка при получении курса биткоина: {e}"
                )
            )