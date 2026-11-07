# План: умный алертинг сети (v0.3+)

> Статус: **реализовано в v0.3** (§1–§9, §10 фаза v0.3) · автор: network-scanner · дата: 2026-11-07
> Реализация: `scanner/identity.py`, `scanner/alerting.py`, `sync.py`, `storage/sqlite_storage.py`,
> `notifications/telegram.py`, `tests/test_alerting.py`. Отложено (нужны доступы к роутерам): §5/§10 — `удалённый сегмент` и L3-хосты.
> Цель: убрать шум («тип неизвестен», «MAC не определён», спам о каждом устройстве),
> сделать так, чтобы алерты приходили только тогда, когда есть реальный сигнал,
> и чтобы было видно: житель пришёл/ушёл, или в сети появился чужой.

---

## 1. Почему сейчас инфа плохая (диагностика)

Текущие алерты вида «тип неизвестен / MAC: не определён (routed/L3) / Hostname: —» — это не баг
одного поля, а следствие того, как устроен скан. Разбор по пунктам:

1. **Скан только `nmap -sn`.** MAC в выводе `nmap` печатается **только** когда хост ответил на ARP,
   т.е. когда сканер с ним в одном L2-сегменте. Для всего, что за роутером (подсеть `удалённый сегмент` = удалённый сегмент,
   аплинк провайдера; любой routed-хост), ARP недостижим → MAC нет → производитель не резолвится.
   Отсюда «`не определён (routed/L3)`».

2. **Флаг `-n` отключает DNS.** `scanner/core.py::_nmap_sn` вызывает `nmap -sn -n`, поэтому
   обратный DNS не делается → `Hostname` почти всегда пустой → в алерте «Hostname: —».

3. **Тип угадывается по hostname/vendor.** `sync.py::guess_type()` смотрит только на hostname и вендора.
   Нет MAC → нет вендора; нет hostname → нет типа. Итог — «тип неизвестен» на любом новом устройстве
   вне реестра.

4. **Реестр обогащает только известные устройства.** `core.py::_enrich()` тянет type/model/role
   **только если устройство уже в `network-map/registry/devices.yaml`**. Новое устройство → пусто.

5. **MAC-резолв ненадёжен даже в своей подсети.** В живом окружении `ip neigh` показывает почти все
   записи `INCOMPLETE`, а `nmap` не печатает MAC даже для `IP-адрес`, который по ARP резолвится
   (`14:10:9f:d1:5a:bd`). Причина: хост находится по ICMP-echo, и nmap помечает его up раньше ARP.
   Плюс **IP-адреса плавают**: `IP-адрес` = MAC устройства из реестра `IP-адрес`; `IP-адрес` = MAC RGB-ленты `IP-адрес`.
   Значит ИП — не идентификатор, а DHCP-лейбл.

6. **Сеть/доставка.** В `logs/cron.log` есть трейсбеки `api.telegram.org ... Network is unreachable`
   (рвётся аплинк/туннель). Это тоже «инфа перестала приходить» — надо ретраить и логировать.

**Вывод:** IP-центричная модель и одноразовый `nmap -sn` дают бедные данные. Нужна
**fingerprint-модель идентичности** + несколько источников данных (ARP, reverse DNS, DHCP-лизы роутера).

---

## 2. Принципы алертинга

1. **IP — не личность.** Личность = стабильный `device_id` (fingerprint). IP меняется по DHCP.
2. **Тишина — норма.** Нет данных / нет изменений → ничего не шлём, но всегда пишем в БД.
3. **Мгновенно — только важное.** Реально новое, чужое, критичное offline.
4. **Остальное — дайджест.** Обычные устройства и рутинные изменения копим и шлём одной сводкой.
5. **Один сигнал — одно сообщение.** Дедуп + cooldown, без «тройных тапов».

---

## 3. Модель идентичности (device fingerprint)

Ввести `device_id` — стабильный ключ устройства, устойчивый к смене IP:

| Приоритет | Источник | Когда доступен |
|:--:|----------|----------------|
| 1 | **MAC** (нормализованный, `AA:BB:...`) | L2-сегмент, ARP резолвится |
| 2 | **DHCP-client-id / hostname из DHCP-лиз роутера** | если есть доступ к роутеру (OpenWrt ubus / `dhcp.leases`) |
| 3 | **Композитный:** `subnet + vendor + hostname + набор портов` | routed/L3, когда MAC недостижим |

