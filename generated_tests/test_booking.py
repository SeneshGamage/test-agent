import pytest
from datetime import datetime, date as Date

import booking
from booking import Arena, BookingError, SlotFull, slots, _activity, _parse_day


@pytest.fixture
def arena():
    # Fixed "now" so that we can control past/future checks.
    fixed_now = lambda: datetime.fromisoformat("2025-01-01T09:00")
    return Arena(now=fixed_now)


def test_activity_lookup():
    assert _activity("Bowling") == {"units": 4, "kids_per_unit": 6, "minutes": 60}
    with pytest.raises(BookingError) as exc:
        _activity("Unknown")
    assert "unknown activity" in str(exc.value)


def test_parse_day_valid_and_invalid():
    # Valid ISO date string
    assert _parse_day("2025-12-31") == "2025-12-31"
    # Accepts Date objects
    d = Date(2025, 12, 31)
    assert _parse_day(d) == "2025-12-31"
    # Invalid format raises BookingError
    with pytest.raises(BookingError) as exc:
        _parse_day("31-12-2025")
    assert "date must look like" in str(exc.value)


def test_slots_generation():
    # Bowling: 60‑minute slots from 10:00 to 19:00 inclusive
    bowling_slots = slots("Bowling")
    assert bowling_slots[0] == "10:00"
    assert bowling_slots[-1] == "19:00"
    assert len(bowling_slots) == 10

    # Go‑karts: 20‑minute slots, expect 30 slots (10:00 … 19:40)
    gokarts_slots = slots("Go-karts")
    assert gokarts_slots[0] == "10:00"
    assert gokarts_slots[-1] == "19:40"
    assert len(gokarts_slots) == 30


def test_successful_booking_and_duplicate_name(arena):
    # First booking should be confirmed
    b = arena.book(
        activity="Bowling",
        day="2025-01-02",
        slot="10:00",
        name="Alice",
        kids=12,  # exactly 2 units
    )
    assert b["status"] == "confirmed"
    assert b["units"] == 2

    # Same slot, same activity, same name (case‑insensitive) is rejected
    with pytest.raises(BookingError) as exc:
        arena.book(
            activity="Bowling",
            day="2025-01-02",
            slot="10:00",
            name="  alice  ",
            kids=6,
        )
    assert "this name already has a booking" in str(exc.value)


def test_invalid_booking_inputs(arena):
    # Past time (use a past date with a valid slot)
    with pytest.raises(BookingError) as exc:
        arena.book(
            activity="Karaoke",
            day="2024-12-31",  # before the fixed now of 2025-01-01
            slot="10:00",
            name="Bob",
            kids=5,
        )
    assert "already passed" in str(exc.value)

    # Invalid slot for activity
    with pytest.raises(BookingError) as exc:
        arena.book(
            activity="Karaoke",
            day="2025-01-01",
            slot="10:30",  # Karaoke only allows 60‑min slots on the hour
            name="Bob",
            kids=5,
        )
    assert "not a valid start time" in str(exc.value)

    # Missing name after stripping
    with pytest.raises(BookingError) as exc:
        arena.book(
            activity="Karaoke",
            day="2025-01-01",
            slot="10:00",
            name="   ",
            kids=5,
        )
    assert "name is required" in str(exc.value)

    # Non‑numeric kids
    with pytest.raises(BookingError) as exc:
        arena.book(
            activity="Karaoke",
            day="2025-01-01",
            slot="10:00",
            name="Charlie",
            kids="many",
        )
    assert "party size must be a number" in str(exc.value)

    # Kids out of allowed range (Karaoke max = 1*10 = 10)
    with pytest.raises(BookingError) as exc:
        arena.book(
            activity="Karaoke",
            day="2025-01-01",
            slot="10:00",
            name="Charlie",
            kids=0,
        )
    assert "party size must be 1 to 10" in str(exc.value)

    with pytest.raises(BookingError) as exc:
        arena.book(
            activity="Karaoke",
            day="2025-01-01",
            slot="10:00",
            name="Charlie",
            kids=11,
        )
    assert "party size must be 1 to 10" in str(exc.value)


