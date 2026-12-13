"""Версионированный кэш общих данных, без HTTP и пользовательских сессий."""
import logging
from uuid import uuid4
from django.core.cache import cache
from django.db import connection, transaction
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)
CACHE_ERRORS = (RedisError, OSError)


def generation(namespace):
    # Внутри транзакции читаем БД: не публикуем незавершённые изменения в Redis.
    """Возвращает версию кэша; внутри транзакции или при отказе Redis отключает его."""
    if connection.in_atomic_block:
        return None
    try:
        return cache.get_or_set(f"data:v1:{namespace}:generation", lambda: uuid4().hex, timeout=None)
    except CACHE_ERRORS:
        logger.warning("Кэш данных недоступен; чтение из базы.")
        return None


def key_for(namespace, version, suffix):
    """Собирает ключ из раздела, версии данных и имени конкретной записи."""
    return f"data:v1:{namespace}:{version}:{suffix}"


def cached_value(namespace, version, suffix, loader, timeout):
    """Возвращает сохранённые данные или вызывает loader и кэширует результат на timeout секунд."""
    if version is None:
        return loader()
    key = key_for(namespace, version, suffix)
    try:
        value = cache.get(key)
    except CACHE_ERRORS:
        return loader()
    if value is not None:
        return value
    value = loader()
    try:
        cache.set(key, value, timeout=timeout)
    except CACHE_ERRORS:
        pass
    return value


def invalidate_after_commit(*namespaces, using=None):
    """Меняет версии указанных разделов только после успешного сохранения транзакции."""
    def invalidate():
        """Обновляет версии в Redis; его отказ не отменяет уже сохранённые данные БД."""
        try:
            cache.set_many({f"data:v1:{name}:generation": uuid4().hex for name in namespaces}, timeout=None)
        except CACHE_ERRORS:
            # Успешная запись БД не должна выглядеть ошибкой из-за отказа Redis.
            # Старые данные ограничены TTL; ошибка фиксируется без секретов.
            logger.warning("Не удалось обновить версию кэша данных; действует ограничение TTL.")
    transaction.on_commit(invalidate, using=using)
