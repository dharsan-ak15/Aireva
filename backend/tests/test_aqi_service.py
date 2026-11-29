from datetime import datetime, timedelta, timezone

import pytest

from models.aqi import AQICategoryEnum
from schemas.aqi import AQIDataSchema, HistoricalReading
from services import aqi_service


@pytest.mark.parametrize(
    ("parameter", "value", "valid"),
    [
        ("pm25", 0, True),
        ("pm25", 2000, True),
        ("pm25", 2000.1, False),
        ("pm10", -1, False),
        ("no2", 5000, True),
        ("no2", 5000.1, False),
    ],
)
def test_concentration_validation_applies_parameter_specific_limits(parameter, value, valid):
    assert aqi_service._validate_concentration(parameter, value) is valid


@pytest.mark.asyncio
async def test_location_fetch_rejects_untrusted_aqi_and_implausible_sensor_values(monkeypatch):
    old_timestamp = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()

    class FakeOpenAQClient:
        async def get_latest_measurements(self, location_id):
            assert location_id == 123
            return [
                {
                    "parameter": {"name": "pm25", "units": "µg/m³"},
                    "latest": {"value": 18, "datetime": old_timestamp},
                },
                {
                    "parameter": {"name": "pm10", "units": "µg/m³"},
                    "latest": {"value": 2500, "datetime": old_timestamp},
                },
                {
                    "parameter": {"name": "aqi", "units": "index"},
                    "latest": {"value": 72, "datetime": old_timestamp},
                },
            ]

    monkeypatch.setattr(aqi_service, "_client", FakeOpenAQClient())
    monkeypatch.setattr(aqi_service, "calculate_aqi", lambda readings: 30)
    monkeypatch.setattr(
        aqi_service, "classify_aqi", lambda value: AQICategoryEnum.GOOD
    )

    result = await aqi_service._fetch_for_location(
        {"id": 123, "country": {"code": "IN"}}
    )

    assert result is not None
    assert [reading.parameter for reading in result.readings] == ["pm25"]
    assert result.cpcb_aqi is None
    assert result.computed_aqi == 30
    assert result.computed_category is AQICategoryEnum.GOOD
    assert result.is_stale is True


@pytest.mark.asyncio
async def test_city_fetch_uses_open_meteo_fallback_and_caches_result(monkeypatch):
    result = AQIDataSchema(
        station_id="om:12.9,77.6",
        station_name="Bengaluru Regional Grid",
        city="Bengaluru",
        country="IN",
        computed_aqi=42,
    )
    cached = {}

    class FakeOpenAQClient:
        async def search_locations(self, **kwargs):
            return None

    async def open_meteo_fallback(city, country):
        assert (city, country) == ("Bengaluru", "IN")
        return result

    monkeypatch.setattr(aqi_service, "_client", FakeOpenAQClient())
    monkeypatch.setattr(aqi_service, "cache_get", lambda key: None)
    monkeypatch.setattr(
        aqi_service,
        "cache_set",
        lambda key, value: cached.update({key: value}),
    )
    monkeypatch.setattr(aqi_service, "_archive_snapshot", lambda data: None)
    monkeypatch.setattr(aqi_service, "_fetch_open_meteo_for_city", open_meteo_fallback)

    fetched = await aqi_service.fetch_aqi_for_city("Bengaluru")

    assert fetched is result
    assert cached["aqi:city:IN:bengaluru"] is result


@pytest.mark.asyncio
async def test_open_meteo_city_fetch_converts_co_and_rejects_implausible_values(
    monkeypatch,
):
    class FakeOpenMeteoClient:
        async def geocode_city(self, **kwargs):
            return {
                "latitude": 12.9,
                "longitude": 77.6,
                "name": "Bengaluru",
                "country_code": "IN",
            }

        async def get_current_air_quality(self, **kwargs):
            return {
                "current": {
                    "time": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
                    "pm2_5": 35,
                    "pm10": 80,
                    "carbon_monoxide": 1500,
                    "ozone": 5001,
                }
            }

    monkeypatch.setattr(aqi_service, "_meteo", FakeOpenMeteoClient())

    result = await aqi_service._fetch_open_meteo_for_city("Bengaluru")

    assert result is not None
    assert result.station_id == "om:12.9000,77.6000"
    assert result.data_provider == "Open-Meteo Air Quality (CAMS)"
    assert [(reading.parameter, reading.value, reading.unit) for reading in result.readings] == [
        ("pm25", 35, "µg/m³"),
        ("pm10", 80, "µg/m³"),
        ("co", 1.5, "mg/m³"),
    ]
    assert result.computed_aqi is not None


@pytest.mark.asyncio
async def test_open_meteo_history_filters_missing_and_implausible_readings(monkeypatch):
    class FakeOpenMeteoClient:
        async def get_hourly_history(self, **kwargs):
            assert kwargs == {"latitude": 12.9, "longitude": 77.6, "hours": 48}
            return {
                "hourly": {
                    "time": ["2026-01-01T00:00", "2026-01-01T01:00", "2026-01-01T02:00"],
                    "pm2_5": [10, None, 2500],
                }
            }

    monkeypatch.setattr(aqi_service, "_meteo", FakeOpenMeteoClient())

    readings = await aqi_service._fetch_open_meteo_history(
        "om:12.9,77.6",
        "pm25",
    )

    assert [(reading.value, reading.unit) for reading in readings] == [(10, "µg/m³")]


@pytest.mark.asyncio
async def test_historical_fetch_filters_bad_values_and_merges_archived_readings(monkeypatch):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    shared_time = now.isoformat()
    archived_time = (now - timedelta(hours=1)).isoformat()

    class FakeOpenAQClient:
        async def get_location_measurements(self, **kwargs):
            assert kwargs["location_id"] == 123
            return [
                {
                    "value": 12,
                    "period": {"datetimeTo": {"utc": shared_time}},
                    "unit": "µg/m³",
                },
                {
                    "value": 2501,
                    "period": {"datetimeTo": {"utc": shared_time}},
                    "unit": "µg/m³",
                },
                {"value": 10, "date": {"utc": "not-a-date"}},
            ]

    archived = [
        HistoricalReading(
            timestamp=datetime.fromisoformat(shared_time),
            parameter="pm25",
            value=8,
            unit="µg/m³",
        ),
        HistoricalReading(
            timestamp=datetime.fromisoformat(archived_time),
            parameter="pm25",
            value=6,
            unit="µg/m³",
        ),
    ]
    recorded = []
    monkeypatch.setattr(aqi_service, "_client", FakeOpenAQClient())
    monkeypatch.setattr(
        aqi_service,
        "record_readings",
        lambda station, readings: recorded.extend(readings),
    )
    monkeypatch.setattr(aqi_service, "get_archived_readings", lambda *args: archived)

    readings = await aqi_service.fetch_historical("123", "pm25", hours=24)

    assert [reading.value for reading in recorded] == [12]
    assert [reading.value for reading in readings] == [6, 12]
