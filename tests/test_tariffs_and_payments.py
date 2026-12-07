from src.patterns import CreditResourceTariffStrategy


def test_credit_tariff_strategy_zero_and_positive_resources() -> None:
    strategy = CreditResourceTariffStrategy(car_rate=300.0, scenario_rate=50.0, sensor_rate=20.0)
    zero_res = strategy.calculate(daily_subscription=500.0, cars_count=0, scenarios_count=0, sensors_count=0)
    assert zero_res.total_daily_cost == 500.0

    with_res = strategy.calculate(daily_subscription=500.0, cars_count=2, scenarios_count=3, sensors_count=4)
    assert with_res.total_daily_cost == 1330.0


def test_payments_debt_and_404_error_format(client: object) -> None:
    users = client.get("/api/auth/users").json()
    user_id = users[0]["id"]

    debt_resp = client.post(
        f"/api/fleet/users/{user_id}/debt",
        json={"debt_amount": 1500.0, "block_user": True},
    )
    assert debt_resp.status_code == 200
    assert debt_resp.json()["debt_amount"] == 1500.0
    assert debt_resp.json()["is_blocked"] is True

    payment_resp = client.post(
        "/api/payments",
        json={"user_id": user_id, "amount": 1500.0, "provider": "acquiring_mock"},
    )
    assert payment_resp.status_code == 201
    payment_id = payment_resp.json()["id"]

    confirm_resp = client.post(f"/api/payments/{payment_id}/confirm")
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["status"] == "confirmed"

    user_after = client.get("/api/auth/users").json()[0]
    assert user_after["debt_amount"] == 0.0
    assert user_after["is_blocked"] is False

    missing_resp = client.get("/api/payments/999999")
    assert missing_resp.status_code == 404
    assert "detail" in missing_resp.json()
