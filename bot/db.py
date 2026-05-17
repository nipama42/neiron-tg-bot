import asyncpg
from .config import settings

_pool: asyncpg.Pool | None = None


async def create_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            settings.database_url,
            min_size=settings.pg_pool_min,
            max_size=settings.pg_pool_max,
        )
    return _pool


async def get_pool() -> asyncpg.Pool:
    if _pool is None:
        return await create_pool()
    return _pool


async def ping() -> None:
    pool = await get_pool()
    await pool.fetchval("SELECT 1")


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
