from rosex.services.rate_limits import format_retry_after


def test_format_retry_after() -> None:
    assert format_retry_after(30) == "30s"
    assert format_retry_after(90) == "1m 30s"
    assert format_retry_after(3660) == "1h 1m"
