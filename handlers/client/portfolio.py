from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.utils.media_group import MediaGroupBuilder

from database.requests import get_all_masters, get_master_portfolio
from keyboards.inline import portfolio_masters_kb

router = Router()


@router.message(F.text == "📸 Портфолио")
async def show_portfolio_masters(message: Message):
    masters = await get_all_masters()
    if not masters:
        await message.answer("Портфолио пока пусто. Загляните позже! 🔜")
        return

    await message.answer(
        "📸 <b>Наше портфолио</b>\n\nВыберите мастера:",
        reply_markup=portfolio_masters_kb(masters),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("portfolio_master:"))
async def show_master_portfolio(callback: CallbackQuery):
    master_id = int(callback.data.split(":")[1])
    photos = await get_master_portfolio(master_id)

    if not photos:
        await callback.answer("У этого мастера пока нет работ в портфолио.", show_alert=True)
        return

    await callback.message.answer(f"📸 Работы мастера ({len(photos)} фото):")

    # Отправляем по 10 фото (лимит Telegram)
    for i in range(0, len(photos), 10):
        batch = photos[i:i + 10]
        if len(batch) == 1:
            await callback.message.answer_photo(
                photo=batch[0].photo_file_id,
                caption=batch[0].caption or "",
            )
        else:
            builder = MediaGroupBuilder()
            for p in batch:
                builder.add_photo(media=p.photo_file_id, caption=p.caption or "")
            await callback.message.answer_media_group(media=builder.build())

    await callback.answer()
