"""کش دائمی آهنگ‌ها (بعد از v18)  |  اجرا داخل پوشه‌ی ربات: python3 upgrade_cache.py"""
import shutil
import sys

PATH = "recognition.py"
CKEY = '''def _ckey(title, artist):
    """کلید کش: «feat» و پرانتز و فرق ی/ي مهم نیست؛ ریمیکس و اسلو جدا می‌مونن"""
    var = ",".join(sorted(set(_DL_VARIANT.findall(fold(title)))))
    name = re.sub(r"[\\W_]+", "", fold(first_artist(artist)))
    return f"{name}|{title_key(title)}|{var}"


def _job(title, artist, dur, cover_url, yt):'''
CHANGES = [
    ('os.path.join(tempfile.gettempdir(), "dl"))',
     'os.path.join(os.path.dirname(os.path.abspath(__file__)), "music_cache"))'),
    ('def _job(title, artist, dur, cover_url, yt):', CKEY),
    ('hashlib.md5(f"{_norm(artist)}|{_norm(title)}".encode())', 'hashlib.md5(_ckey(title, artist).encode())'),
    ('k = (_norm(artist), _norm(title))', 'k = _ckey(title, artist)'),
    # هر بار استفاده، عمر فایل تازه می‌شه
    ('log.info("download cache hit: %s - %s", artist, title)',
     'os.utime(cp)\n            log.info("download cache hit: %s - %s", artist, title)'),
    # آهنگ‌ها ۳۰ روز بعد از آخرین استفاده پاک می‌شن (DL_CACHE_DAYS)
    ('    now = time.time()\n    try:\n        for n in os.listdir(DL_DIR):',
     '    max_age = _f("DL_CACHE_DAYS", 30) * 86400\n    now = time.time()\n    try:\n        for n in os.listdir(DL_DIR):'),
]

src = open(PATH, encoding="utf-8").read().replace("\r\n", "\n")
if "def _ckey" in src:
    sys.exit("قبلاً اعمال شده.")
bad = [old for old, _ in CHANGES if src.count(old) != 1]
if bad:
    sys.exit("تغییری اعمال نشد. این تکه‌ها پیدا نشدن:\n" + "\n".join(bad))
for old, new in CHANGES:
    src = src.replace(old, new)
compile(src, PATH, "exec")
shutil.copy(PATH, PATH + ".v18.bak")
open(PATH, "w", encoding="utf-8").write(src)
print("OK: کش دائمی اضافه شد.")
