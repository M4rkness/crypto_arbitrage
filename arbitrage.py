# import ccxt.async_support as ccxt
# import asyncio
# import websockets
# import json
# import logging
# from typing import Optional, List

# from tqdm.asyncio import tqdm_asyncio
# from tqdm import tqdm


# # Настройка логирования
# logging.basicConfig(
#     level=logging.INFO,
#     format="%(asctime)s [%(levelname)s] %(message)s",
#     handlers=[
#         logging.FileHandler("arbitrage.log"),
#         logging.StreamHandler()
#     ]
# )
# logger = logging.getLogger(__name__)


# tickers = {}


# def chunkify(lst: List[str], size: int) -> List[List[str]]:
#     """Разбивает список на чанки указанного размера."""
#     return [lst[i:i + size] for i in range(0, len(lst), size)]


# # normalize
# def normalize_symbol(symbol: str) -> str:
#     return symbol.split(":")[0].replace("/", "")

# def normalize_symbol_for_mexc(symbol: str) -> str:
#     return symbol.split(":")[0].replace("/", "_")

# #generic
# async def load_common_symbols():
#     """Загрузка общих торговых пар для Bitget и MEXC."""
#     bitget = ccxt.bitget({"enableRateLimit": True})
#     mexc = ccxt.mexc({"enableRateLimit": True})
#     try:
#         bitget_markets = await bitget.load_markets()
#         mexc_markets = await mexc.load_markets()




#         bitget_pairs = [
#             symbol for symbol, market in bitget_markets.items()
#             if market.get("swap", False) and market.get("settle", "") == "USDT"
#         ]


#         mexc_pairs = [
#             symbol for symbol, market in mexc_markets.items()
#             if market.get("swap", False) and market.get("settle", "") == "USDT"
#         ]

#         logger.debug("Длина", bitget_pairs, mexc_pairs)


#         normalized_bitget = {normalize_symbol(s): s for s in bitget_pairs}
#         normalized_mexc = {normalize_symbol(s): s for s in mexc_pairs}


#         common_normalized = set(normalized_bitget.keys()) & set(normalized_mexc.keys())
#         common_pairs = [normalized_bitget[n] for n in common_normalized]
#         logger.info(f"Найдено {len(common_pairs)} общих пар")
#         return common_pairs
#     except Exception as e:
#         logger.error(f"Ошибка загрузки рынков: {e}")
#         return []
#     finally:
#         await bitget.close()
#         await mexc.close()


# async def filtered_by_volume(min_volume_usdt):
#     result = []
#     logger.info(f"🔎 Фильтрация пар по объему >= ${min_volume_usdt:,}")

#     # Отладка: выведем некоторые примеры ключей и значений
#     sample_keys = list(tickers.keys())[:5]  # Первые 5 ключей для примера
#     logger.info(f"Примеры ключей в tickers: {sample_keys}")

#     for key in sample_keys:
#         logger.info(f"Структура данных для {key}: {tickers[key]}")

#     # Проверим, есть ли вообще ключи, начинающиеся с "bitget_"
#     bitget_keys = [k for k in tickers.keys() if k.startswith("bitget_")]
#     logger.info(f"Найдено {len(bitget_keys)} ключей, начинающихся с 'bitget_'")

#     if bitget_keys:
#         # Посмотрим на структуру первого элемента
#         first_key = bitget_keys[0]
#         logger.info(f"Пример данных Bitget: {first_key} -> {tickers[first_key]}")

#     for symbol in tqdm(tickers.keys(), desc="Фильтрация по объему", ncols=100):
#         if not symbol.startswith("bitget_"):
#             continue  # игнорируем MEXC

#         try:
#             base_symbol = symbol.replace("bitget_", "")

#             # Проверим разные форматы для MEXC
#             mexc_symbol_variants = [
#                 f"mexc_{base_symbol}",  # Прямой формат
#                 f"mexc_{base_symbol.replace('USDT', '_USDT')}",  # Формат с подчеркиванием
#             ]

#             # Найдем правильный формат для MEXC
#             mexc_symbol = None
#             for variant in mexc_symbol_variants:
#                 if variant in tickers:
#                     mexc_symbol = variant
#                     break

#             if not mexc_symbol:
#                 continue  # Нет соответствующей пары на MEXC

#             # Проверим наличие нужных полей
#             ticker_data = tickers[symbol]
#             price_field = None
#             volume_field = None

#             # Определим правильные поля для цены и объема
#             if "price" in ticker_data:
#                 price_field = "price"
#             elif "last" in ticker_data:
#                 price_field = "last"

#             if "volume" in ticker_data:
#                 volume_field = "volume"
#             elif "baseVolume" in ticker_data:
#                 volume_field = "baseVolume"

#             if not price_field or not volume_field:
#                 logger.warning(f"Не найдены поля цены или объема для {symbol}: {ticker_data}")
#                 continue

#             price = float(ticker_data[price_field])
#             volume = float(ticker_data[volume_field])
#             volume_usdt = price * volume

#             if volume_usdt >= min_volume_usdt:
#                 result.append(base_symbol)
#                 logger.info(f"Найдена пара с достаточным объемом: {base_symbol}, объем: ${volume_usdt:,.2f}")
#         except Exception as e:
#             logger.warning(f"Ошибка при обработке {symbol}: {e}")

#     return result


