# django_drf_ninja

Один файл без проекта (`settings.configure()`): как чистый Django, DRF и Django Ninja
реагируют на неверный Content-Type / битый JSON, плюс auth-класс Ninja с проверкой ролей.

```bash
uv run --no-project --with "django==5.2.*" --with djangorestframework --with django-ninja \
    --with pytest pytest -q
```

Проверено на Django 5.2 и 6.1, DRF 3.18, Ninja 1.8.
