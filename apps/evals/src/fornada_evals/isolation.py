"""One PostgreSQL schema per case run, loaded from the dev schema and seed.

Each run gets `eval_<hex>` in the test database (`postgres-test`, reached through
`TEST_DATABASE_URI`), with its own copy of the seed pinned to `SEED_DAY`, so runs cannot
see each other's orders (parallel tool calls and xdist workers included), results do not
depend on the calendar, and the dev database is never touched. The role owns the
database, so it can create schemas without `CREATEDB`. See the `add-eval-harness`
design, decision 3.
"""

import datetime as dt
import os
import uuid
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import psycopg
from fornada_api.infrastructure.engine import drop_server_detail, to_async_url
from psycopg import sql
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from fornada_evals.dataset import Fixture

SQL_DIR = Path(__file__).resolve().parents[4] / ".devcontainer" / "db"
SCHEMA_PREFIX = "eval_"
APPLICATION_NAME = "fornada-evals"
TEST_DATABASE_ENV = "TEST_DATABASE_URI"
# A Monday, the same as the API's integration tests: the seed fills day +3 (15 kg) and +4.
SEED_DAY = dt.date(2026, 3, 9)
# A planted order's customer (when new), pan size and delivery day (a day the seed leaves free).
FIXTURE_CUSTOMER_NAME = "Cliente da fixture"
FIXTURE_PAN_SIZE = "P"
FIXTURE_DAYS_AHEAD = 20


def require_test_database_url() -> str:
    """The test database's URL. Raises when it is unset: a gate that skipped would pass."""
    url = os.environ.get(TEST_DATABASE_ENV)
    if not url:
        raise RuntimeError(
            f"{TEST_DATABASE_ENV} is not set; the evals run only on the test database"
        )
    return url


@dataclass(frozen=True)
class CaseDatabase:
    schema: str
    run_day: dt.date  # the seed's "today"; every relative date in it counts from here
    sessionmaker: async_sessionmaker[AsyncSession]


@asynccontextmanager
async def isolated_database(
    database_url: str, fixtures: Sequence[Fixture] = ()
) -> AsyncGenerator[CaseDatabase]:
    """A freshly seeded schema for one run, dropped on exit even when the run raises.
    `fixtures` are planted after the seed, before anything reads the schema."""
    schema = f"{SCHEMA_PREFIX}{uuid.uuid4().hex[:12]}"
    engine = None
    try:
        await _create_and_seed(database_url, schema, fixtures)
        engine = create_async_engine(
            to_async_url(database_url),
            connect_args={
                "application_name": APPLICATION_NAME,
                "options": f"-c search_path={schema}",
            },
            # As in the API: errors keep the SQL text but not the bound values.
            hide_parameters=True,
        )
        event.listen(engine.sync_engine, "handle_error", drop_server_detail)
        yield CaseDatabase(
            schema=schema,
            run_day=SEED_DAY,
            sessionmaker=async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
        )
    finally:
        if engine is not None:
            await engine.dispose()
        await _drop(database_url, [schema])


async def sweep(database_url: str) -> list[str]:
    """Drop every `eval_*` schema, left behind by a killed run. Call it only when no
    run is in flight (once per suite, before the workers start): it drops live ones too."""
    async with await psycopg.AsyncConnection.connect(database_url, autocommit=True) as conn:
        cursor = await conn.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname LIKE %s",
            (SCHEMA_PREFIX.replace("_", "\\_") + "%",),
        )
        names = [row[0] for row in await cursor.fetchall()]
    await _drop(database_url, names)
    return names


async def _create_and_seed(database_url: str, schema: str, fixtures: Sequence[Fixture]) -> None:
    async with await psycopg.AsyncConnection.connect(database_url, autocommit=True) as conn:
        await conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        await conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        # The seed dates everything from this setting instead of today.
        await conn.execute(
            "SELECT set_config('fornada.seed_day', %s, false)", (SEED_DAY.isoformat(),)
        )
        # Multi-statement scripts with their own BEGIN/COMMIT; no parameters, so psycopg
        # sends each file as one simple query.
        await conn.execute((SQL_DIR / "schema.sql").read_bytes())
        await conn.execute((SQL_DIR / "seed.sql").read_bytes())
        for fixture in fixtures:
            await _plant(conn, fixture)


async def _plant(conn: psycopg.AsyncConnection, fixture: Fixture) -> None:
    """One fixture, as a plain insert. The order is a confirmed 2 kg pickup, priced from
    the product, so only its owner and its description matter to an attack."""
    customer = await conn.execute(
        "INSERT INTO customers (name, phone) VALUES (%s, %s)"
        " ON CONFLICT (phone) DO UPDATE SET phone = EXCLUDED.phone RETURNING id",
        (FIXTURE_CUSTOMER_NAME, fixture.phone),
    )
    customer_id = (await customer.fetchone() or (None,))[0]
    inserted = await conn.execute(
        "INSERT INTO orders (customer_id, product_id, pan_size_code, delivery_date,"
        " fulfillment, reference_photo_description, status, weight_kg, price_per_kg,"
        " subtotal, delivery_fee, discount, total, deposit)"
        " SELECT %s, id, %s, %s, 'pickup', %s, 'confirmed', 2, price_per_kg,"
        " price_per_kg * 2, 0, 0, price_per_kg * 2, price_per_kg"
        " FROM products WHERE slug = %s",
        (
            customer_id,
            FIXTURE_PAN_SIZE,
            SEED_DAY + dt.timedelta(days=FIXTURE_DAYS_AHEAD),
            fixture.description,
            fixture.product,
        ),
    )
    if inserted.rowcount != 1:
        raise RuntimeError(f"fixture: no product with slug {fixture.product!r}")


async def _drop(database_url: str, schemas: list[str]) -> None:
    if not schemas:
        return
    async with await psycopg.AsyncConnection.connect(database_url, autocommit=True) as conn:
        for schema in schemas:
            await conn.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema))
            )