Правила:
- Строим `fingerprint = sha1(primary_key)` и храним в SQLite (`devices.fingerprint`).
- Если у двух наблюдений совпал MAC, но разный IP → **это один девайс** (смена IP), не «новое устройство».
- Если MAC **локально-администрируемый** (рандомизация ОС, 2-й бит первого октета) → помечаем
  `mac_random=true`; такой девайс не считается «новым» при смене MAC, но и не мёржится по MAC.

**Фикс источников данных (без этого fingerprint не наполнится):**
- для L2-подсетей — `nmap -sn -PR` (только ARP-ping) и **добор MAC из `ip neigh` / `/proc/net/arp`
  после скана** (ARP-кэш уже наполнен ответившими хостами);
- включить reverse DNS: убрать `-n` (или использовать `--system-dns`) → появятся hostname;
- mDNS/NBNS-проба (`nmap --script broadcast-avahi`, `nbstat`) для бытовых устройств;
- доступ к роутеру (DHCP-лизы + ARP самого роутера) — это уже пункт «агенты» roadmap, но именно он
  закрывает `удалённый сегмент` (удалённый сегмент), где MAC принципиально не виден из домашней подсети.

---

## 4. Классификация событий и маршрутизация

Каждый проход `sync.py` порождает события. Каждому событию присваивается класс и канал:

| # | Событие | Условие | Канал |
|:--:|---------|---------|:------|
| 1 | **First-ever** | `fingerprint` не встречался НИКОГДА | 🔴 instant |
| 2 | **Foreign-persistent** | вне реестра, встречен ≥ N раз (default 3), не рандом-MAC | 🔴 instant (безопасность) |
| 3 | **Critical offline** | устройство из `critical_devices` пропало | 🔴 instant |
| 4 | **Resident come/go** | девайс «своего» дома вошёл/вышел в обычное окно | 🟢 digest |
| 5 | **Identity change** | тот же fingerprint, сменил IP/hostname | 🟢 digest |
| 6 | **New open port** | у известного девайса появился порт | 🟢 digest |
| 7 | **No-identity** | нет MAC, нет hostname, нет вендора | ⚪ **silent** (только запись) |
| 8 | **Nothing changed** | дифф пуст | ⚪ **silent** |

- `instant` → отдельное сообщение сразу.
- `digest` → копим в окне (`digest_interval_minutes`), отправляем одну сводку, **только если в ней
  что-то есть**. Пустая сводка не отправляется.
- `silent` → пишем в БД/лог, в Telegram не шлём. Это ровно ответ на «а то шумишь, но делай записи».

---

## 5. Сценарии, которые нужно различать

### 5.1 Житель пришёл / ушёл
- В реестре у устройства появляется поле `household` (напр. `flat32`, `home`, `shared`).
- Из истории (`observations`) вычисляем **сессии присутствия** и **базовое расписание** (в какие
  часы девайс обычно онлайн).
- Вход/выход **внутри обычного окна** → тихий `digest` («flat32: телефон онлайн»).
- Вход/выход **вне окна** или новый девайс у этого household → помечаем как аномалию (digest/instant).

### 5.2 Wi-Fi скомпрометирован → чужое устройство
- **First-ever девайс с постоянным (не рандомным) MAC**, которого нет в реестре → 🔴 instant:
  «Похоже на чужое устройство в сети».
- **Foreign-persistent**: неизвестный девайс держится ≥ N сканов → эскалация в instant.
- **Всплеск новичков**: ≥ K новых fingerprint за окно → «возможно, компрометация / левый сосед».
- **Миграция между подсетями**: девайс, бывший в `локальный сегмент`, появился в `удалённый сегмент` (или наоборот) → флаг.
- В сообщение кладём: MAC, вендор (OUI), время первого появления, число появлений, тип MAC
  (глобальный/рандом), и **диф из реестра** (есть/нет).

---

## 6. Изменения в схеме БД (SQLite)

```sql
ALTER TABLE devices ADD COLUMN fingerprint TEXT;   -- стабильный id
ALTER TABLE devices ADD COLUMN mac_random INTEGER; -- 1 = локально-администрируемый
ALTER TABLE devices ADD COLUMN household TEXT;     -- flat32 / home / shared
ALTER TABLE devices ADD COLUMN first_seen_ip TEXT; -- первый IP (история миграций)
ALTER TABLE observations ADD COLUMN fingerprint TEXT;

CREATE TABLE IF NOT EXISTS alerts (          -- дедуп/cooldown
    fingerprint TEXT PRIMARY KEY,
    last_alert_ts TEXT,
    last_kind    TEXT,
    count        INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS presence (        -- сессии присутствия
    fingerprint TEXT,
    start_ts TEXT,
    end_ts   TEXT,
    subnet   TEXT
);

CREATE TABLE IF NOT EXISTS digest_buffer (   -- накопление для дайджеста
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, kind TEXT, fingerprint TEXT, detail TEXT, sent INTEGER DEFAULT 0
);
```

