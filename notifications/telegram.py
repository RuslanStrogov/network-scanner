"""Telegram notification module for network alerts."""
import os
import time
import logging
import requests
from typing import Optional, List

log = logging.getLogger("network-scanner.telegram")


class TelegramNotifier:
    def __init__(self, bot_token: str = "", chat_id: str = "", topic_id: Optional[str] = None,
                 retries: int = 3, backoff: float = 2.0):
        # токен можно не передавать — возьмём из окружения
        if not bot_token:
            bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.topic_id = topic_id or None
        self.retries = retries
        self.backoff = backoff
        self.base_url = f"https://api.telegram.org/bot{bot_token}"

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    # Telegram жёстко ограничивает одно сообщение 4096 символами.
    MAX_LEN = 4000

    @classmethod
    def _split_text(cls, text: str, limit: int = MAX_LEN) -> List[str]:
        """Режет длинный текст на части <= limit по строкам, не ломая `code`-обёртки."""
        if len(text) <= limit:
            return [text]
        chunks: List[str] = []
        cur: List[str] = []

        def flush():
            nonlocal cur
            if cur:
                chunk = "\n".join(cur)
                # балансируем непарные бэктики, чтобы Markdown не упал с 400
                if chunk.count("`") % 2:
                    chunk += "`"
                chunks.append(chunk)
                cur = []
                if chunk.count("`") % 2:  # открыли — продолжим в следующей части
                    cur.append("`")

        for line in text.split("\n"):
            while len(line) > limit:  # единичная строка длиннее лимита
                flush()
                chunks.append(line[:limit])
                line = line[limit:]
            if sum(len(x) + 1 for x in cur) + len(line) > limit:
                flush()
            cur.append(line)
        flush()
        return chunks

    def _send_raw(self, payload: dict) -> dict:
        last_err = None
        for attempt in range(1, self.retries + 1):
            try:
                resp = requests.post(f"{self.base_url}/sendMessage", json=payload, timeout=15)
                data = resp.json()
                if not data.get("ok"):
                    # 429 — подождать retry_after
                    if data.get("error_code") == 429:
                        wait = int(data.get("parameters", {}).get("retry_after", self.backoff))
                        time.sleep(wait)
                        last_err = data
                        continue
                    last_err = data
                    break
                return data
            except requests.RequestException as e:
                last_err = str(e)
                if attempt < self.retries:
                    time.sleep(self.backoff * attempt)
        log.error("Не доставлено в Telegram после %d попыток: %s", self.retries, last_err)
        return {"ok": False, "error": last_err}

    def send_message(self, text: str, parse_mode: str = "Markdown") -> dict:
        parts = self._split_text(text or "")
        result = {"ok": True, "parts": len(parts)}
        for idx, part in enumerate(parts, 1):
            payload: dict = {"chat_id": self.chat_id, "text": part, "parse_mode": parse_mode}
            if self.topic_id:
                payload["message_thread_id"] = self.topic_id
            if len(parts) > 1:
                payload["disable_web_page_preview"] = True
            r = self._send_raw(payload)
            if not r.get("ok"):
                return r
            result.update(r)
            if idx < len(parts):
                time.sleep(0.4)
        return result

    # ------------------------------------------------------------------ helpers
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

    # ------------------------------------------------------------------ events
    def alert_new_device(self, ip: str, hostname: Optional[str] = None,
                         mac: Optional[str] = None, vendor: Optional[str] = None,
                         device_type: Optional[str] = None, model: Optional[str] = None,
                         subnet: Optional[str] = None, subnet_label: Optional[str] = None,
                         last_seen: Optional[dict] = None, seen_count: int = 0,
                         known: bool = False, role: Optional[str] = None):
        """Алерт о новом устройстве: подсеть в заголовке, MAC, вендор, тип/модель, история по MAC."""
        title = f"🆕 *Новое устройство в сети {subnet_label}!*" if subnet_label \
            else "🆕 *Новое устройство в сети!*"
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

    def alert_event(self, ev: dict) -> dict:
        """Мгновенный алерт по событию (first_ever / foreign_persistent / critical_offline / burst)."""
        dev = ev.get("device") or {}
        kind = ev.get("kind", "")
        icon = {"first_ever": "🆕", "foreign_persistent": "🚨",
                "critical_offline": "⚠️", "burst": "🚨"}.get(kind, "ℹ️")
        lines = [f"{icon} *{ev.get('title', kind)}*"]

        if kind == "burst":
            lines.append(self._v(ev.get("detail", "")))
            return self.send_message("\n".join(lines))

        subnet_label = dev.get("subnet_label") or ""
        if subnet_label:
            lines.append(f"Сеть: {self._v(subnet_label)}")
        lines.append(f"IP: {self._v(ev.get('ip'))}")
        mac = dev.get("mac")
        lines.append(f"MAC: {self._v(mac)}" if mac else "MAC: `не определён (routed/L3)`")
        vendor = dev.get("vendor")
        if vendor:
            lines.append(f"Вендор: {self._v(vendor)}")
        dtype = dev.get("type")
        if dtype:
            lines.append(f"Тип: {self._v(dtype)}")
        hostname = dev.get("hostname")
        if hostname:
            lines.append(f"Hostname: {self._v(hostname)}")
        if ev.get("detail"):
            lines.append(f"ℹ️ {ev['detail']}")
        seen = dev.get("seen_count")
        if seen is not None:
            lines.append(f"📜 Появлений в логах: {self._v(seen)}")
        return self.send_message("\n".join(lines))

    # kind → как показать в суточной сводке (порядок = приоритет)
    DIGEST_GROUPS = [
        ("foreign_persistent", "🚨 чужое (вне реестра)"),
        ("first_ever",         "🆕 новые постоянные"),
        ("new_random",         "📱 новые рандом-телефоны"),
        ("identity_change",    "🔀 сменили IP"),
    ]

    def alert_digest(self, items: List[dict], since_ts: Optional[str] = None,
                     summary: Optional[dict] = None) -> dict:
        """Суточная сводка: обзор состояния сети + только ЗАМЕТНОЕ, сгруппированное.

        Тривиальные события (приход/уход «своих», устройства без идентичности)
        в сводку НЕ попадают — это и был шум. Каждый kind показывается одной
        строкой со списком IP, а не построчно.
        """
        summary = summary or {}
        # группируем события по kind → множество IP
        groups: dict = {}
        for it in items or []:
            k = it.get("kind")
            if k in ("resident_come", "resident_go", "no_identity", None):
                continue
            groups.setdefault(k, set()).add(str(it.get("ip") or ""))

        day = self._fmt_ts(summary.get("ts")) if summary.get("ts") else ""
        lines = ["🗞 *Сводка сети за сутки*" + (f" · {day}" if day else "")]

        if summary:
            online = summary.get("online", "?")
            known = summary.get("known", "?")
            unknown = summary.get("unknown", "?")
            lines.append(f"Онлайн: *{online}* · в реестре: {known} · вне реестра: {unknown}")
            crit = int(summary.get("critical_offline", 0) or 0)
            lines.append("Критичные: все на месте ✅" if crit == 0
                         else f"Критичные оффлайн: *{crit}* ⚠️")

        notable = [(k, label, groups[k]) for k, label in self.DIGEST_GROUPS if groups.get(k)]
        if notable:
            lines.append("")
            lines.append("*Заметное за сутки:*")
            for _k, label, ips in notable:
                ips = sorted(i for i in ips if i)
                shown = ", ".join(f"`{ip}`" for ip in ips[:8])
                more = f" +{len(ips) - 8}" if len(ips) > 8 else ""
                lines.append(f"• {label} ({len(ips)}): {shown}{more}")
        elif summary:
            lines.append("За сутки — без значимых изменений.")

        return self.send_message("\n".join(lines))

    def alert_device_offline(self, ip: str, name: str = ""):
        text = f"⚠️ *Устройство оффлайн!* `{ip}`"
        if name:
            text += f" ({name})"
        return self.send_message(text)
