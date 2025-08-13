from datetime import datetime, timezone
from collections import defaultdict
import asyncio
import aiohttp
import logging
import sys

import ccxt.async_support as ccxt

import pytz

# Настройка логгера
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('funding_rate_fetcher.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

SUPPORTED_EXCHANGES = ["binance", "bybit", "mexc", "bitget", 
                "bingx", "gateio", "kucoin", "coinex"]

class FundingRateFetcher:
    def __init__(self, exchange_name: str):
        self.exchange_name = exchange_name.lower()
        self.exchange = self._initialize_exchange()
        self.local_tz = pytz.timezone("Asia/Almaty")
        self.logger = logging.getLogger(f"{__name__}.{exchange_name}")

    def _initialize_exchange(self):
        if self.exchange_name == 'binance':
            exchange = ccxt.binance({
                'options': {
                    'defaultType': 'future',
                }
            })
        elif self.exchange_name == 'bybit':
            exchange = ccxt.bybit({
                'options': {
                    'defaultType': 'future',
                }
            })
        elif self.exchange_name == 'bitget':
            exchange = ccxt.bitget({
                'options': {
                    'defaultType': 'future',
                }
            })
        elif self.exchange_name == 'mexc':
            exchange = ccxt.mexc({
                'options': {
                    'defaultType': 'future',
                }
            })
        elif self.exchange_name == 'bingx':
            exchange = ccxt.bingx({
                'options': {
                    'defaultType': 'future',
                }
            })
        elif self.exchange_name == 'gateio':
            exchange = ccxt.gateio({
                'options': {
                    'defaultType': 'future',
                }
            })
        elif self.exchange_name in ("kucoin", "kucoinfutures"):     #  >>> KUCOIN
            exchange = ccxt.kucoinfutures({
                "options": {"defaultType": "swap"}                  # USDT‑перпетуалы
            })
        
        elif self.exchange_name == "coinex":
            exchange = ccxt.coinex({
                "options": {"defaultType": "swap"}
            })
            
        else:
            raise ValueError(f"Биржа '{self.exchange_name}' не поддерживается")
        
        return exchange

    async def load_markets(self):
        try:
            self.markets = await self.exchange.load_markets()
            self.symbols = [
                symbol for symbol, market in self.markets.items()
                if market.get("contract", False) and market.get("quote") == "USDT"
                # and market.get("active", False)
            ]
            self.logger.info(f"Загружено {len(self.symbols)} символов для {self.exchange_name}")
            
        except Exception as e:
            self.logger.error(f"Ошибка загрузки рынков для {self.exchange_name}: {e}")
            self.symbols = []  # Ensure symbols is initialized even if load_markets fails

    async def fetch_funding_rate(self, symbol):
        try:
            data = await self.exchange.fetch_funding_rate(symbol)

            return {
                "symbol": symbol,
                "rate": data["fundingRate"],
            }
            
        except Exception as e:
            self.logger.debug(f"Ошибка получения funding rate для {symbol}: {e}")
            return None

    async def get_volume_24h(self, symbol):
        try:
            ticker = await self.exchange.fetch_ticker(symbol)
        
            return ticker.get('quoteVolume', 0)
        
        except Exception as e:
            self.logger.debug(f"Ошибка получения объема для {symbol}: {e}")
            return 0

    def convert_symbol_for_api(self, symbol):
        
        if self.exchange_name == "binance":
            return symbol.replace("/", "").replace(":USDT", "")
        elif self.exchange_name == "bybit":
            return symbol.replace("/", "").replace(":USDT", "")
    
        elif self.exchange_name == "bitget":
            return symbol.replace("/", "").replace(":USDT", "")
    
        elif self.exchange_name == "bingx":
            return symbol.replace("/", "-").replace(":USDT", "")
    
        elif self.exchange_name == "mexc":
            return symbol.replace("/", "_").replace(":USDT", "")
    
        elif self.exchange_name == "gateio":
            return symbol.replace("/", "_").replace(":USDT", "")
        
        elif self.exchange_name in ("kucoin", "kucoinfutures"):    
            return symbol.replace("/", "").replace(":USDT", "") + "M"
        
        elif self.exchange_name == "coinex":
            return symbol.replace("/", "").replace(":USDT", "")

        return symbol
    
    def convert_timestamp_to_local(self, timestamp):
        if timestamp is None:
            return None
        try:
            if timestamp > 1e12:
                dt_utc = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
            else:
                dt_utc = datetime.fromtimestamp(timestamp, tz=timezone.utc)
            
            dt_local = dt_utc.astimezone(self.local_tz)
            
            return dt_local.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as e:
            self.logger.debug(f"Ошибка конвертации времени {timestamp}: {e}")
            return None
    
    async def fetch_funding_data(self, session, symbol):
        
        api_symbol = self.convert_symbol_for_api(symbol)
        params = None
        
        try:
            if self.exchange_name == 'binance':
                url = "https://fapi.binance.com/fapi/v1/premiumIndex"
                params = {"symbol": api_symbol}
                
            elif self.exchange_name == 'bybit':
                url = "https://api.bybit.com/v5/market/tickers"
                params = {"category": "linear", "symbol": api_symbol}
                
            elif self.exchange_name == 'bitget':
                url = "https://api.bitget.com/api/v2/mix/market/current-fund-rate"
                params = {"symbol": api_symbol, "productType": "usdt-futures"}
                
            elif self.exchange_name == 'mexc':
                url = f"https://contract.mexc.com/api/v1/contract/funding_rate/{api_symbol}"
                
            elif self.exchange_name == 'bingx':
                print(api_symbol)
                url = "https://open-api.bingx.com/openApi/swap/v2/quote/premiumIndex"
                params = {"symbol": api_symbol}
                
            elif self.exchange_name == 'gateio':
                url = "https://api.gateio.ws/api/v4/futures/usdt/contracts"
                params = {"contract": api_symbol}
            
            elif self.exchange_name in ("kucoin", "kucoinfutures"): 
                url = f"https://api-futures.kucoin.com/api/v1/funding-rate/{api_symbol}/current"
            
            elif self.exchange_name == "coinex":
                url = f"https://api.coinex.com/v2/futures/funding-rate?market={api_symbol}"
        
            else:
                return None

            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self.parse_funding_data(data, api_symbol)
                else:
                    self.logger.warning(f"HTTP {response.status} для {symbol} на {self.exchange_name}")
                    return {
                        "exchange": self.exchange_name,
                        "symbol": symbol,
                        "rate": None,
                        "nextFundingTime": None
                    }
                    
        except Exception as e:
            self.logger.debug(f"Ошибка получения данных funding для {symbol} на {self.exchange_name}: {e}")
            
        return {
            "exchange": self.exchange_name,
            "symbol": symbol,
            "rate": None,
            "nextFundingTime": None
        }

    def parse_funding_data(self, data, symbol):
        try:
            result = {
                "exchange": self.exchange_name,
                "symbol": symbol,
                "rate": None,
                "nextFundingTime": None
            }
            
            if self.exchange_name == 'binance':
                result["rate"] = float(data.get('lastFundingRate', 0))
                result["nextFundingTime"] = self.convert_timestamp_to_local(data.get('nextFundingTime'))
                
                
            elif self.exchange_name == 'bybit':
                if 'result' in data and 'list' in data['result'] and data['result']['list']:
                    item = data['result']['list'][0]
                    result["rate"] = float(item.get('fundingRate', 0))
                    ts = int(item.get("nextFundingTime", 0))
                    result["nextFundingTime"] = self.convert_timestamp_to_local(ts)
                
                    
            elif self.exchange_name == 'bitget':
                if 'data' in data and data["data"]:
                    item = data["data"][0]
                    result["rate"] = float(item['fundingRate'])
                    ts = item["nextUpdate"]
                    if ts is not None:
                        ts = int(ts)
                        result["nextFundingTime"] = self.convert_timestamp_to_local(ts)
                    else:
                        result["nextFundingTime"] = None
                    
                
            elif self.exchange_name == 'mexc':
                if 'data' in data and data["data"]:
                    item = data["data"]
                    result["rate"] = float(item.get('fundingRate', 0))
                    ts = int(item.get("nextSettleTime", 0))
                    result["nextFundingTime"] = self.convert_timestamp_to_local(ts)   
                else:
                    self.logger.debug(f"Unexpected MEXC data format for {symbol}: {data}")
                    

            elif self.exchange_name == 'bingx':
                if 'data' in data:
                    item = data["data"]
                    print("BITGET SYMBOL: ", item.get("symbol"))
                    result["rate"] = float(item.get('lastFundingRate', 0))
                    ts = int(item.get("nextFundingTime"))
                    result["nextFundingTime"] = self.convert_timestamp_to_local(ts)
                    
                    
            elif self.exchange_name == 'gateio':
                if isinstance(data, list) and data:
                    item = data[0]
                    result["rate"] = None 
                    ts = item.get("funding_next_apply")
                    result["nextFundingTime"] = self.convert_timestamp_to_local(ts)
                    
            elif self.exchange_name in ("kucoin", "kucoinfutures"): 
                if data.get("data"):
                    item = data["data"]
                    result["rate"] = float(item.get("value", 0))
                    ts = int(item.get("fundingTime", 0))
                    result["nextFundingTime"] = self.convert_timestamp_to_local(ts)
                    
            elif self.exchange_name == "coinex":
                if isinstance(data, dict) and "data" in data:
                    item = data["data"][0]
                    result["rate"] = float(item.get("latest_funding_rate", 0))
                    ts = int(item.get("latest_funding_time"))
                    result["nextFundingTime"] = self.convert_timestamp_to_local(ts)
                    

                    
            return result
            
        except Exception as e:
            self.logger.error(f"Ошибка парсинга данных funding для {symbol}({self.exchange_name}): {e}")
            return {
                "exchange": self.exchange_name,
                "symbol": symbol,
                "rate": None,
                "nextFundingTime": None
            }

    async def close(self):
        await self.exchange.close()


async def fetch_funding_info(fetcher, symbol):
    try:
        rate_data = await fetcher.fetch_funding_rate(symbol)
        if not rate_data:
            return None

        
        volume = await fetcher.get_volume_24h(symbol)
        
        # if fetcher.exchange_name == "mexc":
        #     fetcher.logger.debug(f"{fetcher.exchange_name} {symbol} volume: {volume}")
            
            
        return {
            "symbol": symbol,
            "volume": volume,
            "rate": rate_data["rate"]
        }
        
    except Exception as e:
        fetcher.logger.debug(f"Ошибка получения funding info для {symbol} на {fetcher.exchange_name}: {e}")
        return None

async def enhance_with_funding_data(fetcher, filtered_results):
    if not filtered_results:
        return []
    
    async with aiohttp.ClientSession() as session:
        enhanced_results = []
        
        for item in filtered_results:
            try:
                funding_data = await fetcher.fetch_funding_data(session, item["symbol"])
                
                enhanced_item = {
                    "exchange": fetcher.exchange_name,
                    "symbol": item["symbol"],
                    "volume": item["volume"],
                    "rate": funding_data["rate"] if funding_data["rate"] is not None else item["rate"],
                    "nextFundingTime": funding_data["nextFundingTime"]
                }
                
                enhanced_results.append(enhanced_item)
            except Exception as e:
                fetcher.logger.error(f"Ошибка при улучшении данных для {item['symbol']} на {fetcher.exchange_name}: {e}")
            
            await asyncio.sleep(0.1)
    
    return enhanced_results

def normalize_symbol(symbol):
    base_symbol = symbol.replace("/USDT:USDT", "").replace("/USDT", "")
    return base_symbol

def find_arbitrage_opportunities(all_results, min_spread=0.1):
    symbol_groups = defaultdict(list)

    for result in all_results:
        if result["rate"] is not None:
            normalized_symbol = normalize_symbol(result["symbol"])
            symbol_groups[normalized_symbol].append(result)
            
    arbitrage_opportunities = []
    
    for symbol, exchanges_data in symbol_groups.items():
        if len(exchanges_data) < 2:
            continue
        
        exchanges_data.sort(key=lambda x: x["rate"])
        
        lowest_rate = exchanges_data[0]
        highest_rate = exchanges_data[-1]
        
        spread = (highest_rate["rate"] - lowest_rate["rate"]) * 100
        
        if abs(spread) >= min_spread:
            arbitrage_opportunities.append({
                "symbol": symbol,
                "lowest_exchange": lowest_rate["exchange"],
                "lowest_rate": lowest_rate["rate"],
                "highest_exchange": highest_rate["exchange"],
                "highest_rate": highest_rate["rate"],
                "spread": spread,
                "strategy": f"🟢 Long - {lowest_rate['exchange'].upper()}({round(lowest_rate['rate'] * 100, 2)}%), 🔴 Short - {highest_rate['exchange'].upper()}({round(highest_rate['rate'] * 100, 2)}%)", 
                "all_exchanges": exchanges_data,
                "funding_time_lowest": lowest_rate.get("nextFundingTime", "N/A"),
                "funding_time_highest": highest_rate.get("nextFundingTime", "N/A"),
            })
        
    return arbitrage_opportunities

async def process_exchange(exchange, all_results:list):
    fetcher = FundingRateFetcher(exchange)
    await fetcher.load_markets()

    tasks = []
    for symbol in fetcher.symbols:
        tasks.append(fetch_funding_info(fetcher, symbol))

    results = await asyncio.gather(*tasks)

    filtered = [
        item for item in results
        if item and item["rate"] is not None and abs(item["rate"] * 100) >= 0.1
        # and item["volume"] >= 200_000
    ]
    
    enhanced_filtered = await enhance_with_funding_data(fetcher, filtered)
    
    all_results.extend(enhanced_filtered)
    
    await fetcher.close()

    logger.info(f"Биржа: {exchange}")

    if not enhanced_filtered:
        logger.info("Монеты с подходящей ставкой не найдены")
    else:
        for item in enhanced_filtered:
            rate_percent = round(item["rate"] * 100, 2) if item["rate"] is not None else "N/A"
            next_time = item["nextFundingTime"] or "N/A"
            
            result = {
                "exchange": item["exchange"],
                "symbol": item["symbol"],
                "volume": item["volume"],
                "rate": f"{rate_percent:+.2f}%" if rate_percent != "N/A" else "N/A",
                "nextFundingTime": next_time
            }
            logger.info(f"  {result}")
    
    logger.info("")


async def main():
    start_time = datetime.now()
    logger.info("Начинаем сбор данных funding rates...")
    
    all_results = []

    tasks = [process_exchange(name, all_results) for name in SUPPORTED_EXCHANGES]
    await asyncio.gather(*tasks)
    
    all_results.sort(key=lambda x: x["rate"] if x["rate"] is not None else -999, reverse=False)

    logger.info("\n=== ИТОГОВЫЕ РЕЗУЛЬТАТЫ ===")
    for item in all_results:
        rate_percent = round(item["rate"] * 100, 2) if item["rate"] is not None else "N/A"
        logger.info(f"{item['exchange']:7}  {item['symbol']:15} {rate_percent:+}%  Next: {item['nextFundingTime'] or 'N/A'}")
    
    
    logger.info("\n=== АРБИТРАЖНЫЕ ВОЗМОЖНОСТИ ===")
    arbitrage_opportunities = find_arbitrage_opportunities(all_results)
    
    if arbitrage_opportunities:
        arbitrage_opportunities.sort(key=lambda x: abs(x["spread"]), reverse=True)
    
        logger.info(f"Найдено ({len(arbitrage_opportunities)}) арбитражных возможностей")
        logger.info("")
        
        for i, opp in enumerate(arbitrage_opportunities[:20], 1): 
            logger.info("=====================================")
            
            logger.info(f"{i:2d}. {opp['symbol']} | Спред: {round(opp['spread'], 2)}%")
            logger.info(f"{opp['strategy']}")
            logger.info("Время расчета: ")
            logger.info(f"{opp['lowest_exchange']} - {opp['funding_time_lowest']} / {opp['highest_exchange']} - {opp['funding_time_highest']}")

            exchanges = ', '.join(
                [f"{ex['exchange']}({ex['rate'] * 100:+.2f}%)" for ex in opp['all_exchanges']]
            )
            
            logger.info(f"Доступные биржи: ")
            logger.info(exchanges)
            
            logger.info("=====================================")
            logger.info("")

            
    else:
        logger.info("Арбитражных возможностей не найдено")
        
    elapsed = datetime.now() - start_time
    
    logger.info("")
    logger.info(f"\nВремя потраченное на нахождение: {elapsed.total_seconds() / 60:.2f} минут")


if __name__ == '__main__':
    asyncio.run(main())