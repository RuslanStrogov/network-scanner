# Contributing

## Workflow

`feature/*` → PR → `master`. Не коммитьте напрямую в `master`.

```bash
git checkout -b feat/my-thing
# ... изменения ...
git push -u origin feat/my-thing
gh pr create --base master --head feat/my-thing
```

## Конвенции

- Conventional commits: `feat(scope): ...`, `fix(scope): ...`, `docs: ...`, `ci: ...`.
- Ветки: `feat/`, `fix/`, `docs/`, `ci/`, `chore/`.
- Никаких личных адресов, токенов и путей в коде и документации — только env (`.env.example`).

## Локальные проверки

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest
python -m pytest -q tests/
bash -n install.sh scanner.sh
```

## Требования к коду

- Python 3.10+, type hints приветствуются.
- Конфигурация — только через `config.py` / переменные окружения.
- Сканер и алерты не должны падать при отсутствии реестра устройств или Telegram-токена.
