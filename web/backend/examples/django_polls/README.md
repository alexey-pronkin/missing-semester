# django_polls

Приложение «Опросы» из официального туториала Django (части 1–7), доведённое до рабочего и проверенного состояния.
Django 5.2 LTS, SQLite по умолчанию, Postgres через docker-compose.

## Что показывает

| Где | Что |
|---|---|
| `polls/models.py` | `Question` и `Choice`, `ForeignKey` с `related_name`, `@admin.display` |
| `polls/migrations/` | начальная миграция (`makemigrations polls`) |
| `polls/views.py` | generic views `ListView` / `DetailView`, голосование через `F("votes") + 1` |
| `polls/templates/polls/` | список, форма голосования с `{% csrf_token %}`, результаты |
| `polls/admin.py` | `TabularInline` для вариантов, `list_display`, `list_filter`, поиск |
| `polls/tests.py` | модель, представления, голосование, админка: 19 тестов |
| `mysite/settings.py` | SQLite или Postgres по переменной `POSTGRES_HOST` |

Главное, что проверяют тесты:

- голос увеличивает счётчик и делает redirect на результаты (Post/Redirect/Get);
- голос — это один `UPDATE ... SET votes = votes + 1`: инкремент считает база, поэтому одновременные голоса не теряются;
- для сравнения: два `obj.votes += 1; obj.save()` по устаревшим копиям теряют один голос (lost update);
- неизвестный вопрос и вопрос с датой в будущем дают 404 и на детальной странице, и при голосовании;
- вопросы из будущего не попадают в список, в списке не больше пяти последних;
- голос без варианта или за вариант чужого вопроса возвращает форму с ошибкой и кодом 400, GET на `vote/` — 405.

> **Ловушка.** `choice.votes += 1; choice.save()` читает значение в Python и пишет его обратно.
> Между чтением и записью другой запрос может проголосовать, и его голос пропадёт.
> `F()` переносит вычисление в SQL. Если после `update()` нужно новое значение, его перечитывают: `refresh_from_db()`.

## Запуск

Тесты (SQLite в памяти, ничего ставить не нужно):

```bash
uv run --no-project --with "django==5.2.*" --with pytest --with pytest-django pytest -q
# или встроенным раннером Django
uv run --no-project --with "django==5.2.*" python manage.py test
```

Локально на SQLite:

```bash
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver   # http://localhost:8000/polls/ и /admin/
```

На Postgres:

```bash
docker compose up   # миграции применяются при старте, затем http://localhost:8000/polls/
```

Проверено: Django 5.2, Python 3.13, Postgres 17.

## Источники

- [Writing your first Django app](https://docs.djangoproject.com/en/5.2/intro/tutorial01/)
- [Avoiding race conditions using F()](https://docs.djangoproject.com/en/5.2/ref/models/expressions/#avoiding-race-conditions-using-f)
