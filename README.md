<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=6,5,4,3,2&height=160&section=header&text=Network%20Scanner&fontSize=38&fontColor=fff&animation=twinkling&fontAlignY=30&desc=Network%20Scanner%20%E2%80%94%20Network%20Monitoring&descAlignY=55&descSize=14" />

<p>
  <a href="https://github.com/your-account"><img src="https://img.shields.io/github/followers/your-account?style=social" alt="Followers"/></a>
  <a href="https://t.me/brombombom"><img src="https://img.shields.io/badge/Telegram-%40brombombom-26A5E4?style=flat-square&logo=telegram&logoColor=white" alt="Telegram"/></a>
</p>

<p>
  <img src="https://img.shields.io/badge/%F0%9F%87%B7%F0%9F%87%BA%20%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-8B5CF6?style=flat-square" alt="Русский"/>
  <a href="README.en.md"><img src="https://img.shields.io/badge/%F0%9F%87%AC%F0%9F%87%A7%20English-0d1117?style=flat-square" alt="English"/></a>
</p>

</div>

---

##  О проекте

**Network Scanner** — система мониторинга сети **network-scanner**. Автоматическое сканирование `nmap`, обнаружение/исчезновение устройств, алерты в Telegram.

Сканирует `203.0.113.0/24` каждый час. Обнаруживает устройства по MAC. При изменениях уведомляет группу network-scanner.

##  Возможности

- **Сканирование** каждые 60 минут через `nmap -sn`
- **Дифф** сравнение с прошлым сканом
- **Алерты** в Telegram при изменениях в сети
- **Архив** все сканы хранятся в `network-map/network-scans/`

##  Стек

<p>
  <img src="https://img.shields.io/badge/Nmap-00B894?style=for-the-badge" alt="Nmap"/>
  <img src="https://img.shields.io/badge/Linux-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux"/>
  <img src="https://img.shields.io/badge/Bash-4EAA25?style=for-the-badge&logo=gnu-bash&logoColor=white" alt="Bash"/>
  <img src="https://img.shields.io/badge/Telegram-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram"/>
</p>

##  Установка

```bash
git clone git@github.com:your-account/network-scanner.git
cd network-scanner
chmod +x scanner.sh
# Добавить в cron: 0 * * * * /path/to/scanner.sh >> logs/cron.log 2>&1
```

---

<div align="center">
  <sub> Part of [network-scanner](https://github.com/your-account/network-map) infrastructure</sub>
</div>
