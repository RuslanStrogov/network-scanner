"""Telegram notification module for network alerts."""
import requests
from typing import Optional

class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str, topic_id: Optional[str] = None):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.topic_id = topic_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"

    def send_message(self, text: str, parse_mode: str = "Markdown") -> dict:
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode
        }
        if self.topic_id:
            payload["message_thread_id"] = self.topic_id
        resp = requests.post(f"{self.base_url}/sendMessage", json=payload)
        return resp.json()

    def alert_new_device(self, ip: str, hostname: Optional[str] = None):
        text = f"🆕 *Новое устройство в сети!*\nIP: `{ip}`"
        if hostname:
            text += f"\nHostname: `{hostname}`"
        return self.send_message(text)

    def alert_device_offline(self, ip: str, name: str = ""):
        text = f"⚠️ *Устройство оффлайн!* `{ip}`"
        if name:
            text += f" ({name})"
        return self.send_message(text)
