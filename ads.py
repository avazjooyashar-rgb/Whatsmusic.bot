"""تبلیغ بعد از کلیپ (تا ۳ تا). مدیریت با /ads (فقط ادمین).  تو bot.py:  import ads; ads.register(app, ADMIN_IDS)"""
import json
import logging
import os
import re
import sqlite3

from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup, Update
from telegram.ext import (ApplicationHandlerStop, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

log = logging.getLogger("ads")
SLOTS = (1, 2, 3)
CLIP_RE = re.compile(r"https?://(?:www\.|m\.)?(?:instagram\.com|youtube\.com|youtu\.be)/", re.I)
ADMINS = set()


def _q(sql, args=()):
    c = sqlite3.connect(os.environ.get("DB_PATH", "bot.db"), timeout=30)
    try:
        with c:
            c.execute("CREATE TABLE IF NOT EXISTS ads(slot INTEGER PRIMARY KEY, chat_id INTEGER, "
                      "msg_id INTEGER, markup TEXT, enabled INTEGER DEFAULT 1)")
            return c.execute(sql, args).fetchall()
    finally:
        c.close()


def _panel():
    state = {r[0]: r[1] for r in _q("SELECT slot, enabled FROM ads")}
    rows = []
    for s in SLOTS:
        mark = "⬜ خالی" if s not in state else ("✅ روشن" if state[s] else "⏸ خاموش")
        rows.append([Btn(f"تبلیغ {s}: {mark}", callback_data=f"ads:tog:{s}")])
        rows.append([Btn("✏️ تنظیم", callback_data=f"ads:set:{s}"), Btn("👁 دیدن", callback_data=f"ads:see:{s}"),
                     Btn("🗑 حذف", callback_data=f"ads:del:{s}")])
        rows.append([Btn("🔘 دکمه‌های لینک‌دار", callback_data=f"ads:btn:{s}")])
    return Markup(rows)


async def _send(bot, chat_id, slot=None):
    sql = "SELECT chat_id, msg_id, markup FROM ads WHERE "
    rows = _q(sql + "slot=?", (slot,)) if slot else _q(sql + "enabled=1 ORDER BY slot")
    for from_chat, msg_id, markup in rows:
        try:
            kb = Markup.de_json(json.loads(markup), bot) if markup else None
            await bot.copy_message(chat_id, from_chat, msg_id, reply_markup=kb)
        except Exception as e:
            log.warning("ad not sent: %s", e)
    return len(rows)


async def cmd_ads(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id in ADMINS:
        ctx.user_data.pop("ad_slot", None)
        ctx.user_data.pop("ad_btn", None)
        await update.message.reply_text("📢 مدیریت تبلیغ", reply_markup=_panel())


async def on_ads_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q.from_user.id not in ADMINS:
        await q.answer("⛔", show_alert=True)
        raise ApplicationHandlerStop
    _, act, s = q.data.split(":")
    await q.answer()
    if act == "col":
        await _save_button(q, ctx, s)
        raise ApplicationHandlerStop
    slot = int(s)
    if act == "clr":
        _q("UPDATE ads SET markup=NULL WHERE slot=?", (slot,))
        await q.message.reply_text("دکمه‌ها پاک شدن.", reply_markup=_panel())
        raise ApplicationHandlerStop
    if act == "set":
        ctx.user_data.pop("ad_btn", None)
        ctx.user_data["ad_slot"] = slot
        await q.message.reply_text(f"پیام تبلیغ {slot} رو بفرست (متن، عکس، ویدیو یا فوروارد).\nلغو: /ads")
    elif act == "btn":
        if not _q("SELECT 1 FROM ads WHERE slot=?", (slot,)):
            await q.message.reply_text("اول خود تبلیغ رو تنظیم کن.")
        else:
            ctx.user_data.pop("ad_slot", None)
            ctx.user_data["ad_btn"] = {"slot": slot}
            await q.message.reply_text("روی دکمه چی نوشته بشه؟\nلغو: /ads")
    elif act == "see":
        if not await _send(ctx.bot, q.message.chat_id, slot):
            await q.message.reply_text("این جایگاه خالیه.")
    else:
        if act == "tog":
            _q("UPDATE ads SET enabled=1-enabled WHERE slot=?", (slot,))
        elif act == "del":
            _q("DELETE FROM ads WHERE slot=?", (slot,))
        try:
            await q.edit_message_reply_markup(reply_markup=_panel())
        except Exception:
            pass
    raise ApplicationHandlerStop


async def _save_button(q, ctx, color):
    btn = ctx.user_data.get("ad_btn") or {}
    if "url" not in btn:
        return
    ctx.user_data.pop("ad_btn")
    slot = btn["slot"]
    row = _q("SELECT markup FROM ads WHERE slot=?", (slot,))
    if not row:
        return
    kb = json.loads(row[0][0]) if row[0][0] else {"inline_keyboard": []}
    b = {"text": btn["text"], "url": btn["url"]}
    if color != "none":
        b["style"] = color
    kb["inline_keyboard"].append([b])
    _q("UPDATE ads SET markup=? WHERE slot=?", (json.dumps(kb, ensure_ascii=False), slot))
    await q.edit_message_text("✅ دکمه اضافه شد. پیش‌نمایش:")
    await _send(ctx.bot, q.message.chat.id, slot)
    await q.message.reply_text("دکمه‌ی دیگه‌ای می‌خوای؟", reply_markup=Markup([
        [Btn("➕ دکمه‌ی بعدی", callback_data=f"ads:btn:{slot}")],
        [Btn("🗑 پاک کردن دکمه‌ها", callback_data=f"ads:clr:{slot}")]]))


async def on_new_ad(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    btn = ctx.user_data.get("ad_btn")
    if msg and btn and msg.from_user.id in ADMINS:
        text = (msg.text or "").strip()
        if "text" not in btn:
            if not text:
                await msg.reply_text("متن دکمه رو بنویس.\nلغو: /ads")
            else:
                btn["text"] = text[:64]
                await msg.reply_text("حالا لینک رو بفرست.\nمثلاً @YourBot یا https://t.me/YourBot")
        else:
            url = text
            if url.startswith("@"):
                url = "https://t.me/" + url[1:]
            elif url.startswith("t.me/"):
                url = "https://" + url
            if not url.startswith(("https://", "http://", "tg://")) or " " in url:
                await msg.reply_text("❌ لینک درست نیست، دوباره بفرست.\nلغو: /ads")
            else:
                btn["url"] = url
                await msg.reply_text("رنگ دکمه؟", reply_markup=Markup([
                    [Btn("🔴 قرمز", callback_data="ads:col:danger"), Btn("🔵 آبی", callback_data="ads:col:primary")],
                    [Btn("🟢 سبز", callback_data="ads:col:success"), Btn("⚪ ساده", callback_data="ads:col:none")]]))
        raise ApplicationHandlerStop
    slot = ctx.user_data.get("ad_slot")
    if not msg or not slot or msg.from_user.id not in ADMINS:
        return
    ctx.user_data.pop("ad_slot")
    markup = json.dumps(msg.reply_markup.to_dict()) if msg.reply_markup else None
    _q("INSERT OR REPLACE INTO ads(slot,chat_id,msg_id,markup,enabled) VALUES(?,?,?,?,1)",
       (slot, msg.chat_id, msg.message_id, markup))
    await msg.reply_text(f"✅ تبلیغ {slot} ذخیره شد. پیام اصلی رو از این چت پاک نکن.", reply_markup=_panel())
    raise ApplicationHandlerStop      # تا ربات پیام تبلیغ رو آهنگ یا جستجو حساب نکنه


async def on_clip_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if msg and msg.text and CLIP_RE.search(msg.text):
        await _send(ctx.bot, msg.chat_id)


def register(app, admin_ids):
    ADMINS.update(admin_ids)
    app.add_handler(CommandHandler("ads", cmd_ads), group=-10)
    app.add_handler(CallbackQueryHandler(on_ads_button, pattern=r"^ads:"), group=-10)
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, on_new_ad), group=-10)
    # بعد از هندلر اصلی اجرا می‌شه، یعنی وقتی کلیپ ارسال شده
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT, on_clip_link), group=10)
