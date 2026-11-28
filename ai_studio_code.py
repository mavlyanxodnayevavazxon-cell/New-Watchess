import hashlib
import hmac
import json
import os
import urllib.request
from urllib.parse import parse_qsl
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__)

# Botingiz tokeni va buyurtmalar tushadigan sizning Telegram ID ingiz:
BOT_TOKEN = os.getenv("BOT_TOKEN", "BU_YERGA_BOT_TOKEN_QO'YING")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "BU_YERGA_OZ_TELEGRAM_ID_INGIZNI_QO'YING")


def verify_telegram_init_data(init_data: str, bot_token: str) -> dict | None:
    if not init_data:
        return None
    parsed = dict(parse_qsl(init_data, strict_parsing=True))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calc_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calc_hash, received_hash):
        return None
    return parsed


def tg_send_message(chat_id: str | int, text: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML"
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10)


@app.route("/")
def home():
    return send_from_directory(".", "index.html")


@app.route("/api/order", methods=["POST"])
def receive_order():
    data = request.get_json(silent=True) or {}
    init_data = data.get("initData", "")

    tg_user = {}
    if init_data and "BU_YERGA" not in BOT_TOKEN:
        verified = verify_telegram_init_data(init_data, BOT_TOKEN)
        if not verified:
            return jsonify({"ok": False, "error": "Telegram imzosi noto'g'ri"}), 403
        if "user" in verified:
            tg_user = json.loads(verified["user"])

    cust = data.get("customer", {})
    items = data.get("items", [])
    total = data.get("total", 0)

    items_text = "\n".join(
        f"• <b>{i['brand']} {i['name']}</b> ({i['color']}) × {i['qty']} = {i['price'] * i['qty']:,} so'm".replace(",", " ")
        for i in items
    )
    user_link = f"@{tg_user['username']}" if tg_user.get("username") else f"ID: {tg_user.get('id', 'Noma`lum')}"

    admin_msg = (
        f"⌚️ <b>YANGI BUYURTMA — NEW WATCHES</b>\n\n"
        f"👤 <b>Mijoz:</b> {cust.get('name')}\n"
        f"🆔 <b>Telegram:</b> {user_link}\n"
        f"📞 <b>Tel:</b> {cust.get('phone')}\n"
        f"📍 <b>Hudud:</b> {cust.get('region')}, {cust.get('address') or '-'}\n"
        f"💳 <b>To'lov:</b> {cust.get('payment')}\n\n"
        f"🛍 <b>Tanlangan soatlar:</b>\n{items_text}\n\n"
        f"💰 <b>Jami summa:</b> {total:,} so'm".replace(",", " ")
    )

    try:
        if "BU_YERGA" not in BOT_TOKEN and "BU_YERGA" not in ADMIN_CHAT_ID:
            tg_send_message(ADMIN_CHAT_ID, admin_msg)
            if tg_user.get("id"):
                tg_send_message(
                    tg_user["id"],
                    f"✅ <b>Buyurtmangiz qabul qilindi!</b>\n\nTez orada <b>New Watches</b> menejeri siz bilan bog'lanadi.\nJami: <b>{total:,} so'm</b>".replace(",", " ")
                )
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)