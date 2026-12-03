import inspect
import os

from fastapi import Depends
from fastapi.params import Depends as DependsMarker

from app.audit.observer import AuditObserver
from app.delivery.repository import DeliveryRepository
from app.shared.cache import RedisCache
from app.shared.db import make_engine, make_session_factory
from app.shared.uow import UnitOfWork

_factory = None


def session_factory():
    global _factory
    if _factory is None:
        _factory = make_session_factory(make_engine())
    return _factory


def get_session():
    session = session_factory()()
    try:
        yield session
    finally:
        session.close()


def get_deliveries():
    session = session_factory()()
    try:
        yield DeliveryRepository(session)
    finally:
        session.close()


def get_uow() -> UnitOfWork:
    return UnitOfWork(session_factory(), get_observer())


def get_cache() -> RedisCache:
    import redis

    client = redis.Redis.from_url(
        os.environ.get("REDIS_URL", "redis://localhost:6380/0"),
        decode_responses=True,
    )
    return RedisCache(client)


def get_observer() -> AuditObserver:
    return AuditObserver()


def call(func, /, **given):
    """Resolve FastAPI Depends without starting a server."""
    kwargs = {}
    generators = []
    try:
        for name, parameter in inspect.signature(func).parameters.items():
            if name in given:
                kwargs[name] = given[name]
                continue
            default = parameter.default
            if isinstance(default, DependsMarker):
                value = default.dependency()
                if inspect.isgenerator(value):
                    kwargs[name] = next(value)
                    generators.append(value)
                else:
                    kwargs[name] = value
        return func(**kwargs)
    finally:
        for generator in reversed(generators):
            generator.close()
