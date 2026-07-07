# Telegram Thai Translator Bot (ไทย → จีน + อังกฤษ)

แปลข้อความภาษาไทยที่ส่งเข้ามาหาบอทเป็นจีน 1 ข้อความ + อังกฤษ 1 ข้อความอัตโนมัติ
โดยใช้ DeepSeek API รันผ่าน GitHub Actions ตามตารางเวลาที่กำหนด (ค่าเริ่มต้น: ทุก 5 นาที ตลอดวัน)
ระหว่างกำลังแปลจะปักรีแอคชั่น ❤️ ไว้ที่ข้อความนั้น แล้วเอาออกเมื่อส่งคำแปลเสร็จ

## วิธีตั้งค่า

1. สร้าง repo ใหม่บน GitHub (Public หรือ Private ก็ได้) แล้วอัปโหลดไฟล์ทั้งหมดในโฟลเดอร์นี้ขึ้นไป
   (ต้องมีไฟล์ `translate_bot.py`, `state.json`, และ `.github/workflows/translate.yml`)

2. ไปที่ Settings → Secrets and variables → Actions → New repository secret
   เพิ่ม secret ทั้งหมดนี้:

   | Name | Value |
   |---|---|
   | `TELEGRAM_BOT_TOKEN` | token ของบอท (จาก BotFather) |
   | `DEEPSEEK_API_KEY` | DeepSeek API key ของคุณ |

3. ไปที่แท็บ Actions → เปิดใช้งาน workflow ถ้ายังไม่เปิด

4. **สำคัญ**: ถ้าบอทนี้เคยตั้ง Telegram webhook ไว้ก่อนหน้านี้ ต้องลบออกก่อน
   ไม่งั้น Telegram จะไม่ยอมให้ดึงข้อความแบบ getUpdates:
   ```bash
   curl https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/deleteWebhook
   ```

5. ทดสอบ: ไปที่ workflow "Translate Thai Messages to Chinese/English" → กด "Run workflow"
   เพื่อรันทันที (ไม่ต้องรอถึงรอบถัดไป)

6. เปิดแชทกับบอท พิมพ์ `/start` แล้วลองส่งข้อความภาษาไทย ควรเห็น ❤️ ขึ้นที่ข้อความชั่วครู่
   แล้วบอทตอบกลับมา 2 ข้อความ (จีน, อังกฤษ)

## การทำงาน

- ทุกครั้งที่รัน สคริปต์จะเช็คข้อความใหม่ที่ส่งเข้ามาหาบอทตั้งแต่ครั้งก่อนหน้า
  (เก็บตำแหน่งไว้ใน `state.json`)
- ข้ามข้อความที่ส่งมาจากบอทเอง (กันไม่ให้วนลูป เผื่อเอาบอทไปใส่กลุ่ม)
- ปักรีแอคชั่น ❤️ ที่ข้อความระหว่างกำลังแปล แล้วเอาออกเมื่อส่งคำแปลเสร็จ
- ข้อความที่เหลือจะถูกส่งไปแปลผ่าน DeepSeek แล้วตอบกลับเป็น 2 ข้อความ (จีน, อังกฤษ)

## ปรับตารางเวลา

แก้ไขบรรทัด `cron` ในไฟล์ `.github/workflows/translate.yml`
เวลาที่ใช้ใน cron เป็น **UTC เสมอ** (เวลาไทย = UTC + 7)

ตัวอย่าง: อยากรันเฉพาะช่วง 08:00-22:00 เวลาไทย ทุก 5 นาที
```yaml
schedule:
  - cron: "*/5 1-14 * * *"
```

## หมายเหตุ

- ไม่มี dependency ภายนอกเลย ใช้ `urllib` (stdlib ของ Python) ล้วนๆ ไม่ต้อง `pip install` อะไร
- **ความหน่วง**: เพราะรันตาม cron ทุก 5 นาที การตอบกลับจะช้ากว่า webhook แบบ real-time
  (แต่ไม่ต้องเสียค่าเซิร์ฟเวอร์แยก)
- โมเดลที่ใช้คือ `deepseek-chat` (DeepSeek-V3) ถ้าอยากแม่นขึ้นเปลี่ยนเป็น `deepseek-reasoner`
  ได้ด้วยการเพิ่ม secret/variable `DEEPSEEK_MODEL`
- อย่า commit ไฟล์ `.env` หรือ token ตรงๆ ลง repo ใช้ GitHub Secrets เท่านั้น
  ถ้า repo เป็น Public คนอื่นจะเห็นโค้ดได้ (แต่เห็น Secrets ไม่ได้)
