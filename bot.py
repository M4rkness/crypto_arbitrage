import os
import sys
import logging
import asyncio

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

from fundingRate import process_exchange, find_arbitrage_opportunities, SUPPORTED_EXCHANGES

from dotenv import load_dotenv

load_dotenv()


TOKEN = os.environ.get("BOT_TOKEN")


bot = Bot(token=TOKEN)
dp = Dispatcher()

all_results_cache = []


menu_keyboard = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="📈 Поиск fundingRates", callback_data="find_funding")],
    [InlineKeyboardButton(text="📊 Найти арбитражные ситуации", callback_data="find_arbitrage")]
])






@dp.message(CommandStart())
async def command_start_handler(message: Message):
    await message.answer("Выберите действие:", reply_markup=menu_keyboard)


@dp.callback_query(lambda x: x.data == "find_funding")
async def handle_find_funding(callback_query: CallbackQuery):
    await callback_query.message.answer("⏳ Начинаем поиск funding rates...")
    
    global all_results_cache
    all_results_cache = []
    
    tasks = [process_exchange(name, all_results_cache) for name in SUPPORTED_EXCHANGES]
    await asyncio.gather(*tasks)
    
    
    grouped = {}
    for item in all_results_cache:
        grouped.setdefault(item["exchange"], []).append(item)
        
    msg = "\n======= Funding Rates =======\n"
    for exch, items in grouped.items():
        msg += f"\n🔸 {exch.upper()}\n"
        for i in items[:5]:
            rate = round(i["rate"] * 100, 2)
            msg += f"\n🪙 {i['symbol'].replace(':USDT', '')}: \n💰 {rate:+.2f}% \n⏰ Next: {i['nextFundingTime']}\n"
    
    
    await callback_query.message.answer(msg[:4000])
    await callback_query.message.answer("✅ Поиск fundingRates по монетам завершен!")

    await bot.send_message(
        chat_id=callback_query.from_user.id,
        text="🔁 Выберите следующее действие:",
        reply_markup=menu_keyboard
    )

@dp.callback_query(lambda x: x.data == "find_arbitrage")
async def handle_find_arbitrage(callback_query: CallbackQuery):
    if not all_results_cache:
        await callback_query.message.answer("⚠️ Сначала выполните поиск fundingRates")
        return
    
    await callback_query.message.answer("📊 Выполняем поиск арбитражных возможностей...")

    opportunities = find_arbitrage_opportunities(all_results_cache)
    if not opportunities:
        await callback_query.message.answer("❌ Арбитражных возможностей не найдено.")
        return
    
    opportunities.sort(key=lambda x: abs(x["spread"]), reverse=True)
    
    for i, opp in enumerate(opportunities[:5], 1):
        exchanges_text = ', '.join(
            [f"{ex['exchange'].upper()}({ex['rate'] * 100:+.2f}%)" for ex in opp['all_exchanges']]
        )

        text = (
            f"🚨 ===============\n"
            f"🪙 {i}. {opp['symbol']}\n"
            f"💰 Спред: {opp['spread']:.2f}%\n"
            f"✅ Стратегия: \n{opp['strategy']}\n"
            f"\n"
            f"⏰ Время расчета:\n"
            f"{opp['lowest_exchange'].upper()} - {opp['funding_time_lowest']}\n"
            f"{opp['highest_exchange'].upper()} - {opp['funding_time_highest']}\n"
            f"\n"
            f"🏛️ Биржи: "
            f"\n{exchanges_text}"
            f"\n==============="
        )
        await callback_query.message.answer(text[:4000])
    
    await bot.send_message(
        chat_id=callback_query.from_user.id,
        text="🔁 Выберите следующее действие:",
        reply_markup=menu_keyboard
    )


async def main():
    await dp.start_polling(bot)
    
    
if __name__ == "__main__":
    asyncio.run(main())
