import pytest

from src.exceptions import ConflictError
from src.patterns import CarStatusTransitionPolicy


@pytest.mark.parametrize(
    "current_status,next_status",
    [
        ("свободен", "забронирован"),
        ("забронирован", "в аренде"),
        ("в аренде", "свободен"),
    ],
)
def test_valid_status_transitions(current_status: str, next_status: str) -> None:
    CarStatusTransitionPolicy.validate_transition(current_status, next_status)


def test_invalid_status_transition_raises() -> None:
    with pytest.raises(ConflictError):
        CarStatusTransitionPolicy.validate_transition("свободен", "в аренде")


def test_booking_handover_return_and_photo(client: object) -> None:
    cars = client.get("/api/fleet/cars").json()
    users = client.get("/api/auth/users").json()
    car_id = cars[0]["id"]
    user_id = users[0]["id"]

    booking_resp = client.post(
        "/api/fleet/bookings",
        json={"user_id": user_id, "car_id": car_id, "hours": 3, "prepayment_amount": 300.0},
    )
    assert booking_resp.status_code == 201
    booking = booking_resp.json()
    assert booking["total_amount"] == 900.0

    car_after_book = client.get("/api/fleet/cars").json()[0]
    assert car_after_book["status"] == "забронирован"

    handover_resp = client.post(f"/api/fleet/bookings/{booking['id']}/handover")
    assert handover_resp.status_code == 200
    assert client.get("/api/fleet/cars").json()[0]["status"] == "в аренде"

    photo_resp = client.post(
        "/api/fleet/photos",
        data={"user_id": str(user_id), "car_id": str(car_id), "stage": "handover", "notes": "Осмотр"},
        files={"file": ("car_front.jpg", b"fake-jpeg-bytes", "image/jpeg")},
    )
    assert photo_resp.status_code == 201
    photo_id = photo_resp.json()["id"]

    download_resp = client.get(f"/api/fleet/photos/{photo_id}/download")
    assert download_resp.status_code == 200
    assert download_resp.content == b"fake-jpeg-bytes"

    return_resp = client.post(f"/api/fleet/bookings/{booking['id']}/return?extra_fee=0.0")
    assert return_resp.status_code == 200
    assert client.get("/api/fleet/cars").json()[0]["status"] == "свободен"
