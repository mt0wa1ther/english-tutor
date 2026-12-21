#!/usr/bin/env python3
import json, os, random, sys, math
from datetime import datetime, timedelta, date

BASE = os.path.expanduser("~/.cache/english-tutor")
BANK_FILE = os.path.join(BASE, "bank.json")
STATE_FILE = os.path.join(BASE, "state.json")
CFG_FILE = os.path.expanduser("~/.config/english-tutor/config.json")
RANKS = ["Новичок","Ученик","Практик","Знаток","Эксперт","Мастер","Полиглот","Легенда"]
BAND_THRESHOLD = 30
MAX_INTERVAL = 3650

def norm(s): return s.lower().strip().replace("ё", "е").replace("’", "'")

def fresh_state():
    return {"xp":0,"streak":0,"last_study":None,"reviews_today":0,"new_today":0,
            "current":None,"reveal_mode":True,"today_words":[],"progress":{},"band":1}

def sanitize_state(s):
    if not isinstance(s.get("progress"), dict):
        s["progress"] = {}
    now = datetime.now()
    for k, p in list(s["progress"].items()):
        if not isinstance(p, dict):
            s["progress"].pop(k, None); continue
        try: ease = float(p.get("ease", 2.5) or 2.5)
        except Exception: ease = 2.5
        ease = max(1.3, min(ease, 3.2))
        try: interval = int(p.get("interval", 0) or 0)
        except Exception: interval = 0
        interval = max(0, min(interval, MAX_INTERVAL))
        try: reps = int(p.get("reps", 0) or 0)
        except Exception: reps = 0
        reps = max(0, reps)
        try: lapses = int(p.get("lapses", 0) or 0)
        except Exception: lapses = 0
        lapses = max(0, lapses)
        nr = p.get("next_review")
        if nr:
            try:
                dt = datetime.fromisoformat(nr)
                if dt.year > 9998 or dt.year < 1970:
                    nr = (now + timedelta(days=interval)).isoformat()
            except Exception:
                nr = (now + timedelta(days=interval)).isoformat()
        p.update({"ease": round(ease,3), "interval": interval, "reps": reps, "lapses": lapses, "next_review": nr})
    try: s["xp"] = max(0, int(s.get("xp",0) or 0))
    except Exception: s["xp"] = 0
    try: s["streak"] = max(0, int(s.get("streak",0) or 0))
    except Exception: s["streak"] = 0
    try: s["reviews_today"] = max(0, int(s.get("reviews_today",0) or 0))
    except Exception: s["reviews_today"] = 0
    try: s["new_today"] = max(0, int(s.get("new_today",0) or 0))
    except Exception: s["new_today"] = 0
    try: s["band"] = max(1, min(10, int(s.get("band",1) or 1)))
    except Exception: s["band"] = 1
    if not isinstance(s.get("today_words"), list):
        s["today_words"] = []
    return s

