"""Test doubles shared between test modules."""

# Units of each currency per 1 DKK, like the API returns for base DKK
CONVERSION_RATES = {
    "DKK": 1.0,
    "EUR": 0.134,
    "NOK": 1.55,
    "USD": 0.145,
    "GBP": 0.115,
    "SEK": 1.52,  # Returned by the API, but not used by ExchangeRates
}


class FakeResponse:
    """Stands in for the requests.Response returned by requests.get."""

    def __init__(self, json_data, http_error=None):
        self._json_data = json_data
        self._http_error = http_error

    def raise_for_status(self):
        if self._http_error is not None:
            raise self._http_error

    def json(self):
        return self._json_data
