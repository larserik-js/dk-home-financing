"""Fixtures available to every test module without importing them."""

import pytest

from fakes import CONVERSION_RATES, FakeResponse
from personal_economy import exchange_rates


@pytest.fixture
def fake_get(monkeypatch):
    """Replace requests.get and record every call made to it."""
    calls = []

    def _install(response=None, exception=None):
        def get(url, timeout):
            calls.append({"url": url, "timeout": timeout})
            if exception is not None:
                raise exception
            return response

        monkeypatch.setattr(exchange_rates.requests, "get", get)
        return calls

    return _install


@pytest.fixture
def ex_rates(fake_get):
    """Real ExchangeRates, backed by fixed rates instead of the API."""
    fake_get(FakeResponse({"conversion_rates": CONVERSION_RATES}))
    return exchange_rates.ExchangeRates("test-key")