def load_cfg():
    cfg = {"daily_new": 25, "daily_goal": 50}
    if os.path.exists(CFG_FILE):
        try: cfg.update(json.load(open(CFG_FILE, encoding="utf-8")))
        except Exception: pass
        if cfg.get("daily_goal", 0) < 50: cfg["daily_goal"] = 50
        if cfg.get("daily_new", 0) < 25: cfg["daily_new"] = 25
    os.makedirs(os.path.dirname(CFG_FILE), exist_ok=True)
    json.dump(cfg, open(CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return cfg

def load_bank():
    if os.path.exists(BANK_FILE):
        try:
            b = json.load(open(BANK_FILE, encoding="utf-8"))
            if b: return b
        except Exception: pass
    return [{"word":"friend","translation":"друг","phonetic":"/frend/","example":"She is my best friend.","difficulty":1}]

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            s = json.load(open(STATE_FILE, encoding="utf-8"))
            s.setdefault("progress", {})
            s.setdefault("today_words", [])
            s.setdefault("reveal_mode", True)
            s.setdefault("band", 1)
            return sanitize_state(s)
        except Exception: pass
    return fresh_state()

def save_state(s):
    json.dump(sanitize_state(s), open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def reset_daily_if_needed(s):
    today_s = date.today().isoformat()
    last = s.get("last_study")
    if last and last != today_s:
        s["reviews_today"] = 0; s["new_today"] = 0; s["today_words"] = []

def touch_study(s):
    today_s = date.today().isoformat()
    last = s.get("last_study")
    if last != today_s:
        if last:
            try:
                delta = (date.today() - date.fromisoformat(last)).days
                s["streak"] = (s.get("streak", 0) + 1) if delta == 1 else 1
            except Exception: s["streak"] = 1
        else: s["streak"] = 1
        s["last_study"] = today_s; s["reviews_today"] = 0; s["new_today"] = 0; s["today_words"] = []

def level_info(xp):
    lvl = int(math.sqrt(max(0,xp)/40)) + 1
    return lvl, RANKS[min(len(RANKS)-1, lvl-1)]

def sm2(prog, grade):
    now = datetime.now()
    try: ease = float(prog.get("ease", 2.5) or 2.5)
    except Exception: ease = 2.5
    ease = max(1.3, min(ease, 3.2))
    try: interval = int(prog.get("interval", 0) or 0)
    except Exception: interval = 0
    interval = max(0, min(interval, MAX_INTERVAL))
    try: reps = int(prog.get("reps", 0) or 0)
    except Exception: reps = 0
    reps = max(0, reps)
    try: lapses = int(prog.get("lapses", 0) or 0)
    except Exception: lapses = 0
    lapses = max(0, lapses)

    if grade == "again":
        ease = max(1.3, ease-0.2); interval = 0; reps = 0; lapses += 1; gained = 2
    elif grade == "hard":
        ease = max(1.3, ease-0.14)
        interval = 1 if reps==0 else max(1, min(MAX_INTERVAL, round(interval*1.2)))
        reps += 1; gained = 6
    elif grade == "easy":
        ease = min(3.2, ease+0.1)
        interval = 2 if reps==0 else max(2, min(MAX_INTERVAL, round(max(interval,1)*ease*1.3)))
        reps += 1; gained = 15
    else:
        interval = 1 if reps==0 else (3 if reps==1 else max(1, min(MAX_INTERVAL, round(interval*ease))))
        reps += 1; gained = 10
    interval = max(0, min(int(interval), MAX_INTERVAL))
    try:
        nr = (now+timedelta(days=interval)).isoformat()
    except (OverflowError, ValueError):
        interval = MAX_INTERVAL
        nr = (now+timedelta(days=MAX_INTERVAL)).isoformat()
    prog.update({"ease": round(ease,3), "interval": interval, "reps": reps, "lapses": lapses, "next_review": nr})
    return gained

def mark_today(s, word):
    if word not in s["today_words"]: s["today_words"].append(word)

def get_bank_map(bank):
    return {norm(w["word"]): w for w in bank}

def maybe_advance_band(s, bank_map):
    band = s.get("band", 1)
    if band >= 10: return False
    learned = 0
    for k, p in s["progress"].items():
        if p.get("reps", 0) <= 0: continue
        w = bank_map.get(k)
        if not w or w.get("excluded"): continue
        if w.get("difficulty", 10) == band: learned += 1
    if learned >= BAND_THRESHOLD:
        s["band"] = band + 1
        return True
    return False

def select_new_words(s, cfg, bank, now):
    band = s.get("band", 1)
    allowed = max(0, cfg["daily_new"] - s.get("new_today", 0))
    if allowed == 0: return []
    today_set = set(s.get("today_words", []))
    candidates = []
    for w in bank:
        if w.get("excluded"): continue
        if w.get("difficulty", 10) != band: continue
        key = norm(w["word"])
        if key in today_set: continue
        p = s["progress"].get(key)
        if p and p.get("reps", 0) > 0: continue
        if p and p.get("next_review"):
            try:
                if datetime.fromisoformat(p["next_review"]) > now: continue
            except Exception: pass
        candidates.append(w)
    random.shuffle(candidates)
    return candidates[:allowed]

def pick_queue(s, cfg, bank, bank_map, today_only=False):
    now = datetime.now()
    progress = s["progress"]
    today_pool = []
    for tw in s.get("today_words", []):
        w = bank_map.get(norm(tw))
        if w: today_pool.append(w)
    if today_only:
        random.shuffle(today_pool); return today_pool

    due_old = []
    for key, p in progress.items():
        if p.get("reps",0) <= 0: continue
        nr = p.get("next_review")
        if nr:
            try:
                if datetime.fromisoformat(nr) > now: continue
            except Exception: pass
        w = bank_map.get(key)
        if w: due_old.append(w)
    random.shuffle(due_old)
    due_new = select_new_words(s, cfg, bank, now)

    q = []; pool_today = today_pool[:]; pool_new = due_new[:]; pool_old = due_old[:]
    while pool_new or pool_old or pool_today:
        r = random.random()
        if pool_today and r < 0.35: q.append(pool_today.pop(random.randrange(len(pool_today))))
        elif pool_new and (not pool_old or r < 0.70): q.append(pool_new.pop(random.randrange(len(pool_new))))
        elif pool_old: q.append(pool_old.pop(random.randrange(len(pool_old))))
        elif pool_today: q.append(pool_today.pop(random.randrange(len(pool_today))))
        elif pool_new: q.append(pool_new.pop(random.randrange(len(pool_new))))
    return q

def _fmt_num(n):
    n = int(n or 0)
    if n >= 1000000: return f"{n/1000000:.1f}M".replace(".0M","M")
    if n >= 10000: return f"{n//1000}k"
    if n >= 1000: return f"{n/1000:.1f}k".replace(".0k","k")
    return str(n)

def bar_info(s, bank):
    usable = [w for w in bank if not w.get("excluded")]
    total = max(1, len(usable))
    learned = 0; mastered = 0
    for k, p in s["progress"].items():
        if p.get("reps",0) > 0: learned += 1
        if p.get("reps",0) >= 3 and p.get("interval",0) >= 10: mastered += 1
    filled = int(5*learned/total)
    return "▓"*filled + "░"*(5-filled), learned, mastered, total

def emit(s, cfg, bank):
    bank_map = get_bank_map(bank)
    lvl, rank = level_info(s.get("xp",0))
    bar, learned, mastered, total = bar_info(s, bank)
    cur_name = s.get("current")
    cur = bank_map.get(norm(cur_name)) if cur_name else None
    if cur is None:
        q = pick_queue(s, cfg, bank, bank_map)
        if q:
            cur = q[0]; s["current"] = cur["word"]
        else:
            s["current"] = None
    if cur:
        rev = s.get("reveal_mode", True)
        payload = {
            "word": cur["word"], "phonetic": cur.get("phonetic",""),
            "translation": cur["translation"] if rev else "👁 Нажми на глаз",
            "example": cur.get("example","") if rev else "💡 Сначала вспомни сам",
            "toggle_label": "Скрыть" if rev else "Показать",
        }
    else:
        payload = {
            "word": "🎉 Цель дня!", "phonetic": "Отличная работа",
            "translation": "Все слова на сегодня повторены",
            "example": "Закрепи через 🔁 День", "toggle_label": "Показать",
        }
    total_short = _fmt_num(total)
    payload.update({
        "progress_bar": f"{bar} {_fmt_num(learned)}/{total_short}",
        "daily_text": f"{s.get('reviews_today',0)}/{cfg['daily_goal']}",
        "today_count": len(s.get("today_words",[])),
        "total_count": total_short,
        "band": s.get("band", 1),
        "xp": s.get("xp",0), "level": lvl, "rank": rank,
        "streak": s.get("streak",0),
        "mastery_text": f"{_fmt_num(mastered)}"
    })
    save_state(s)
    print(json.dumps(payload, ensure_ascii=False))

def levenshtein(a, b):
    if a == b: return 0
    if not a: return len(b)
    if not b: return len(a)
    prev = list(range(len(b)+1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j]+1, cur[j-1]+1, prev[j-1]+(ca!=cb)))
        prev = cur
    return prev[-1]

def check_answer(word, direction, user_ans):
    u = norm(user_ans)
    if not u:
        return False, "again", (
            "👁 Пустой ответ — вот правильный ответ:\n"
            f"   🇬🇧 {word['word']}  {word.get('phonetic','')}\n"
            f"   🇷🇺 {word['translation']}"
        )
    if direction == "ru2en":
        target = norm(word["word"])
        if u == target: return True, "good", "✅ Идеально! +10 XP"
        dist = levenshtein(u, target)
        if dist <= 2 and len(target) >= 4:
            return False, "again", f"⚠️ Опечатка! Правильно: {word['word']} (ты: {user_ans})"
        return False, "again", f"❌ Неверно! Правильное написание: {word['word']}"
    else:
        variants = [norm(x) for x in word["translation"].replace("/", ",").split(",") if x.strip()]
        if any(u == v for v in variants): return True, "good", "✅ Верно! +10 XP"
        if any(u in v or v in u for v in variants if len(u) >= 3):
            return True, "good", f"✅ Засчитано! Точный перевод: {word['translation']}"
        best_dist = min(levenshtein(u, v) for v in variants) if variants else 99
        if best_dist <= 2:
            return True, "hard", f"⚠️ Почти! Правильно: {word['translation']} (+6 XP)"
        return False, "again", f"❌ Неверно! Перевод: {word['translation']} | English: {word['word']}"

def run_quiz(cfg, s, bank, today_only=False):
    bank_map = get_bank_map(bank)
    print("\033[2J\033[H", end="")
    print("=== 🔁 ЗАКРЕПЛЕНИЕ СЛОВ ЗА СЕГОДНЯ ===" if today_only else "=== ⌨️ РАЗНОБОЙ: RU ↔ EN + ПОВТОР СЕГОДНЯШНИХ ===")
    print("Ctrl+C — выход.\n")
    try:
        session_count = 0; wrong_retry = []; last_dir = None
        while True:
            if wrong_retry:
                w = wrong_retry.pop(0)
                direction = "ru2en" if last_dir == "en2ru" else "en2ru"
            else:
                q = pick_queue(s, cfg, bank, bank_map, today_only=today_only)
                if not q:
                    print("🎉 Слов за сегодня пока нет." if today_only else "🎉 Все слова на сегодня отработаны!")
                    break
                w = q[0]
                if last_dir == "en2ru": direction = "ru2en"
                elif last_dir == "ru2en": direction = "en2ru"
                else: direction = random.choice(["en2ru", "ru2en"])
                p = s["progress"].get(norm(w["word"]), {})
                if p.get("reps",0) == 0 and random.random() < 0.65: direction = "en2ru"
            last_dir = direction
            lvl, rank = level_info(s.get("xp",0))
            bar, learned, mastered, total = bar_info(s, bank)
            print(f"📗Ур.{s.get('band',1)} | Lv.{lvl} {rank} | 🔥{s.get('streak',0)}д | ⚡{s.get('xp',0)} XP | {bar} {learned}/{total} | 🎯{s.get('reviews_today',0)}/{cfg['daily_goal']}")
            print("-" * 52)
            if direction == "en2ru":
                print(f"🇬🇧 СЛОВО:  {w['word']}   {w.get('phonetic','')}")
                print("✍️  Напиши перевод на русском (Enter без ответа — показать ответ):")
            else:
                print(f"🇷🇺 ПЕРЕВОД:  {w['translation']}")
                print("✍️  Напиши слово по-английски (Enter без ответа — показать ответ):")
            try: ans = input("> ")
            except EOFError: break
            ok, grade, msg = check_answer(w, direction, ans)
            key = norm(w["word"])
            prog = s["progress"].get(key, {"ease":2.5,"interval":0,"reps":0,"lapses":0,"next_review":None})
            was_new = prog.get("reps",0) == 0
            touch_study(s)
            s["xp"] = s.get("xp",0) + sm2(prog, grade)
            s["progress"][key] = prog
            s["reviews_today"] = s.get("reviews_today",0) + 1
            if was_new: s["new_today"] = s.get("new_today",0) + 1
            mark_today(s, w["word"])
            s["current"] = None
            if maybe_advance_band(s, bank_map):
                print(f"\n🎉 УРОВЕНЬ ПОВЫШЕН! Теперь 📗Ур.{s['band']}")
            save_state(s)
            print(msg)
            if w.get("example"): print(f"💡 Пример: {w['example']}")
            if not ok: wrong_retry.append(w)
            elif not today_only and random.random() < 0.35: wrong_retry.append(w)
            session_count += 1
            try: input("\n[Enter — дальше] ")
            except EOFError: break
            print("\n")
        print(f"\nСессия завершена: слов отработано {session_count}. XP: {s.get('xp',0)}")
    except KeyboardInterrupt:
        save_state(s); print("\n\n⏸ Выход. Прогресс сохранён!")

def reset_confirm(cfg, s, bank):
    print("\033[2J\033[H", end="")
    learned = sum(1 for p in s.get("progress", {}).values() if p.get("reps", 0) > 0)
    print("=== ⚠️  СБРОС ПРОГРЕССА ENGLISH TUTOR ===")
    print("Будут удалены:")
    print(f"  • XP: {s.get('xp', 0)}")
    print(f"  • Серия дней: {s.get('streak', 0)}")
    print(f"  • Изучаемые/выученные слова: {learned}")
    print(f"  • Уровень сложности: 📗Ур.{s.get('band', 1)} → сброс на Ур.1")
    print("  • Слова за сегодня и все интервалы повторения")
    print("Словарь (bank.json), разметка сложности и настройки останутся.")
    print("")
    print("Чтобы подтвердить сброс, введи ровно: СБРОС")
    print("Любой другой ввод — отмена.")
    try:
        ans = input("Подтверждение: ").strip()
    except EOFError:
        ans = ""
    if ans in ("СБРОС", "RESET", "сброс", "reset"):
        s.clear()
        s.update(fresh_state())
        save_state(s)
        print("\n✅ Прогресс и уровень сброшены в ноль (📗Ур.1).")
    else:
        print("\n⏸ Отменено — ничего не изменено.")
    try:
        input("\n[Enter — закрыть] ")
    except EOFError:
        pass

def main():
    cfg = load_cfg(); s = load_state(); bank = load_bank(); reset_daily_if_needed(s); args = sys.argv[1:]
    bank_map = get_bank_map(bank)
    if "--reset-confirm" in args:
        reset_confirm(cfg, s, bank)
        emit(s, cfg, bank)
        return
    if "--reset" in args:
        s = fresh_state(); save_state(s)
        print("✅ Прогресс и уровень сброшены (словарь и сложность сохранены). Ур.1.")
        emit(s, cfg, bank); return
    if "--quiz" in args: run_quiz(cfg, s, bank, today_only=False); return
    if "--today" in args: run_quiz(cfg, s, bank, today_only=True); return
    if "--toggle" in args:
        s["reveal_mode"] = not s.get("reveal_mode", True); emit(s, cfg, bank); return
    if "--skip" in args:
        s["current"] = None; emit(s, cfg, bank); return
    if "--review" in args:
        i = args.index("--review"); grade = args[i+1] if i+1 < len(args) else "good"
        if grade not in ("again","hard","good","easy"): grade = "good"
        cur = s.get("current")
        if cur:
            key = norm(cur)
            prog = s["progress"].get(key, {"ease":2.5,"interval":0,"reps":0,"lapses":0,"next_review":None})
            was_new = prog.get("reps",0) == 0
            touch_study(s)
            s["xp"] = s.get("xp",0) + sm2(prog, grade)
            s["progress"][key] = prog
            s["reviews_today"] = s.get("reviews_today",0) + 1
            if was_new: s["new_today"] = s.get("new_today",0) + 1
            mark_today(s, cur)
            s["current"] = None
            maybe_advance_band(s, bank_map)
            save_state(s)
        emit(s, cfg, bank); return
    if "--stats" in args:
        usable = [w for w in bank if not w.get("excluded")]
        cur_band = s.get("band", 1)
        in_band_learned = sum(1 for k, p in s["progress"].items() if p.get("reps",0)>0 and bank_map.get(k, {}).get("difficulty") == cur_band)
        band_size = sum(1 for w in usable if w.get("difficulty") == cur_band)
        print(f"Всего слов в базе: {len(bank)} (исключено служебных: {len(bank)-len(usable)})")
        print(f"📗 Текущий уровень сложности: Ур.{cur_band}")
        print(f"   Слов в этом уровне: {band_size}")
        print(f"   Выучено в уровне: {in_band_learned}/{BAND_THRESHOLD} (после перехода на Ур.{cur_band+1})")
        print(f"Всего в процессе изучения: {sum(1 for p in s['progress'].values() if p.get('reps',0)>0)}")
        print(f"XP: {s.get('xp',0)} | Серия: {s.get('streak',0)}")
        print("Сброс прогресса: python3 ~/.cache/english-tutor/engine.py --reset")
        return
    emit(s, cfg, bank)

if __name__ == "__main__": main()
