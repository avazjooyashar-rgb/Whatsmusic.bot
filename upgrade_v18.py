"""recognition.py v17.2 -> v18  (اجرا داخل پوشه‌ی ربات: python3 upgrade_v18.py)
اگه حتی یک تکه پیدا نشه، هیچ چیزی تغییر نمی‌کنه."""
import shutil
import sys

PATH = "recognition.py"
CHANGES = [
    # سقف زمان: جواب خوب تا ۷ ثانیه، وگرنه حداکثر تا ۱۴
    ('ANSWER_BY = _f("ANSWER_BY", 14)', 'ANSWER_BY = _f("ANSWER_BY_FAST", 7)\nHARD_BY = _f("HARD_BY", 14)'),
    ('if now - t0 >= ANSWER_BY:',
     'if now - t0 >= ANSWER_BY and (now - t0 >= HARD_BY or (groups and groups[0]["w"] >= GUESS_MIN_W)):'),
    ('end = min(deadline, t0 + WHISPER_WAIT)', 'end = min(deadline, t0 + WHISPER_WAIT, t0 + HARD_BY)'),
    ('lr_end = min(deadline, time.time() + (', 'lr_end = min(deadline, t0 + HARD_BY, time.time() + ('),
    ('min(deadline - time.time(), LYRICS_FINAL_WAIT)',
     'min(deadline - time.time(), t0 + HARD_BY - time.time(), LYRICS_FINAL_WAIT)'),
    # آخرین راه هم‌زمان با متن ترانه اجرا بشه
    ('take_lyrics(block=True)', 'take_lyrics(block=not LAST_RESORT)'),
    # دو تکه هم‌زمان به ACR (دقیق‌تر و سریع‌تر، سهمیه‌ی بیشتر)
    ('        launch(0)\n        for i in range(1, len(pieces)):',
     '        launch(0)\n        if len(pieces) > 1:\n            launch(1)\n        for i in range(2, len(pieces)):'),
    # صبرهای کوتاه‌تر
    ('FAST_GRACE = _f("FAST_GRACE", 2)', 'FAST_GRACE = _f("FAST_GRACE", 1)'),
    ('SOFT_LAUNCH = _f("SOFT_LAUNCH", 4)', 'SOFT_LAUNCH = _f("SOFT_LAUNCH", 1.5)'),
    ('ACR_TIMEOUT = 15\n', 'ACR_TIMEOUT = _f("ACR_TIMEOUT", 7)\n'),
    ('"GROQ_TIMEOUT", 12)', '"GROQ_TIMEOUT", 8)'),
    ('"LYRICS_SEARCH_BUDGET", 9)', '"LYRICS_SEARCH_BUDGET", 6)'),
    ('"WEB_TIMEOUT", 6)', '"WEB_TIMEOUT", 4)'),
    ('r = f.result(timeout=8)', 'r = f.result(timeout=3)'),
    # صف‌ها: درخواست قبلی، بعدی رو معطل نکنه
    ('_WPOOL = ThreadPoolExecutor(max_workers=1,', '_WPOOL = ThreadPoolExecutor(max_workers=3,'),
    ('_LPOOL = ThreadPoolExecutor(max_workers=3,', '_LPOOL = ThreadPoolExecutor(max_workers=8,'),
    ('"VAR_WORKERS", 2)', '"VAR_WORKERS", 4)'),
    # دانلود: صف جدا برای کاور و حداکثر ۲ ثانیه انتظار
    ('_DPOOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="dl")',
     '_DPOOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="dl")\n'
     '_CPOOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="cover")'),
    ('cover_f = _DPOOL.submit(', 'cover_f = _CPOOL.submit('),
    ('cover = cover_f.result(timeout=15)', 'cover = cover_f.result(timeout=2)'),
    # حدس‌ها هم از قبل دانلود بشن
    ('if res and not res.get("guess"):', 'if res:'),
    ('log.info("recognition v17.2:', 'log.info("recognition v18:'),
]

src = open(PATH, encoding="utf-8").read().replace("\r\n", "\n")
if "HARD_BY" in src:
    sys.exit("قبلاً اعمال شده.")
bad = [old for old, _ in CHANGES if src.count(old) != 1]
if bad:
    sys.exit("تغییری اعمال نشد. این تکه‌ها پیدا نشدن:\n" + "\n".join(bad))
for old, new in CHANGES:
    src = src.replace(old, new)
compile(src, PATH, "exec")
shutil.copy(PATH, PATH + ".bak")
open(PATH, "w", encoding="utf-8").write(src)
print("OK: v18 ساخته شد. نسخه‌ی قبلی: recognition.py.bak")
