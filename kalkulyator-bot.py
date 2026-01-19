import logging
import asyncio
import httpx
from bs4 import BeautifulSoup
from aiogram import Bot, Dispatcher, types, F
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

# 1. SOZLAMALAR
TOKEN = "8178349074:AAFhh5x07RsMNpMGh14gEG6LzZ9MTOz0dPk"
logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()

class CalcState(StatesGroup):
    waiting_contract = State()
    waiting_customer_money = State()
    waiting_sprint = State()

# Tugmalar
sprint_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Bor"), KeyboardButton(text="Yo'q")]],
    resize_keyboard=True
)

home_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="🏠 Bosh sahifa")]],
    resize_keyboard=True
)

# 2. START VA BOSH SAHIFA MANTIQI
@dp.message(F.text == "/start")
@dp.message(F.text == "🏠 Bosh sahifa")
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Xush kelibsiz! Yangi hisob-kitob uchun kontrakt raqamini kiriting:", 
        reply_markup=ReplyKeyboardRemove()
    )
    await state.set_state(CalcState.waiting_contract)

# 3. KONTRAKTNI QIDIRISH (1-OYNA)
@dp.message(CalcState.waiting_contract)
async def process_contract(message: types.Message, state: FSMContext):
    contract_id = message.text
    url = f"https://uzex.uz/Trade/OffersSumNew?Page=1&Offset=0&Length=10&Search={contract_id}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    
    await message.answer("🔎 Birja ma'lumotlari tahlil qilinmoqda...")

    async with httpx.AsyncClient(verify=False) as client:
        try:
            response = await client.get(url, headers=headers, timeout=20.0)
            soup = BeautifulSoup(response.text, 'html.parser')
            rows = soup.find_all('tr')
            
            target_row = None
            for row in rows:
                if contract_id in row.text:
                    target_row = row
                    break
            
            if target_row:
                cols = target_row.find_all('td')
                p_name = cols[1].get_text(strip=True)
                raw_vol = cols[3].get_text(strip=True).replace(' ', '').replace(',', '.')
                unit_type = cols[4].get_text(strip=True).lower()
                raw_pr_str = cols[5].get_text(strip=True).replace(' ', '').replace('\xa0', '')
                raw_lot_size = cols[6].get_text(strip=True).replace(' ', '').replace(',', '.')

                # Narxni tozalash
                temp_pr = raw_pr_str.replace(',', '.')
                p_price = float(temp_pr.split('.')[0]) if '.' in temp_pr else float(temp_pr)

                # Hajmni tonnaga keltirish
                volume_val, lot_size = float(raw_vol), float(raw_lot_size)
                if "килограмм" in unit_type or "kg" in unit_type:
                    p_volume = (volume_val * lot_size) / 1000
                    v_label = "tonna"
                else:
                    p_volume = volume_val
                    v_label = unit_type

                await state.update_data(name=p_name, volume=p_volume, base_price=p_price, v_label=v_label)
                
                formatted_price = "{:,.2f}".format(p_price).replace(',', ' ')
                await message.answer(
                    f"✅  Ma'lumot topildi! \n\n📦 Mahsulot: {p_name}\n📏 Hajmi: {p_volume} {v_label}\n💰 Narxi: {formatted_price} so'm\n\n"
                    f" Mijoz summasini (budjetini) kiriting:"
                )
                await state.set_state(CalcState.waiting_customer_money)
            else:
                await message.answer("⚠️ Kontrakt topilmadi. Qaytadan kiriting:")
        except Exception as e:
            await message.answer(f"❌ Xatolik: {str(e)}")

# 4. MIJOZ SUMMASI (2-OYNA)
@dp.message(CalcState.waiting_customer_money)
async def process_money(message: types.Message, state: FSMContext):
    try:
        money = float(message.text.replace(' ', '').replace(',', '.'))
        await state.update_data(customer_budget=money)
        await message.answer(" 5% sprint bormi?", reply_markup=sprint_kb)
        await state.set_state(CalcState.waiting_sprint)
    except:
        await message.answer("Iltimos, faqat raqam kiriting!")

# 5. YAKUNIY NATIJA (4-OYNA)
@dp.message(CalcState.waiting_sprint, F.text.in_(["Bor", "Yo'q"]))
async def process_final(message: types.Message, state: FSMContext):
    data = await state.get_data()
    final_price = data['base_price'] * 1.05 if message.text == "Bor" else data['base_price']
    lot_count = data['customer_budget'] / final_price if final_price > 0 else 0
    
    res_price = "{:,.2f}".format(final_price).replace(',', ' ')
    res_budget = "{:,.2f}".format(data['customer_budget']).replace(',', ' ')

    result = (
        f"📊 YAKUNIY NATIJA:\n\n"
        f"📝 Mahsulot: {data['name']}\n"
        f"💵 Boshlang'ich narx: {data['base_price']:,.2f} so'm\n"
        f"⚡️ Sprint: {'5% qo‘shildi' if message.text == 'Bor' else 'O‘zgarishsiz'}\n"
        f"📈 Hisoblangan narx: {res_price} so'm\n"
        f"💰 Mijoz budjeti: {res_budget} so'm\n"
        f"--------------------------\n"
        f"📦 Natija: **{lot_count}** ta lotga teng."
    )
    
    await message.answer(result, parse_mode="Markdown", reply_markup=home_kb)
    
    # AVTOMATIK NAVBATDAGI HISOBGA TAYYORLASH
    await message.answer("🔄 Yangi hisob-kitob uchun kontrakt raqamini kiriting:")
    await state.set_state(CalcState.waiting_contract)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())