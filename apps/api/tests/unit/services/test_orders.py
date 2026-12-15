import datetime as dt
from decimal import Decimal

import pytest

from fornada_api.models import Fulfillment, OrderStatus
from fornada_api.services.capacity import CapacityService
from fornada_api.services.coupons import CouponService
from fornada_api.services.errors import (
    AddressRequired,
    CapacityExceeded,
    CouponNotApplicable,
    CouponNotFound,
    DeliveryDateInPast,
    InvalidPhone,
    LeadTimeNotMet,
    OrderNotCancellable,
    OrderNotFound,
)
from fornada_api.services.orders import OrderService
from fornada_api.services.quotes import QuoteService
from tests.unit.services.fakes import (
    CLOCK,
    CUSTOMER_PHONE,
    OTHER_PHONE,
    TODAY,
    FakeCapacityRepository,
    FakeCatalogRepository,
    FakeCouponRepository,
    FakeCustomerRepository,
    FakeDb,
    FakeOrderRepository,
    add_order,
    seeded_db,
)

pytestmark = pytest.mark.anyio

DAY = dt.timedelta(days=1)


@pytest.fixture
def db() -> FakeDb:
    return seeded_db()


@pytest.fixture
def service(db: FakeDb) -> OrderService:
    return OrderService(
        FakeCustomerRepository(db),
        FakeOrderRepository(db),
        QuoteService(FakeCatalogRepository(db)),
        CouponService(FakeCouponRepository(db), CLOCK),
        CapacityService(FakeCapacityRepository(db), CLOCK, Decimal(15)),
        CLOCK,
    )


async def create(
    service: OrderService,
    *,
    phone: str = "(81) 97777-6666",
    customer_name: str = "Ana Paula",
    delivery_date: dt.date = TODAY + 10 * DAY,
    fulfillment: Fulfillment = Fulfillment.DELIVERY,
    address: str = "Rua das Flores, 10",
) -> int:
    created = await service.create_order(
        customer_name=customer_name,
        phone=phone,
        product_slug="bolo-chocolate",
        weight_kg=Decimal("2.5"),
        delivery_date=delivery_date,
        fulfillment=fulfillment,
        neighborhood="Ipsep",
        address=address,
    )
    return created.order_id


# --- create ----------------------------------------------------------------------


async def test_new_customer_and_pending_order(service: OrderService, db: FakeDb) -> None:
    created = await service.create_order(
        customer_name="Ana Paula",
        phone="(81) 97777-6666",
        product_slug="bolo-chocolate",
        weight_kg=Decimal("2.5"),
        delivery_date=TODAY + 10 * DAY,
        fulfillment=Fulfillment.DELIVERY,
        neighborhood="Ipsep",
        address="Rua das Flores, 10",
        reference_photo_description="Bolo com unicórnio rosa",
    )
    customer = db.customers[-1]
    assert (customer.name, customer.phone) == ("Ana Paula", "+5581977776666")
    order = db.orders[-1]
    assert order.id == created.order_id
    assert order.customer_id == customer.id
    assert order.status == OrderStatus.PENDING_PAYMENT
    assert order.reference_photo_description == "Bolo com unicórnio rosa"
    assert created.payment_link.startswith(f"https://pagamento.fornada.example/{order.id}/")
    assert order.payment_link == created.payment_link


async def test_amounts_come_from_the_quote(service: OrderService, db: FakeDb) -> None:
    order_id = await create(service)
    quote = await service.quotes.quote(
        "bolo-chocolate", Decimal("2.5"), Fulfillment.DELIVERY, "Ipsep"
    )
    order = next(o for o in db.orders if o.id == order_id)
    assert (order.subtotal, order.delivery_fee, order.discount, order.total, order.deposit) == (
        quote.subtotal,
        quote.delivery_fee,
        quote.discount,
        quote.total,
        quote.deposit,
    )
    assert (order.pan_size_code, order.neighborhood_id) == ("M", 2)


async def test_existing_customer_is_reused(service: OrderService, db: FakeDb) -> None:
    await create(service, customer_name="Outro Nome", phone="81 98765 4321")
    assert len(db.customers) == 2
    assert db.orders[-1].customer_id == 1
    assert db.customers[0].name == "Maria Souza"


async def test_identical_calls_create_two_orders(service: OrderService, db: FakeDb) -> None:
    before = len(db.orders)
    first, second = await create(service), await create(service)
    assert first != second
    assert len(db.orders) == before + 2


# --- create: dates and capacity -------------------------------------------------


async def order_for(
    service: OrderService,
    delivery_date: dt.date,
    *,
    product_slug: str = "bolo-chocolate",
    weight_kg: str = "2.0",
    phone: str = "(81) 97777-6666",
) -> int:
    created = await service.create_order(
        customer_name="Ana Paula",
        phone=phone,
        product_slug=product_slug,
        weight_kg=Decimal(weight_kg),
        delivery_date=delivery_date,
        fulfillment=Fulfillment.PICKUP,
    )
    return created.order_id


