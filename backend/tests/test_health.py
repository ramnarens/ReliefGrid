from app.main import health_check


def test_health_check() -> None:
    data = health_check()
    assert data["status"] == "ok"
    assert data["service"] == "reliefgrid-backend"
