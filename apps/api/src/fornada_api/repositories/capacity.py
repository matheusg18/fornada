import datetime as dt
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from fornada_api.models import CapacityOverride, Order, OrderStatus

# First key of the two-key advisory lock, so a day's lock cannot collide with
# another use of advisory locks in the same database. ASCII "FORN".
CAPACITY_LOCK_CLASS = 0x464F524E


class CapacityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_override(self, day: dt.date) -> CapacityOverride | None:
        return await self.session.get(CapacityOverride, day)

    async def lock_day(self, day: dt.date) -> None:
        # Released by PostgreSQL on commit or rollback. Only orders for the
        # same day wait for each other.
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(CAST(:class AS integer), CAST(:day AS integer))"),
            {"class": CAPACITY_LOCK_CLASS, "day": day.toordinal()},
        )

    async def used_kg(self, day: dt.date) -> Decimal:
        used = await self.session.scalar(
            select(func.coalesce(func.sum(Order.weight_kg), 0)).where(
                Order.delivery_date == day, Order.status != OrderStatus.CANCELLED
            )
        )
        return Decimal(used or 0)