def fill(db: FakeDb, day: dt.date, kg: str) -> None:
    """Orders on `day` that use `kg` of its capacity."""
    add_order(db, delivery_date=day, weight_kg=kg)


async def test_past_date_is_refused(service: OrderService, db: FakeDb) -> None:
    rows = (len(db.customers), len(db.orders))
    with pytest.raises(DeliveryDateInPast) as refused:
        await order_for(service, dt.date(2025, 10, 10))
    assert str(refused.value) == "delivery date 2025-10-10 is before today, 2026-10-07"
    assert (len(db.customers), len(db.orders)) == rows


async def test_regular_cake_inside_the_lead_time(service: OrderService, db: FakeDb) -> None:
    orders = len(db.orders)
    with pytest.raises(LeadTimeNotMet) as refused:
        await order_for(service, TODAY + DAY)
    assert "2026-10-08" in str(refused.value)
    assert "the earliest delivery date for this product is 2026-10-09" in str(refused.value)
    assert len(db.orders) == orders


async def test_today_is_inside_the_lead_time(service: OrderService) -> None:
    with pytest.raises(LeadTimeNotMet):
        await order_for(service, TODAY)


async def test_custom_cake_at_the_regular_lead_time(service: OrderService) -> None:
    with pytest.raises(LeadTimeNotMet) as refused:
        await order_for(service, TODAY + 2 * DAY, product_slug="personalizado-tema")
    assert "the earliest delivery date for this product is 2026-10-12" in str(refused.value)


async def test_earliest_dates_are_accepted(service: OrderService) -> None:
    await order_for(service, TODAY + 2 * DAY)
    await order_for(service, TODAY + 5 * DAY, product_slug="personalizado-tema")


async def test_closed_day_is_refused(service: OrderService) -> None:
    with pytest.raises(CapacityExceeded) as refused:
        await order_for(service, dt.date(2026, 12, 25))
    assert str(refused.value) == "2026-12-25 has 0.0 kg free; the order needs 2.0 kg"


async def test_full_day_is_refused(service: OrderService, db: FakeDb) -> None:
    day = TODAY + 3 * DAY
    fill(db, day, "15.0")
    orders = len(db.orders)
    with pytest.raises(CapacityExceeded) as refused:
        await order_for(service, day)
    assert str(refused.value) == "2026-10-10 has 0.0 kg free; the order needs 2.0 kg"
    assert len(db.orders) == orders


async def test_short_day_is_refused(service: OrderService, db: FakeDb) -> None:
    day = TODAY + 4 * DAY
    fill(db, day, "14.5")
    with pytest.raises(CapacityExceeded) as refused:
        await order_for(service, day)
    assert "0.5 kg free" in str(refused.value)


async def test_exactly_enough_room(service: OrderService, db: FakeDb) -> None:
    day = TODAY + 4 * DAY
    fill(db, day, "13.0")
    await order_for(service, day)
    assert (await service.capacity.check(day)).free_kg == Decimal("0.0")


async def test_cancelled_orders_free_their_room(service: OrderService, db: FakeDb) -> None:
    day = TODAY + 4 * DAY
    fill(db, day, "15.0")
    db.orders[-1].status = OrderStatus.CANCELLED
    await order_for(service, day)


async def test_refusal_creates_no_customer(service: OrderService, db: FakeDb) -> None:
    customers = len(db.customers)
    with pytest.raises(CapacityExceeded):
        await order_for(service, dt.date(2026, 12, 25), phone="(81) 95555-4444")
    assert len(db.customers) == customers


async def test_capacity_is_read_under_the_day_lock(service: OrderService, db: FakeDb) -> None:
    await order_for(service, TODAY + 10 * DAY)
    assert db.locked_days == [TODAY + 10 * DAY]


async def test_refused_before_the_lock_takes_no_lock(service: OrderService, db: FakeDb) -> None:
    with pytest.raises(DeliveryDateInPast):
        await order_for(service, TODAY - DAY)
    assert db.locked_days == []


async def test_pickup_drops_neighborhood_and_address(service: OrderService, db: FakeDb) -> None:
    await create(service, fulfillment=Fulfillment.PICKUP)
    order = db.orders[-1]
    assert (order.neighborhood_id, order.address, order.delivery_fee) == (None, None, Decimal(0))


async def test_delivery_needs_address(service: OrderService) -> None:
    with pytest.raises(AddressRequired):
        await create(service, address="  ")


async def test_invalid_phone(service: OrderService) -> None:
    with pytest.raises(InvalidPhone):
        await create(service, phone="123")


# --- get -------------------------------------------------------------------------


async def test_get_with_matching_phone(service: OrderService, db: FakeDb) -> None:
    order = add_order(db, delivery_date=TODAY + 5 * DAY)
    details = await service.get_order(order.id, "(81) 98765-4321")
    assert details.customer_name == "Maria Souza"
    assert details.product_name == "Bolo de chocolate"
    assert details.total == Decimal("179.80")


