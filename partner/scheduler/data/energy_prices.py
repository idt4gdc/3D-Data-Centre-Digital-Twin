from datetime import datetime, timedelta

import requests
import pandas as pd


def get_tariff_rates(region_code, period_from: datetime, period_to: datetime, product_code="AGILE-24-10-01"):
    """Half-hourly unit rates (p/kWh inc VAT) valid between period_from and period_to (UTC),
    sorted by start time. Octopus publishes the next day's Agile prices around 16:00 UK time, so
    slots after 23:00 UK time are missing until then. Without a period the API returns the
    newest rates, which don't line up with any particular horizon."""
    tariff_code = f"E-1R-{product_code}-{region_code}"
    url = f"https://api.octopus.energy/v1/products/{product_code}/electricity-tariffs/{tariff_code}/standard-unit-rates/"
    params = {
        "period_from": period_from.strftime("%Y-%m-%dT%H:%MZ"),
        "period_to": period_to.strftime("%Y-%m-%dT%H:%MZ"),
        "page_size": 1500,
    }
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    rates = [
        {
            "from": pd.to_datetime(entry["valid_from"]),
            "to": pd.to_datetime(entry["valid_to"]),
            "price_p_per_kwh": entry["value_inc_vat"]
        }
        for entry in data["results"]
    ]

    df = pd.DataFrame(rates, columns=["from", "to", "price_p_per_kwh"])

    return df.sort_values("from").reset_index(drop=True)