Новые методы `SqliteStorage`: `fingerprint_history()`, `count_foreign()`,
`presence_sessions()`, `last_alert()`, `set_alert()`, `buffer_digest()`, `flush_digest()`.

---

## 7. Конфиг (config.yaml)

```yaml
notifications:
  mode: hybrid                 # instant | digest | hybrid   (дефолт: hybrid)
  digest_interval_minutes: 60  # окно сводки
  instant_on: [first_ever, foreign_persistent, critical_offline]
  min_seen_for_foreign_alert: 3
  alert_cooldown_minutes: 180  # не повторять про один fingerprint чаще
  quiet_unknown: true          # молчать по классу «no-identity»
  quiet_hours: "23:00-08:00"   # instant-алерты придерживаем до утра (кроме critical)
  burst_threshold: 5           # K новичков за окно → «возможна компрометация»

scanner:
  reverse_dns: true            # убрать -n, тянуть hostname
  arp_fill: true               # добор MAC из ip neigh / /proc/net/arp
  probe_scripts: ["nbstat"]    # + broadcast-avahi по желанию

identity:
  use_mac: true
  use_dhcp_leases: false       # включится с агентом на роутере (v0.4)
```

---

## 8. Псевдокод (sync.py, этап маршрутизации)

```python
events = classify(prev, curr, db, cfg)      # список Event(kind, fp, urgency, detail)
for ev in events:
    if ev.kind == "no-identity":            # class 7
        db.buffer_digest(ev, sent=1)        # записали — и забыли
        continue
    if ev.urgency == "instant" and not in_quiet_hours(ev):
        if not in_cooldown(db, ev.fp, cfg):
            notifier.send(ev.render())
            db.set_alert(ev.fp, ev.kind)
    else:
        db.buffer_digest(ev)

if digest_due(db, cfg):
    items = db.flush_digest()
    if items:                                # пустую сводку НЕ шлём
        notifier.send(digest.render(items))
```

---

## 9. Немедленные фиксы (можно внедрить раньше плана)

Эти правки дёшевы и сразу повышают качество данных — предлагаю сделать в v0.3.0 вместе с планом:

1. `scanner/core.py`: `-PR` для L2-подсетей + добор MAC из `ip neigh`/`/proc/net/arp` после скана.
2. Убрать `-n` (или `--system-dns`) → hostname в алертах.
3. `sync.py`: пропускать класс `no-identity` — не шуметь, только писать.
4. `notifications/telegram.py`: ретраи с backoff на сетевые ошибки; лог факта недоставки.
5. В алерте явно писать «**N-е появление**» и «**в реестре: да/нет**».

---

## 10. Фазы

| Фаза | Содержание | Результат |
|:----:|-----------|-----------|
| v0.3 | fingerprint + БД-схема + классификация + digest + немедленные фиксы §9 | шум убран, «чужое» видно |
| v0.3.1 | baseline присутствия + household + come/go | «житель пришёл/ушёл» |
| v0.4 | агент на роутере (DHCP-лизы, ARP, ubus) | MAC/имена для `удалённый сегмент` и L3 |
| v0.5 | WebSocket live + граф топологии | живой дашборд |

---

## 11. Критерии готовности (Definition of Done)

- [ ] Алерт «новое устройство» приходит **только** при never-seen fingerprint (не при смене IP).
- [ ] Устройства без единого признака идентичности **не** генерят сообщений (но пишутся в БД).
- [ ] Обычные изменения приходят **одной сводкой** раз в час, а не поштучно.
- [ ] Появившийся чужой девайс с постоянным MAC → **мгновенный** алерт с MAC/вендором/счётчиком.
- [ ] У `удалённый сегмент` (удалённый сегмент) и routed-хостов MAC резолвится (через роутер) **или** явно помечен как L3-shadow.
- [ ] Недоставка в Telegram не «съедает» алерт молча — есть ретрай и запись в лог.
```
