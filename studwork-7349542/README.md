# Учебное расписание

Учебный прототип информационной системы составления недельного расписания. Серверная часть использует Django и PostgreSQL; ядро распределения занятий реализовано отдельно и покрыто автономными тестами.

## Возможности

- авторизация через Django Auth;
- справочники преподавателей, групп, дисциплин, аудиторий, временных интервалов и учебных планов;
- автоматическая генерация расписания с жесткими ограничениями;
- контроль конфликтов преподавателя, группы и аудитории;
- контроль вместимости и типа аудитории;
- ручной перенос занятия;
- фильтрация расписания по группе, преподавателю и аудитории;
- экспорт расписания в CSV;
- разграничение прав между учебной частью и читателями.

## Локальный запуск с Docker Compose

1. Скопировать `.env.example` в `.env` и заменить демонстрационные значения секретов.
2. Выполнить `docker compose up --build -d`.
3. Выполнить `docker compose exec web python manage.py seed`.
4. Создать учетную запись командой `docker compose exec web python manage.py createsuperuser` либо задать `DEMO_USERNAME` и `DEMO_PASSWORD` перед выполнением `seed`.
5. Открыть `http://localhost:8000/`.

## Проверки

```bash
python -m unittest -v test_solver
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py seed
python manage.py test schedule -v 2
python manage.py collectstatic --noinput
```

Workflow `.github/workflows/check.yml` выполняет эти проверки на Ubuntu с PostgreSQL 16 service container, затем импортирует WSGI-приложение и выполняет HTTP smoke test `/health/` через Gunicorn.

## Railway

Проект содержит `railway.json` и `Procfile`. Для развертывания нужны `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DJANGO_SECURE_COOKIES=1` и PostgreSQL `DATABASE_URL`. Для демонстрационного оператора можно задать `DEMO_USERNAME` и `DEMO_PASSWORD`; команда `seed` создаст пользователя и назначит группу `Учебная часть`.

## Ограничения прототипа

Модель хранит недельный шаблон (день недели и номер пары), а не календарные даты семестра. Учебный план задает количество пар в неделю. Публикация утвержденной версии, автоматический импорт, голосовое управление, ИИ и внешние интеграции в прототип не входят.