# async def wait_for_ticker_data(symbols, timeout=30):
#     """Ожидает появления тикеров в словаре tickers до timeout секунд."""
#     logger.info("⏳ Ожидание получения данных тикеров...")
#     pbar = tqdm(total=timeout, desc="Ожидание тикеров", unit="сек", ncols=100)
#     for _ in range(timeout):
#         ready_count = sum(
#             f"bitget_{bitget_symbol_format(normalize_symbol(s))}" in tickers and
#             f"mexc_{mexc_symbol_format(normalize_symbol(s))}" in tickers
#             for s in symbols
#         )
#         if ready_count >= len(symbols) * 0.9:
#             logger.info(f"✅ Получены тикеры для {ready_count} из {len(symbols)} пар.")
#             pbar.close()
#             return
#         await asyncio.sleep(1)
#         pbar.update(1)
#     pbar.close()
#     logger.warning("⚠️ Истекло время ожидания данных тикеров.")


# async def find_arbitrage_opportunities(symbols, min_percentage=1.0):
#     """
#     Ищет арбитражные возможности между Bitget и MEXC с разницей от min_percentage%.
#     """
#     arbitrage_opportunities = []
#     logger.info(f"🔍 Поиск арбитражных возможностей с разницей от {min_percentage}%...")

#     for symbol in tqdm(symbols, desc="Поиск арбитража", ncols=100):
#         try:
#             # Получаем нормализованный символ
#             normalized = normalize_symbol(symbol)

#             # Формируем ключи для обеих бирж
#             bitget_key = f"bitget_{normalized}"
#             # Варианты форматирования для MEXC
#             mexc_key_variants = [
#                 f"mexc_{normalized}",
#                 f"mexc_{normalized.replace('USDT', '_USDT')}"
#             ]

#             # Находим правильный ключ для MEXC
#             mexc_key = None
#             for variant in mexc_key_variants:
#                 if variant in tickers:
#                     mexc_key = variant
#                     break

#             if not mexc_key or bitget_key not in tickers:
#                 continue

#             # Получаем данные цен
#             bitget_price = tickers[bitget_key]["price"]
#             mexc_price = tickers[mexc_key]["price"]

#             # Вычисляем разницу в процентах
#             price_diff_pct = abs(bitget_price - mexc_price) / min(bitget_price, mexc_price) * 100

#             if price_diff_pct >= min_percentage:
#                 arbitrage_info = {
#                     "symbol": normalized,
#                     "bitget_price": bitget_price,
#                     "mexc_price": mexc_price,
#                     "difference_pct": price_diff_pct,
#                     "higher_exchange": "Bitget" if bitget_price > mexc_price else "MEXC"
#                 }

#                 arbitrage_opportunities.append(arbitrage_info)
#                 logger.info(f"💰 Арбитраж: {normalized} | Bitget: ${bitget_price:.6f} | MEXC: ${mexc_price:.6f} | Разница: {price_diff_pct:.2f}%")

#         except Exception as e:
#             logger.warning(f"Ошибка при проверке арбитража для {symbol}: {e}")

#     # Сортируем возможности по разнице в цене (от большей к меньшей)
#     arbitrage_opportunities.sort(key=lambda x: x["difference_pct"], reverse=True)

#     return arbitrage_opportunities


# # MEXC

# MEXC_WS_URI = "wss://contract.mexc.com/edge"

# def mexc_symbol_format(normalized_symbol):
#     """Форматирование символа для MEXC (BTC_USDT)."""
#     base = normalized_symbol[:-4]
#     quote = normalized_symbol[-4:]
#     return f"{base}_{quote}"

# async def send_mexc_ping(websocket, pong_received):
#     """Отправка ping для MEXC."""
#     while True:
#         try:
#             await websocket.send(json.dumps({"method": "ping"}))
#             logger.debug("Отправлен ping для MEXC")
#             pong_received.clear()
#             await asyncio.sleep(30)
#         except Exception as e:
#             logger.error(f"Ошибка отправки ping для MEXC: {e}")
#             raise


# def build_mexc_subscribe_messages(symbols: List[str]) -> List[str]:
#     """Создаёт список JSON-сообщений для подписки на тикеры MEXC."""
#     return [
#         json.dumps({
#             "method": "sub.ticker",
#             "param": {"symbol": normalize_symbol_for_mexc(symbol)}
#         }) for symbol in symbols
#     ]

# async def handle_mexc_message(data: dict):
#     """Обрабатывает входящее сообщение от MEXC."""
#     channel = data.get("channel")

#     if channel == "pong":
#         logger.info("Получен pong от MEXC")
#     elif channel == "push.ticker":
#         ticker_data = data["data"]
#         symbol = ticker_data["symbol"]
#         tickers[f"mexc_{symbol}"] = {
#             "symbol": symbol,
#             "price": float(ticker_data["lastPrice"]),
#             "volume": float(ticker_data["volume24"]),
#             "timestamp": asyncio.get_event_loop().time()
#         }
#         logger.debug(f"Обновлены данные для MEXC {symbol}: {tickers[f'mexc_{symbol}']}")


# async def subscribe_mexc_all(symbols: List[str]):
#     """Подписка на все символы для MEXC через одно WebSocket-соединение."""
#     while True:
#         ping_task: Optional[asyncio.Task] = None
#         pong_received = asyncio.Event()
#         try:
#             async with websockets.connect(MEXC_WS_URI) as websocket:
#                 for message in build_mexc_subscribe_messages(symbols):
#                     await websocket.send(message)

#                 logger.info(f"Подписка на MEXC для {len(symbols)} пар установлена")

