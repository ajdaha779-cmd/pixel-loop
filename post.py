"""Автовыкладка: следующий ролик из queue.json в Instagram по слотам (московское время).

python post.py now    — выложить, если наступил слот, а в этом слоте ещё не выкладывали
python post.py wait   — дождаться следующего слота (если он ближе 5,4 ч) и выложить
python post.py status — показать очередь
Видео лежат ассетами релиза «videos» этого репозитория, Instagram забирает их по ссылке.
"""
import datetime as dt, json, os, sys, time
from pathlib import Path
from zoneinfo import ZoneInfo

import instagram

ROOT = Path(__file__).resolve().parent
TZ = ZoneInfo("Europe/Moscow")
SLOTS = [(9, 0), (12, 0), (15, 0), (18, 0), (20, 0), (22, 0)]   # МСК: 6 в день, только активное время (с 29.12)
STATE = ROOT / "data" / "posted.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "ajdaha779-cmd/pixel-loop")


def load():
    st = json.loads(STATE.read_text()) if STATE.exists() else {"posted": [], "last_slot": ""}
    q = json.loads((ROOT / "queue.json").read_text())
    done = {p["file"] for p in st["posted"]}
    return st, [f for f in q if f not in done]


def slot_times(day):
    # случайный, но постоянный для даты сдвиг 5–39 мин, чтобы не постить ровно в :00 (с 30.12)
    import zlib
    return [dt.datetime(day.year, day.month, day.day, h, m, tzinfo=TZ)
            + dt.timedelta(minutes=5 + zlib.crc32(f"{day:%Y%m%d}{h}".encode()) % 35) for h, m in SLOTS]


def current_slot(now):
    past = [s for s in slot_times(now) if s <= now]
    return past[-1] if past else None


def next_slot(now):
    for d in (0, 1):
        for s in slot_times(now + dt.timedelta(days=d)):
            if s > now:
                return s


def post_one(slot):
    if (ROOT / "PAUSE").exists():
        print("пауза (файл PAUSE) — не публикую")
        return False
    st, todo = load()
    if not todo:
        print("очередь пуста")
        return False
    if st.get("last_slot") == slot.isoformat():
        print(f"слот {slot:%d.%m %H:%M} уже отработан")
        return False
    f = todo[0]
    cap_dir = "captions_ru" if (ROOT / "RU").exists() else "captions"   # файл RU включает русские подписи
    cap_file = ROOT / cap_dir / (Path(f).stem + ".txt")
    caption = cap_file.read_text().strip() if cap_file.exists() else ""
    url = f"https://github.com/{REPO}/releases/download/videos/{f}"
    mid = instagram.publish_reel(url, caption)
    st["posted"].append({"file": f, "media_id": mid, "at": dt.datetime.now(TZ).isoformat(timespec="minutes")})
    st["last_slot"] = slot.isoformat()
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    print(f"опубликован {f} (id {mid}), в очереди осталось {len(todo) - 1}")
    return True


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "now"
    now = dt.datetime.now(TZ)
    if cmd == "status":
        st, todo = load()
        print(f"опубликовано {len(st['posted'])}, в очереди {len(todo)}: {todo[:5]}…")
        print(f"последний слот {st.get('last_slot')}, следующий {next_slot(now):%d.%m %H:%M} МСК")
    elif cmd == "now":
        s = current_slot(now)
        if s and now - s < dt.timedelta(hours=2):
            post_one(s)
        else:
            print(f"сейчас {now:%H:%M} МСК — слота нет, следующий {next_slot(now):%H:%M}")
    elif cmd == "wait":
        s = next_slot(now)
        wait = (s - now).total_seconds()
        nap = min(wait + 5, 5.3 * 3600)   # запуск в GitHub живёт до 6 ч — ночью ждём в два захода
        print(f"следующий слот {s:%d.%m %H:%M} МСК, жду {nap / 60:.0f} мин")
        time.sleep(max(0, nap))
        if dt.datetime.now(TZ) >= s:
            post_one(s)

if __name__ == "__main__":
    main()
