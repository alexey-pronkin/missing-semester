"""Идиоматичный синглтон в Python: экземпляр на уровне модуля.

Модуль выполняется один раз при первом импорте и кешируется в sys.modules,
поэтому `from app_config import settings` везде возвращает один и тот же объект.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Settings:
    debug: bool = False
    db_url: str = "sqlite:///:memory:"
    features: set[str] = field(default_factory=set)


settings = Settings()
