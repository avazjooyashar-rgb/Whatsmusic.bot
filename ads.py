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
COLORS = {"قرمز": "danger", "آبی": "primary", "ابی": "primary", "سبز": "success"}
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
    slot = int(s)
    await q.answer()
    if act == "set":
        ctx.user_data.pop("ad_btn", None)
        ctx.user_data["ad_slot"] = slot
        await q.message.reply_text(f"پیام تبلیغ {slot} رو بفرست (متن، عکس، ویدیو یا فوروارد).\nلغو: /ads")
    elif act == "btn":
        if not _q("SELECT 1 FROM ads WHERE slot=?", (slot,)):
            await q.message.reply_text("اول خود تبلیغ رو تنظیم کن.")
        else:
            ctx.user_data.pop("ad_slot", None)
            ctx.user_data["ad_btn"] = slot
            await q.message.reply_text(
                "هر دکمه تو یه خط:\nمتن | لینک | رنگ\n\nمثال:\nدریافت هدیه | https://t.me/example | قرمز\n"
                "رایگان بچرخان | https://t.me/example | آبی\n\nرنگ: قرمز، آبی، سبز (اختیاری)\nلغو: /ads")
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


async def on_new_ad(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    slot = ctx.user_data.get("ad_btn")
    if msg and slot and msg.from_user.id in ADMINS:
        rows = []
        for line in (msg.text or "").splitlines():
            parts = [x.strip() for x in line.split("|")]
            if len(parts) < 2 or not parts[0] or not parts[1].startswith(("https://", "http://", "tg://")):
                continue
            color = COLORS.get(parts[2]) if len(parts) > 2 else None
            rows.append([Btn(parts[0], url=parts[1], api_kwargs={"style": color} if color else None)])
        if not rows:
            await msg.reply_text("❌ فرمت درست نبود: متن | لینک | رنگ\nلغو: /ads")
        else:
            ctx.user_data.pop("ad_btn")
            _q("UPDATE ads SET markup=? WHERE slot=?", (json.dumps(Markup(rows).to_dict()), slot))
            await msg.reply_text("✅ دکمه‌ها ذخیره شد.")
            await _send(ctx.bot, msg.chat_id, slot)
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