#                 ping_task = asyncio.create_task(send_mexc_ping(websocket, pong_received))

#                 while True:
#                     response = await websocket.recv()
#                     data = json.loads(response)
#                     logger.debug(f"Сообщение от MEXC: {data}")
#                     await handle_mexc_message(data)

#         except (websockets.exceptions.ConnectionClosed, asyncio.TimeoutError) as e:
#             logger.error(f"WebSocket ошибка MEXC: {e}. Переподключение через 10 секунд...")
#         except Exception as e:
#             logger.exception(f"Неизвестная ошибка WebSocket MEXC: {e}")
#         finally:
#             if ping_task is not None:
#                 ping_task.cancel()
#                 try:
#                     await ping_task
#                 except asyncio.CancelledError:
#                     pass
#             await asyncio.sleep(10)
# # -------------------------------------------- BITGET --------------------------------------------

# BITGET_WS_URI = "wss://ws.bitget.com/mix/v1/stream"

# def bitget_symbol_format(normalized_symbol):
#     """Форматирование символа для Bitget (BTCUSDT)."""
#     return normalized_symbol

# async def send_bitget_ping(websocket, pong_received: asyncio.Event):
#     """Отправка ping для Bitget."""
#     while True:
#         try:
#             await websocket.send("ping")
#             logger.debug("Отправлен ping для Bitget")
#             pong_received.clear()
#             await asyncio.sleep(30)
#         except Exception as e:
#             logger.error(f"Ошибка отправки ping для Bitget: {e}")
#             raise


# def build_subscribe_message(symbols: List[str]) -> str:
#     """Формирует JSON-сообщение для подписки на тикеры."""
#     return json.dumps({
#       "op": "subscribe",
#       "args": [
#         {
#           "instType": "mc",
#           "channel": "ticker",
#           "instId": normalize_symbol(symbol)
#         }
#         for symbol in symbols
#       ]
#     })


# async def handle_bitget_message(data: dict):
#     """Обрабатывает входящее сообщение от Bitget."""
#     if "data" in data:
#         for ticker_data in data["data"]:
#             symbol = ticker_data["instId"]
#             tickers[f"bitget_{symbol}"] = {
#                 "symbol": symbol,
#                 "price": float(ticker_data["last"]),
#                 "volume": float(ticker_data["baseVolume"]),
#                 "timestamp": asyncio.get_event_loop().time()
#             }
#             logger.debug(f"Обновлены данные для Bitget {symbol}: {tickers[f'bitget_{symbol}']}")
#     elif data.get("event") == "pong":
#         logger.info("Получен pong от Bitget")


# async def subscribe_bitget_all(symbols: List[str]):
#     """Подписка на все символы для Bitget через одно WebSocket-соединение."""
#     while True:
#         ping_task: Optional[asyncio.Task] = None
#         pong_received = asyncio.Event()
#         try:
#             async with websockets.connect(BITGET_WS_URI) as websocket:
#                 await websocket.send(build_subscribe_message(symbols))
#                 logger.info(f"Подписка на Bitget для {len(symbols)} пар установлена")
#                 ping_task = asyncio.create_task(send_bitget_ping(websocket, pong_received))
#                 while True:
#                     response = await websocket.recv()
#                     if response == "pong":
#                         logger.info("Получен pong от Bitget")
#                         pong_received.set()
#                         continue
#                     data = json.loads(response)

#                     logger.debug(f"Сообщение от Bitget: {data}")
#                     await handle_bitget_message(data)

#         except (websockets.exceptions.ConnectionClosed, asyncio.TimeoutError) as e:
#             logger.error(f"WebSocket ошибка Bitget: {e}. Переподключение через 10 секунд...")
#         except Exception as e:
#             logger.exception(f"Неизвестная ошибка Bitget WebSocket: {e}")
#         finally:
#             if ping_task is not None:
#                 ping_task.cancel()
#                 try:
#                     await ping_task
#                 except asyncio.CancelledError:
#                     pass
#             await asyncio.sleep(10)


# # main
# async def main():
#     common_pairs = await load_common_symbols()
#     if not common_pairs:
#         logger.error("Не найдено общих пар. Завершение программы.")
#         return

#     max_pairs = 500  # до 500 монет
#     common_pairs = common_pairs[:max_pairs]
#     logger.info(f"Ограничено до {len(common_pairs)} пар")

#     # Подключение по 100 пар на соединение
#     bitget_tasks = []
#     mexc_tasks = []
#     chunk_size = 100
#     for i in range(0, len(common_pairs), chunk_size):
#         chunk = common_pairs[i:i + chunk_size]
#         bitget_tasks.append(asyncio.create_task(subscribe_bitget_all(chunk)))
#         mexc_tasks.append(asyncio.create_task(subscribe_mexc_all(chunk)))

#     all_tasks = bitget_tasks + mexc_tasks

#     # Ждём наполнение tickers
#     await wait_for_ticker_data(common_pairs)

#     # Фильтрация по объему
#     min_volume_usdt = 100_000
#     filtered_symbols = await filtered_by_volume(min_volume_usdt)
#     if not filtered_symbols:
#         logger.warning("Не найдено пар с объемом >= $200,000. Завершение.")
#         for task in all_tasks:
#             task.cancel()
#         return

#     logger.info(f"После фильтрации осталось {len(filtered_symbols)} пар с объемом >= $200,000")

#     # Поиск арбитражных возможностей
#     min_arb_percentage = 1.0  # Минимальная разница в 1%
#     arbitrage_opportunities = await find_arbitrage_opportunities(filtered_symbols, min_arb_percentage)