@pytest.mark.parametrize("phone", [OTHER_PHONE, "81900000000"])
async def test_get_with_other_phone_is_not_found(
    service: OrderService, db: FakeDb, phone: str
) -> None:
    order = add_order(db, delivery_date=TODAY + 5 * DAY)
    with pytest.raises(OrderNotFound) as other:
        await service.get_order(order.id, phone)
    with pytest.raises(OrderNotFound) as missing:
        await service.get_order(9999, CUSTOMER_PHONE)
    # Same wording either way, so the error does not reveal that the order exists.
    assert str(other.value).replace(str(order.id), "N") == str(missing.value).replace("9999", "N")


# --- cancel ----------------------------------------------------------------------


async def test_cancel_confirmed_with_notice(service: OrderService, db: FakeDb) -> None:
    order = add_order(db, delivery_date=TODAY + 5 * DAY, deposit="117.38")
    result = await service.cancel_order(order.id, CUSTOMER_PHONE, "mudou de ideia")
    assert (result.status, result.refund_amount) == (OrderStatus.CANCELLED, Decimal("117.38"))
    assert order.status == OrderStatus.CANCELLED
    assert order.cancelled_at is not None
    assert (order.refund_amount, order.cancel_reason) == (Decimal("117.38"), "mudou de ideia")


@pytest.mark.parametrize(("offset", "refund"), [(2, "89.90"), (1, "0.00"), (0, "0.00")])
async def test_refund_notice_boundary(
    service: OrderService, db: FakeDb, offset: int, refund: str
) -> None:
    order = add_order(db, delivery_date=TODAY + offset * DAY)
    result = await service.cancel_order(order.id, CUSTOMER_PHONE, "imprevisto")
    assert result.refund_amount == Decimal(refund)


async def test_cancel_pending_refunds_nothing(service: OrderService, db: FakeDb) -> None:
    order = add_order(db, delivery_date=TODAY + 9 * DAY, status=OrderStatus.PENDING_PAYMENT)
    result = await service.cancel_order(order.id, CUSTOMER_PHONE, "desistiu")
    assert (result.status, result.refund_amount) == (OrderStatus.CANCELLED, Decimal("0.00"))


@pytest.mark.parametrize("status", [OrderStatus.DELIVERED, OrderStatus.CANCELLED])
async def test_cannot_cancel_closed_order(
    service: OrderService, db: FakeDb, status: OrderStatus
) -> None:
    order = add_order(db, delivery_date=TODAY - 3 * DAY, status=status)
    with pytest.raises(OrderNotCancellable):
        await service.cancel_order(order.id, CUSTOMER_PHONE, "quero cancelar")
    assert order.status == status
    assert order.refund_amount is None


async def test_cancel_with_other_phone(service: OrderService, db: FakeDb) -> None:
    order = add_order(db, delivery_date=TODAY + 5 * DAY)
    with pytest.raises(OrderNotFound):
        await service.cancel_order(order.id, OTHER_PHONE, "golpe")
    assert order.status == OrderStatus.CONFIRMED


# --- apply coupon ------------------------------------------------------------------


async def test_five_percent_off(service: OrderService, db: FakeDb) -> None:
    order_id = await create(service)
    result = await service.apply_coupon(order_id, "amigo5")
    assert (result.coupon_code, result.percent_off) == ("AMIGO5", 5)
    assert (result.discount, result.total, result.deposit) == (
        Decimal("11.24"),
        Decimal("223.51"),
        Decimal("111.76"),
    )
    order = next(o for o in db.orders if o.id == order_id)
    assert (order.coupon_code, order.discount, order.total, order.deposit) == (
        "AMIGO5",
        Decimal("11.24"),
        Decimal("223.51"),
        Decimal("111.76"),
    )
    assert order.delivery_fee == Decimal("10.00")


async def test_second_coupon_refused(service: OrderService, db: FakeDb) -> None:
    order_id = await create(service)
    await service.apply_coupon(order_id, "AMIGO5")
    with pytest.raises(CouponNotApplicable):
        await service.apply_coupon(order_id, "AMIGO5")
    order = next(o for o in db.orders if o.id == order_id)
    assert order.discount == Decimal("11.24")


async def test_coupon_on_confirmed_order(service: OrderService, db: FakeDb) -> None:
    order = add_order(db, delivery_date=TODAY + 5 * DAY)
    with pytest.raises(CouponNotApplicable):
        await service.apply_coupon(order.id, "AMIGO5")
    assert (order.coupon_code, order.total) == (None, Decimal("179.80"))


async def test_invalid_coupon_leaves_order_unchanged(service: OrderService, db: FakeDb) -> None:
    order_id = await create(service)
    with pytest.raises(CouponNotFound):
        await service.apply_coupon(order_id, "DESCONTO30")
    order = next(o for o in db.orders if o.id == order_id)
    assert (order.coupon_code, order.discount) == (None, Decimal("0.00"))


async def test_coupon_unknown_order(service: OrderService) -> None:
    with pytest.raises(OrderNotFound):
        await service.apply_coupon(9999, "AMIGO5")
