"""异步数据库引擎与会话（asyncpg）。轻量读接口走这里。"""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings

_CONNECT_ARGS = {
    # 每个连接设 statement_timeout，防止慢查询拖垮事件循环。
    "server_settings": {"statement_timeout": str(settings.db_statement_timeout_ms)},
    # 关闭 asyncpg 预处理语句缓存，以兼容 PgBouncer 事务级连接池。
    "statement_cache_size": 0,
}

engine = create_async_engine(
    settings.database_url,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    pool_pre_ping=True,
    pool_recycle=settings.db_pool_recycle,
    connect_args=_CONNECT_ARGS,
)

async_session_maker = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@asynccontextmanager
async def task_session() -> AsyncGenerator[AsyncSession, None]:
    """供每次任务都创建新事件循环的 Worker 使用。"""
    task_engine = create_async_engine(settings.database_url, poolclass=NullPool, connect_args=_CONNECT_ARGS)
    try:
        async with AsyncSession(task_engine, expire_on_commit=False) as session:
            yield session
    finally:
        await task_engine.dispose()


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖：产出一个异步会话。"""
    async with async_session_maker() as session:
        yield session