def test_waitlist_and_promotion(arena):
    # Fill the Bowling slot (4 units total)
    arena.book(
        activity="Bowling",
        day="2025-01-03",
        slot="11:00",
        name="Dave",
        kids=24,  # 4 units exactly
    )
    # Attempt another booking, ask to join waitlist
    wait = arena.book(
        activity="Bowling",
        day="2025-01-03",
        slot="11:00",
        name="Eve",
        kids=6,
        join_waitlist=True,
    )
    assert wait["status"] == "waitlist"
    assert wait["units"] == 1

    # Verify slot status shows 0 free units and 1 waiting
    status = arena.slot_status("Bowling", "2025-01-03")
    slot_entry = next(s for s in status if s[0] == "11:00")
    assert slot_entry[1] == 0  # free units
    assert slot_entry[2] == 1  # waiting count

    # Cancel the confirmed booking; Eve should be promoted
    confirmed = arena.bookings("Bowling", "2025-01-03")[0]
    promoted_ids = arena.cancel(confirmed["id"])
    assert promoted_ids == [wait["id"]]

    # After promotion, the waitlist entry should now be confirmed
    updated = arena._get(wait["id"])
    assert updated["status"] == "confirmed"
    # Free units should now be 3 (4 total - 1 unit used by Eve)
    slot_entry2 = next(s for s in arena.slot_status("Bowling", "2025-01-03") if s[0] == "11:00")
    assert slot_entry2[1] == 3
    assert slot_entry2[2] == 0


def test_cancel_waitlist_does_not_promote(arena):
    # Book a slot partially, then add a waitlist entry
    arena.book(
        activity="Go-karts",
        day="2025-01-04",
        slot="12:00",
        name="Frank",
        kids=4,  # needs 4 units (max units = 8)
    )
    wait = arena.book(
        activity="Go-karts",
        day="2025-01-04",
        slot="12:00",
        name="Grace",
        kids=8,
        join_waitlist=True,
    )
    # Cancel the waitlist entry; no promotion should happen
    promoted = arena.cancel(wait["id"])
    assert promoted == []
    # The original confirmed booking should remain unchanged
    confirmed = arena.bookings("Go-karts", "2025-01-04")[0]
    assert confirmed["status"] == "confirmed"


def test_cancel_errors(arena):
    # Cancel non‑existent id
    with pytest.raises(BookingError) as exc:
        arena.cancel(9999)
    assert "no such booking" in str(exc.value)

    # Cancel twice
    b = arena.book(
        activity="Karaoke",
        day="2025-01-05",
        slot="13:00",
        name="Heidi",
        kids=5,
    )
    arena.cancel(b["id"])
    with pytest.raises(BookingError) as exc:
        arena.cancel(b["id"])
    assert "already cancelled" in str(exc.value)


def test_bookings_ordering(arena):
    # Create several bookings with different slots and ids.
    # The third booking attempts the same slot as the first, so we join the waitlist.
    b1 = arena.book(
        activity="Karaoke",
        day="2025-01-06",
        slot="10:00",
        name="Ivy",
        kids=5,
    )
    b2 = arena.book(
        activity="Karaoke",
        day="2025-01-06",
        slot="11:00",
        name="Jack",
        kids=5,
    )
    b3 = arena.book(
        activity="Karaoke",
        day="2025-01-06",
        slot="10:00",
        name="Ken",
        kids=5,
        join_waitlist=True,
    )
    bookings = arena.bookings("Karaoke", "2025-01-06")
    # Should be ordered by slot then by insertion order (id)
    assert [b["id"] for b in bookings] == [b1["id"], b3["id"], b2["id"]]
