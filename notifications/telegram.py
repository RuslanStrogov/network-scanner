"""Telegram notification module for network alerts."""
import os
import requests
from typing import Optional

class TelegramNotifier:
    def __init__(self, bot_token: str = "", chat_id: str = "", topic_id: Optional[str] = None):
        # токен можно не передавать — возьмём из окружения
        if not bot_token:
            bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.topic_id = topic_id or None
        self.base_url = f"https://api.telegram.org/bot{bot_token}"

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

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

    @staticmethod
    def _v(value) -> str:
        """Значение в code-обёртке, безопасное для Markdown."""
        s = str(value).strip() if value is not None else ""
        return f"`{s.replace('`', '’')}`" if s else "—"

    @staticmethod
    def _fmt_ts(ts: Optional[str]) -> str:
        try:
            from datetime import datetime
            return datetime.fromisoformat(str(ts)).strftime("%d.%m %H:%M")
        except Exception:
            return ts or "?"

    @staticmethod
    def _plural_raz(n: int) -> str:
        """Русское склонение: 1 раз, 2 раза, 5 раз."""
        n = abs(int(n))
        if n % 10 == 1 and n % 100 != 11:
            return "раз"
        if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
            return "раза"
        return "раз"

    def alert_new_device(self, ip: str, hostname: Optional[str] = None,
                         mac: Optional[str] = None, vendor: Optional[str] = None,
                         device_type: Optional[str] = None, model: Optional[str] = None,
                         subnet: Optional[str] = None, subnet_label: Optional[str] = None,
                         last_seen: Optional[dict] = None, seen_count: int = 0,
                         known: bool = False, role: Optional[str] = None):
        """Алерт о новом устройстве: подсеть в заголовке, MAC, вендор, тип/модель, история по MAC."""
        title = f"🆕 *Новое устройство в сети {subnet_label}!*" if subnet_label \
            else "🆕 *Новое устройство в сети!*"
        # тип и вендор — только в одной строке-подзаголовке (без дублей ниже)
        subtitle_bits = [self._v(device_type or "тип неизвестен")]
        if vendor:
            subtitle_bits.append(self._v(vendor))
        lines = [title, " · ".join(subtitle_bits), f"IP: {self._v(ip)}"]
        lines.append(f"MAC: {self._v(mac)}" if mac else "MAC: `не определён (routed/L3)`")
        if model:
            lines.append(f"Модель: {self._v(model)}")
        lines.append(f"Hostname: {self._v(hostname)}")
        if known and role:
            lines.append(f"✅ В реестре: {role}")
        if mac:
            if last_seen and last_seen.get("ts"):
                ts = self._fmt_ts(last_seen.get("ts"))
                old_ip = last_seen.get("ip")
                times = f", встречалось {seen_count} {self._plural_raz(seen_count)}" if seen_count > 1 else ""
                lines.append(f"📜 По MAC в логах: {ts}, IP {self._v(old_ip)}{times}")
                if old_ip and old_ip != ip:
                    lines.append("⚠️ MAC сменил IP (DHCP/переподключение)")
            else:
                lines.append("📜 По MAC в логах: не встречалось")
        return self.send_message("\n".join(lines))

    def alert_device_offline(self, ip: str, name: str = ""):
        text = f"⚠️ *Устройство оффлайн!* `{ip}`"
        if name:
            text += f" ({name})"
        return self.send_message(text)
