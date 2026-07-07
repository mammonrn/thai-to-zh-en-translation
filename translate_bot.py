"""
Telegram Thai -> Chinese/English Translator Bot
------------------------------------------------
ดึงข้อความภาษาไทยใหม่ที่ส่งเข้ามาหาบอท แล้วแปลเป็นจีน 1 ข้อความ + อังกฤษ 1 ข้อความ
ด้วย DeepSeek API จากนั้นส่งคำแปลทั้งสองกลับเข้าแชทเดิม
ระหว่างกำลังแปลจะปักรีแอคชั่น ❤️ ไว้ที่ข้อความนั้น แล้วเอาออกเมื่อส่งคำแปลเสร็จ

ออกแบบมาให้รันแบบ "ครั้งเดียวจบ" (one-shot) เหมาะกับ GitHub Actions
ที่ตั้งเวลารันเป็นช่วงๆ (cron) ไม่ใช่โปรแกรมที่รันค้างตลอดเวลา

State (last_update_id) จะถูกเก็บไว้ในไฟล์ state.json แล้ว commit กลับเข้า repo
เพื่อให้รอบถัดไปรู้ว่าอ่านข้อความไปถึงไหนแล้ว (ไม่แปลซ้ำ)
"""

import os
import json
import sys
import time
import urllib.request
import urllib.error

# ---------- ค่าคงที่ / environment variables ----------
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
DEEPSEEK_API_KEY = os.environ["DEEPSEEK_API_KEY"]

STATE_FILE = "state.json"
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
DEEPSEEK_API = "https://api.deepseek.com/chat/completions"
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

# ป้องกันลูป: ต้องรู้ id ของบอทเอง เพื่อไม่แปลข้อความที่ตัวเองส่ง (เผื่อเอาบอทไปใส่กลุ่ม)
ME = None


def http_post_json(url, payload, headers=None, timeout=30):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_get_json(url, timeout=30):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"last_update_id": 0}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def get_me():
    global ME
    if ME is None:
        result = http_get_json(f"{TELEGRAM_API}/getMe")
        ME = result["result"]["id"]
    return ME


def get_updates(offset):
    url = f"{TELEGRAM_API}/getUpdates?offset={offset}&timeout=0"
    result = http_get_json(url)
    return result.get("result", [])


def send_message(chat_id, text):
    if not text:
        return
    payload = {"chat_id": chat_id, "text": text}
    return http_post_json(f"{TELEGRAM_API}/sendMessage", payload)


def set_reaction(chat_id, message_id, emoji="❤️"):
    """ปักรีแอคชั่นบนข้อความที่กำลังประมวลผลอยู่"""
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "reaction": [{"type": "emoji", "emoji": emoji}],
        "is_big": False,
    }
    try:
        http_post_json(f"{TELEGRAM_API}/setMessageReaction", payload)
    except Exception as e:
        print(f"set_reaction failed: {e}", file=sys.stderr)


def clear_reaction(chat_id, message_id):
    """เอารีแอคชั่นออกเมื่อแปลเสร็จแล้ว"""
    payload = {"chat_id": chat_id, "message_id": message_id, "reaction": []}
    try:
        http_post_json(f"{TELEGRAM_API}/setMessageReaction", payload)
    except Exception as e:
        print(f"clear_reaction failed: {e}", file=sys.stderr)


def translate_thai(text):
    """เรียก DeepSeek API แปลข้อความไทยเป็นจีน+อังกฤษ คืนค่า dict {"zh": ..., "en": ...}"""
    system_prompt = (
        "You are a professional Thai-Chinese-English translator. "
        "Given a Thai message, translate it into natural, fluent Simplified Chinese "
        "and natural, fluent English. Keep tone and meaning faithful to the original. "
        "Respond ONLY with valid JSON, no markdown fences, no extra text, in this exact "
        'format: {"zh": "<Chinese translation>", "en": "<English translation>"}'
    )
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
        "max_tokens": 1024,
    }
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
    result = http_post_json(DEEPSEEK_API, payload, headers=headers)
    raw = result["choices"][0]["message"]["content"].strip()

    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    parsed = json.loads(raw)
    return {
        "zh": (parsed.get("zh") or "").strip(),
        "en": (parsed.get("en") or "").strip(),
    }


def main():
    my_id = get_me()
    state = load_state()
    last_update_id = state.get("last_update_id", 0)

    updates = get_updates(offset=last_update_id + 1)
    if not updates:
        print("ไม่มีข้อความใหม่")
        return

    max_update_id = last_update_id

    for update in updates:
        update_id = update["update_id"]
        max_update_id = max(max_update_id, update_id)

        message = update.get("message")
        if not message:
            continue

        sender = message.get("from", {})
        if sender.get("id") == my_id:
            continue  # ข้อความจากตัวเอง ข้ามเพื่อกันลูป

        chat_id = message.get("chat", {}).get("id")
        message_id = message.get("message_id")
        text = message.get("text")

        if not text:
            continue  # ข้ามถ้าไม่ใช่ข้อความตัวอักษร (เช่น รูปภาพ/สติกเกอร์)

        if text.startswith("/start"):
            send_message(
                chat_id,
                "ส่งข้อความภาษาไทยมาได้เลยครับ บอทจะแปลเป็นจีน 1 ข้อความ "
                "และอังกฤษ 1 ข้อความให้อัตโนมัติ",
            )
            continue

        set_reaction(chat_id, message_id, "❤️")
        try:
            result = translate_thai(text)
            send_message(chat_id, result["zh"])
            send_message(chat_id, result["en"])
            print(f"แปลและส่งสำเร็จ: {text[:30]}...")
        except Exception as e:
            print(f"แปลไม่สำเร็จ: {e}", file=sys.stderr)
            try:
                send_message(chat_id, "ขออภัยครับ แปลข้อความนี้ไม่สำเร็จ ลองส่งใหม่อีกครั้ง")
            except Exception:
                pass
        finally:
            clear_reaction(chat_id, message_id)

        time.sleep(1)  # กันโดน rate limit ของ Telegram

    save_state({"last_update_id": max_update_id})


if __name__ == "__main__":
    main()