#     if arbitrage_opportunities:
#         logger.info(f"Найдено {len(arbitrage_opportunities)} арбитражных возможностей с разницей >= {min_arb_percentage}%")

#         # Выводим топ-5 лучших возможностей
#         logger.info("🏆 Топ-5 арбитражных возможностей:")
#         for i, opportunity in enumerate(arbitrage_opportunities[:5], 1):
#             logger.info(f"{i}. {opportunity['symbol']} | "
#                         f"Bitget: ${opportunity['bitget_price']:.6f} | "
#                         f"MEXC: ${opportunity['mexc_price']:.6f} | "
#                         f"Разница: {opportunity['difference_pct']:.2f}% | "
#                         f"Покупать на {'MEXC' if opportunity['higher_exchange'] == 'Bitget' else 'Bitget'}, "
#                         f"продавать на {opportunity['higher_exchange']}")
#     else:
#         logger.info(f"Не найдено арбитражных возможностей с разницей >= {min_arb_percentage}%")

#     # Непрерывный мониторинг
#     try:
#         # Периодический поиск новых арбитражных возможностей
#         while True:
#             await asyncio.sleep(60)  # Проверка каждую минуту
#             logger.info("🔄 Обновление арбитражных возможностей...")
#             arbitrage_opportunities = await find_arbitrage_opportunities(filtered_symbols, min_arb_percentage)

#             if arbitrage_opportunities:
#                 logger.info(f"Найдено {len(arbitrage_opportunities)} арбитражных возможностей с разницей >= {min_arb_percentage}%")
#                 # Выводим топ-3 лучших возможностей
#                 for i, opportunity in enumerate(arbitrage_opportunities[:3], 1):
#                     logger.info(f"{i}. {opportunity['symbol']} | "
#                                 f"Разница: {opportunity['difference_pct']:.2f}% | "
#                                 f"Покупать на {'MEXC' if opportunity['higher_exchange'] == 'Bitget' else 'Bitget'}, "
#                                 f"продавать на {opportunity['higher_exchange']}")

#     except asyncio.CancelledError:
#         logger.info("Отмена мониторинга арбитража...")
#     except Exception as e:
#         logger.exception(f"Ошибка при мониторинге арбитража: {e}")
#     finally:
#         for task in all_tasks:
#             task.cancel()
#         await asyncio.gather(*all_tasks, return_exceptions=True)
#         logger.info("Все задачи завершены")

# if __name__ == "__main__":
#     try:
#         asyncio.run(main())
#     except KeyboardInterrupt:
#         logger.info("Завершение программы...")
#         asyncio.get_event_loop().run_until_complete(asyncio.get_event_loop().shutdown_asyncgens())


import ccxt.async_support as ccxt
import asyncio
import websockets
import json
import logging
from typing import Optional, List, Dict, Any
import ssl
import time
from tqdm.asyncio import tqdm_asyncio
from tqdm import tqdm
from collections import Counter

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("arbitrage.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

tickers = {}

# Конфигурация бирж
EXCHANGES = {
    'bitget': {
        'ws_uri': 'wss://ws.bitget.com/mix/v1/stream',
        'ccxt_class': ccxt.bitget,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    },
    'mexc': {
        'ws_uri': 'wss://contract.mexc.com/edge',
        'ccxt_class': ccxt.mexc,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    },
    'binance': {
        'ws_uri': 'wss://fstream.binance.com/ws',
        'ccxt_class': ccxt.binance,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    },
    'bingx': {
        'ws_uri': 'wss://open-api-swap.bingx.com/swap-market',
        'ccxt_class': ccxt.bingx,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    },
    'kucoin': {
        'ws_uri': 'wss://ws-api-futures.kucoin.com',
        'ccxt_class': ccxt.kucoin,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    },
    'coinex': {
        'ws_uri': 'wss://perpetual.coinex.com',
        'ccxt_class': ccxt.coinex,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    },
    'gateio': {
        'ws_uri': 'wss://fx-ws.gateio.ws/v4/ws/usdt',
        'ccxt_class': ccxt.gateio,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    },
    'bybit': {
        'ws_uri': 'wss://stream.bybit.com/v5/public/linear',
        'ccxt_class': ccxt.bybit,
        'market_filter': lambda m: m.get("swap", False) and m.get("settle", "") == "USDT"
    }
}

def chunkify(lst: List[str], size: int) -> List[List[str]]:
    """Разбивает список на чанки указанного размера."""
    return [lst[i:i + size] for i in range(0, len(lst), size)]

# Функции нормализации символов для каждой биржи
def normalize_symbol(symbol: str) -> str:
    """Общая нормализация символа."""
    return symbol.split(":")[0].replace("/", "")

def normalize_symbol_for_mexc(symbol: str) -> str:
    return symbol.split(":")[0].replace("/", "_")

def normalize_symbol_for_binance(symbol: str) -> str:
    return symbol.split(":")[0].replace("/", "").lower()

def normalize_symbol_for_bingx(symbol: str) -> str:
    return symbol.split(":")[0].replace("/", "-")

def normalize_symbol_for_kucoin(symbol: str) -> str:
    return symbol.split(":")[0].replace("/", "")

def normalize_symbol_for_coinex(symbol: str) -> str:
    return symbol.split(":")[0].replace("/", "")

def normalize_symbol_for_gateio(symbol: str) -> str:
    return symbol.split(":")[0].replace("/", "_")

def normalize_symbol_for_bybit(symbol: str) -> str:
    return symbol.split(":")[0].replace("/", "")

# Функции форматирования символов для WebSocket
def bitget_symbol_format(normalized_symbol):
    return normalized_symbol

def mexc_symbol_format(normalized_symbol):
    base = normalized_symbol[:-4]
    quote = normalized_symbol[-4:]
    return f"{base}_{quote}"

def binance_symbol_format(normalized_symbol):
    return normalized_symbol.lower()

def bingx_symbol_format(normalized_symbol):
    return normalized_symbol.replace("USDT", "-USDT")

def kucoin_symbol_format(normalized_symbol):
    return normalized_symbol

def coinex_symbol_format(normalized_symbol):
    return normalized_symbol

def gateio_symbol_format(normalized_symbol):
    base = normalized_symbol[:-4]
    quote = normalized_symbol[-4:]
    return f"{base}_{quote}"

def bybit_symbol_format(normalized_symbol):
    return normalized_symbol


async def load_common_symbols(min_common_exchanges: int = 3):
    """Загрузка торговых пар, общих хотя бы для нескольких бирж."""
    all_markets = {}

    for exchange_name, config in EXCHANGES.items():
        try:
            exchange = config['ccxt_class']({"enableRateLimit": True})
            markets = await exchange.load_markets()

            pairs = [
                symbol for symbol, market in markets.items()
                if config['market_filter'](market)
            ]

            all_markets[exchange_name] = {normalize_symbol(s): s for s in pairs}
            logger.info(f"Загружено {len(pairs)} пар для {exchange_name}")

            await exchange.close()
        except Exception as e:
            logger.error(f"Ошибка загрузки рынков для {exchange_name}: {e}")
            all_markets[exchange_name] = {}

    if not all_markets:
        return []

    # Считаем, сколько бирж поддерживают каждый нормализованный символ
    symbol_counter = Counter()
    symbol_map = {}

    for exchange_name, market_dict in all_markets.items():
        for norm_symbol, original_symbol in market_dict.items():
            symbol_counter[norm_symbol] += 1
            symbol_map.setdefault(norm_symbol, {})[exchange_name] = original_symbol

    # Оставляем только символы, которые есть на >= min_common_exchanges биржах
    selected_symbols = [
        list(symbol_map[norm_symbol].values())[0]  # берем оригинальный символ с одной из бирж
        for norm_symbol, count in symbol_counter.items()
        if count >= min_common_exchanges
    ]

    logger.info(f"Найдено {len(selected_symbols)} пар, общих хотя бы для {min_common_exchanges} бирж")
    return selected_symbols

# async def filtered_by_volume(min_volume_usdt, exchanges_to_check=None):
#     """Фильтрация пар по объему."""
#     if exchanges_to_check is None:
#         exchanges_to_check = list(EXCHANGES.keys())
    
#     result = []
#     logger.info(f"🔎 Фильтрация пар по объему >= ${min_volume_usdt:,}")
    
#     # Проверяем первую биржу для получения списка символов
#     first_exchange = exchanges_to_check[0]
#     exchange_keys = [k for k in tickers.keys() if k.startswith(f"{first_exchange}_")]
    
#     for key in tqdm(exchange_keys, desc="Фильтрация по объему", ncols=100):
#         try:
#             base_symbol = key.replace(f"{first_exchange}_", "")
            
#             # Проверяем наличие символа на всех биржах
#             has_all_exchanges = True
#             for exchange in exchanges_to_check:
#                 exchange_key = f"{exchange}_{base_symbol}"
#                 if exchange_key not in tickers:
#                     has_all_exchanges = False
#                     break
            
#             if not has_all_exchanges:
#                 continue
            
#             # Проверяем объем
#             ticker_data = tickers[key]
#             price_field = "price" if "price" in ticker_data else "last" if "last" in ticker_data else None
#             volume_field = "volume" if "volume" in ticker_data else "baseVolume" if "baseVolume" in ticker_data else None
            
#             if not price_field or not volume_field:
#                 continue
            
#             price = float(ticker_data[price_field])
#             volume = float(ticker_data[volume_field])
#             volume_usdt = price * volume
            
#             if volume_usdt >= min_volume_usdt:
#                 result.append(base_symbol)
#                 logger.info(f"Найдена пара с достаточным объемом: {base_symbol}, объем: ${volume_usdt:,.2f}")
                
#         except Exception as e:
#             logger.warning(f"Ошибка при обработке {key}: {e}")
    
#     return result


async def filtered_by_volume(min_usd_volume: float, exchanges: list[str]) -> dict:
    def calculate_usd_volume(data, pair):
        price = data.get("price")
        volume = data.get("volume")

        if price is None or volume is None:
            logger.debug(f"[SKIP] {pair}: price or volume is None")
            return 0

        # Предположение: если объем очень большой и цена маленькая — это volume в USDT
        if volume > 1_000_000 and price < 10:
            total = volume
            logger.debug(f"[USD?] {pair}: volume assumed in USDT -> {total}")
        else:
            total = price * volume
            logger.debug(f"[CALC] {pair}: price={price}, volume={volume}, total={total}")

        return total

    filtered = {}
    for symbol, data in tickers.items():
        usd_volume = calculate_usd_volume(data, symbol)
        if usd_volume >= min_usd_volume:
            filtered[symbol] = data

    return filtered


async def find_arbitrage_opportunities(symbols, min_percentage=1.0, exchanges_to_check=None):
    """Поиск арбитражных возможностей между биржами."""
    if exchanges_to_check is None:
        exchanges_to_check = list(EXCHANGES.keys())
    
    arbitrage_opportunities = []
    logger.info(f"🔍 Поиск арбитражных возможностей с разницей от {min_percentage}%...")
    
    for symbol in tqdm(symbols, desc="Поиск арбитража", ncols=100):
        try:
            normalized = normalize_symbol(symbol)
            
            # Получаем цены со всех бирж
            prices = {}
            for exchange in exchanges_to_check:
                exchange_key = f"{exchange}_{normalized}"
                if exchange_key in tickers:
                    ticker_data = tickers[exchange_key]
                    price = ticker_data.get("price") or ticker_data.get("last")
                    if price:
                        prices[exchange] = float(price)
            
            if len(prices) < 2:
                continue
            
            # Находим минимальную и максимальную цены
            min_price = min(prices.values())
            max_price = max(prices.values())
            min_exchange = [k for k, v in prices.items() if v == min_price][0]
            max_exchange = [k for k, v in prices.items() if v == max_price][0]
            
            # Вычисляем разницу в процентах
            price_diff_pct = (max_price - min_price) / min_price * 100
            
            if price_diff_pct >= min_percentage:
                arbitrage_info = {
                    "symbol": normalized,
                    "prices": prices,
                    "min_price": min_price,
                    "max_price": max_price,
                    "buy_exchange": min_exchange,
                    "sell_exchange": max_exchange,
                    "difference_pct": price_diff_pct
                }
                
                arbitrage_opportunities.append(arbitrage_info)
                logger.info(f"💰 Арбитраж: {normalized} | Купить на {min_exchange}: ${min_price:.6f} | "
                        f"Продать на {max_exchange}: ${max_price:.6f} | Разница: {price_diff_pct:.2f}%")
        
        except Exception as e:
            logger.warning(f"Ошибка при проверке арбитража для {symbol}: {e}")
    
    arbitrage_opportunities.sort(key=lambda x: x["difference_pct"], reverse=True)
    return arbitrage_opportunities

# WebSocket обработчики для каждой биржи

# BITGET
async def handle_bitget_message(data: dict):
    """Обрабатывает входящее сообщение от Bitget."""
    if "data" in data:
        for ticker_data in data["data"]:
            symbol = ticker_data["instId"]
            tickers[f"bitget_{symbol}"] = {
                "symbol": symbol,
                "price": float(ticker_data["last"]),
                "volume": float(ticker_data["baseVolume"]),
                "timestamp": asyncio.get_event_loop().time()
            }
            logger.debug(f"Обновлены данные для Bitget {symbol}: {tickers[f'bitget_{symbol}']}")

async def subscribe_bitget(symbols: List[str]):
    """Подписка на символы Bitget."""
    while True:
        try:
            async with websockets.connect(EXCHANGES['bitget']['ws_uri']) as websocket:
                message = json.dumps({
                    "op": "subscribe",
                    "args": [{"instType": "mc", "channel": "ticker", "instId": normalize_symbol(symbol)} for symbol in symbols]
                })
                await websocket.send(message)
                logger.info(f"Подписка на Bitget для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    if response == "pong":
                        continue
                    data = json.loads(response)
                    await handle_bitget_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка Bitget: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)

# MEXC
async def handle_mexc_message(data: dict):
    """Обрабатывает входящее сообщение от MEXC."""
    channel = data.get("channel")
    if channel == "push.ticker":
        ticker_data = data["data"]
        symbol = ticker_data["symbol"]
        tickers[f"mexc_{symbol}"] = {
            "symbol": symbol,
            "price": float(ticker_data["lastPrice"]),
            "volume": float(ticker_data["volume24"]),
            "timestamp": asyncio.get_event_loop().time()
        }

async def subscribe_mexc(symbols: List[str]):
    """Подписка на символы MEXC."""
    while True:
        try:
            async with websockets.connect(EXCHANGES['mexc']['ws_uri'], open_timeout=10) as websocket:
                for symbol in symbols:
                    message = json.dumps({
                        "method": "sub.ticker",
                        "param": {"symbol": normalize_symbol_for_mexc(symbol)}
                    })
                    await websocket.send(message)
                
                logger.info(f"Подписка на MEXC для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    data = json.loads(response)
                    await handle_mexc_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка MEXC: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)

# BINANCE
async def handle_binance_message(data: dict):
    """Обрабатывает входящее сообщение от Binance."""
    if "data" in data:
        ticker_data = data["data"]
        symbol = ticker_data["s"]
        tickers[f"binance_{symbol}"] = {
            "symbol": symbol,
            "price": float(ticker_data["c"]),
            "volume": float(ticker_data["v"]),
            "timestamp": asyncio.get_event_loop().time()
        }

async def subscribe_binance(symbols: List[str]):
    """Подписка на символы Binance."""
    while True:
        try:
            stream_names = [f"{binance_symbol_format(normalize_symbol(symbol))}@ticker" for symbol in symbols]
            uri = f"{EXCHANGES['binance']['ws_uri']}/{'/'.join(stream_names)}"
            
            async with websockets.connect(uri) as websocket:
                logger.info(f"Подписка на Binance для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    data = json.loads(response)
                    await handle_binance_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка Binance: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)

# BINGX
async def handle_bingx_message(data: dict):
    """Обрабатывает входящее сообщение от BingX."""
    if "data" in data:
        ticker_data = data["data"]
        symbol = ticker_data["s"]
        tickers[f"bingx_{symbol}"] = {
            "symbol": symbol,
            "price": float(ticker_data["c"]),
            "volume": float(ticker_data["v"]),
            "timestamp": asyncio.get_event_loop().time()
        }

async def subscribe_bingx(symbols: List[str]):
    """Подписка на символы BingX."""
    while True:
        try:
            async with websockets.connect(EXCHANGES['bingx']['ws_uri']) as websocket:
                message = json.dumps({
                    "id": "1",
                    "method": "SUBSCRIBE",
                    "params": [f"{bingx_symbol_format(normalize_symbol(symbol))}@ticker" for symbol in symbols]
                })
                await websocket.send(message)
                logger.info(f"Подписка на BingX для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    data = json.loads(response)
                    await handle_bingx_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка BingX: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)

# KUCOIN
async def handle_kucoin_message(data: dict):
    """Обрабатывает входящее сообщение от KuCoin."""
    if "data" in data:
        ticker_data = data["data"]
        symbol = ticker_data["symbol"]
        tickers[f"kucoin_{symbol}"] = {
            "symbol": symbol,
            "price": float(ticker_data["price"]),
            "volume": float(ticker_data["vol"]),
            "timestamp": asyncio.get_event_loop().time()
        }

async def subscribe_kucoin(symbols: List[str]):
    """Подписка на символы KuCoin."""
    while True:
        try:
            async with websockets.connect(EXCHANGES['kucoin']['ws_uri']) as websocket:
                message = json.dumps({
                    "id": "1",
                    "type": "subscribe",
                    "topic": f"/contractMarket/ticker:{','.join([kucoin_symbol_format(normalize_symbol(symbol)) for symbol in symbols])}"
                })
                await websocket.send(message)
                logger.info(f"Подписка на KuCoin для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    data = json.loads(response)
                    await handle_kucoin_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка KuCoin: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)

# COINEX
async def handle_coinex_message(data: dict):
    """Обрабатывает входящее сообщение от CoinEx."""
    if "data" in data:
        ticker_data = data["data"]
        symbol = ticker_data["market"]
        tickers[f"coinex_{symbol}"] = {
            "symbol": symbol,
            "price": float(ticker_data["last"]),
            "volume": float(ticker_data["vol"]),
            "timestamp": asyncio.get_event_loop().time()
        }

async def subscribe_coinex(symbols: List[str]):
    """Подписка на символы CoinEx."""
    while True:
        try:
            async with websockets.connect(EXCHANGES['coinex']['ws_uri']) as websocket:
                message = json.dumps({
                    "id": 1,
                    "method": "state.subscribe",
                    "params": [coinex_symbol_format(normalize_symbol(symbol)) for symbol in symbols]
                })
                await websocket.send(message)
                logger.info(f"Подписка на CoinEx для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    data = json.loads(response)
                    await handle_coinex_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка CoinEx: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)

# GATE.IO
async def handle_gateio_message(data: dict):
    """Обрабатывает входящее сообщение от Gate.io."""
    if data.get("event") == "update" and isinstance(data.get("result"), list):
        for ticker_data in data["result"]:
            try:
                symbol = ticker_data["contract"]
                tickers[f"gateio_{symbol}"] = {
                    "symbol": symbol,
                    "price": float(ticker_data["last"]),
                    "volume": float(ticker_data["volume_24h"]),
                    "timestamp": asyncio.get_event_loop().time()
                }
            except Exception as e:
                logger.warning(f"Gate.io ошибка обработки тикера: {e}")

async def subscribe_gateio(symbols: List[str]):
    """Подписка на символы Gate.io."""
    while True:
        try:
            async with websockets.connect(EXCHANGES['gateio']['ws_uri']) as websocket:
                message = json.dumps({
                    "time": int(time.time()),
                    "channel": "futures.tickers",
                    "event": "subscribe",
                    "payload": [gateio_symbol_format(normalize_symbol(symbol)) for symbol in symbols]
                })
                await websocket.send(message)
                logger.info(f"Подписка на Gate.io для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    data = json.loads(response)
                    await handle_gateio_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка Gate.io: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)

# BYBIT
async def handle_bybit_message(data: dict):
    """Обрабатывает входящее сообщение от Bybit."""
    if "data" in data:
        ticker_data = data["data"]
        symbol = ticker_data["symbol"]
        tickers[f"bybit_{symbol}"] = {
            "symbol": symbol,
            "price": float(ticker_data["lastPrice"]),
            "volume": float(ticker_data["volume24h"]),
            "timestamp": asyncio.get_event_loop().time()
        }

async def subscribe_bybit(symbols: List[str]):
    """Подписка на символы Bybit."""
    while True:
        try:
            async with websockets.connect(EXCHANGES['bybit']['ws_uri']) as websocket:
                message = json.dumps({
                    "op": "subscribe",
                    "args": [f"tickers.{bybit_symbol_format(normalize_symbol(symbol))}" for symbol in symbols]
                })
                await websocket.send(message)
                logger.info(f"Подписка на Bybit для {len(symbols)} пар установлена")
                
                while True:
                    response = await websocket.recv()
                    data = json.loads(response)
                    await handle_bybit_message(data)
                    
        except Exception as e:
            logger.error(f"WebSocket ошибка Bybit: {e}. Переподключение через 10 секунд...")
            await asyncio.sleep(10)


# Маппинг функций подписки
SUBSCRIBE_FUNCTIONS = {
    'bitget': subscribe_bitget,
    'mexc': subscribe_mexc,
    'binance': subscribe_binance,
    'bingx': subscribe_bingx,
    'kucoin': subscribe_kucoin,
    'coinex': subscribe_coinex,
    'gateio': subscribe_gateio,
    'bybit': subscribe_bybit
}


async def wait_for_ticker_data(symbols, exchanges_to_use, timeout=30):
    """Ожидает появления тикеров в словаре tickers до timeout секунд."""
    logger.info("⏳ Ожидание получения данных тикеров...")
    pbar = tqdm(total=timeout, desc="Ожидание тикеров", unit="сек", ncols=100)
    
    for _ in range(timeout):
        ready_count = 0
        for symbol in symbols:
            normalized = normalize_symbol(symbol)
            has_all_exchanges = True
            for exchange in exchanges_to_use:
                exchange_key = f"{exchange}_{normalized}"
                if exchange_key not in tickers:
                    has_all_exchanges = False
                    break
            if has_all_exchanges:
                ready_count += 1
        
        if ready_count >= len(symbols) * 0.5:  # Если получены данные для 50% символов
            logger.info(f"✅ Получены тикеры для {ready_count} из {len(symbols)} пар.")
            pbar.close()
            return
        
        await asyncio.sleep(1)
        pbar.update(1)
    
    pbar.close()
    logger.warning("⚠️ Истекло время ожидания данных тикеров.")


def calculate_usd_volume(data, pair):
    price = data.get("price")
    volume = data.get("volume")

    if price is None or volume is None:
        logger.debug(f"[SKIP] {pair}: price or volume is None")
        return 0

    # Предполагаем, что volume уже в USDT, если он подозрительно большой
    if volume > 1_000_000 and price < 10:
        total = volume  # скорее всего, volume уже в долларах
        logger.debug(f"[USD?] {pair}: volume assumed in USDT -> {total}")
    else:
        total = price * volume
        logger.debug(f"[CALC] {pair}: price={price}, volume={volume}, total={total}")

    return total


async def main():
    # Выбор бирж для использования (можно изменить по необходимости)
    exchanges_to_use = ['bitget', 'mexc', 'binance', 'bybit', 'gateio']
    
    logger.info(f"Используемые биржи: {exchanges_to_use}")
    
    # Загрузка общих символов
    common_pairs = await load_common_symbols()
    if not common_pairs:
        logger.error("Не найдено общих пар. Завершение программы.")
        return
    
    max_pairs = 100  # Ограничение для тестирования
    common_pairs = common_pairs[:max_pairs]
    logger.info(f"Ограничено до {len(common_pairs)} пар")
    
    
    # Создание задач для подписки на все выбранные биржи
    tasks = []
    chunk_size = 50
    
    for exchange in exchanges_to_use:
        if exchange in SUBSCRIBE_FUNCTIONS:
            for i in range(0, len(common_pairs), chunk_size):
                chunk = common_pairs[i:i + chunk_size]
                task = asyncio.create_task(SUBSCRIBE_FUNCTIONS[exchange](chunk))
                tasks.append(task)
    
    # Ожидание наполнения tickers
    await wait_for_ticker_data(common_pairs, exchanges_to_use, timeout=60)

    logger.info(f"Тикеры получены: {len(tickers)}")
    for k, v in list(tickers.items())[:5]:
        logger.info(f"{k}: {v}")

    # Фильтрация по объему
    min_volume_usdt = 100_000
    filtered_symbols = await filtered_by_volume(min_volume_usdt, exchanges_to_use)
    
    if not filtered_symbols:
        logger.warning(f"Не найдено пар с объемом >= ${min_volume_usdt:,}. Завершение.")
        for task in tasks:
            task.cancel()
        return
    
    logger.info(f"После фильтрации осталось {len(filtered_symbols)} пар с объемом >= ${min_volume_usdt:,}")
    

    
    # Непрерывный поиск арбитражных возможностей
    try:
        while True:
            min_arb_percentage = 0.5
            arbitrage_opportunities = await find_arbitrage_opportunities(
                filtered_symbols, min_arb_percentage, exchanges_to_use
            )
            
            if arbitrage_opportunities:
                logger.info(f"Найдено {len(arbitrage_opportunities)} арбитражных возможностей с разницей >= {min_arb_percentage}%")
                
                # Выводим топ-10 лучших возможностей
                logger.info("🏆 Топ-10 арбитражных возможностей:")
                for i, opportunity in enumerate(arbitrage_opportunities[:10], 1):
                    logger.info(f"{i}. {opportunity['symbol']} | "
                        f"Купить на {opportunity['buy_exchange']}: ${opportunity['min_price']:.6f} | "
                        f"Продать на {opportunity['sell_exchange']}: ${opportunity['max_price']:.6f} | "
                        f"Разница: {opportunity['difference_pct']:.2f}%")
            else:
                logger.info(f"Не найдено арбитражных возможностей с разницей >= {min_arb_percentage}%")
            
            await asyncio.sleep(30)  # Проверка каждые 30 секунд
            
    except asyncio.CancelledError:
        logger.info("Отмена мониторинга арбитража...")
    except Exception as e:
        logger.exception(f"Ошибка при мониторинге арбитража: {e}")
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("Все задачи завершены")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Завершение программы...")
        asyncio.get_event_loop().run_until_complete(asyncio.get_event_loop().shutdown_asyncgens())