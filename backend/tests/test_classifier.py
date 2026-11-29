import pytest

from decision_engine.classifier import calculate_aqi, calculate_sub_index, classify_aqi
from models.aqi import AQICategoryEnum


@pytest.mark.parametrize(
    ("parameter", "concentration", "expected"),
    [
        ("pm2.5", 30, 50),
        ("pm25", 60, 100),
        ("pm10", 50, 50),
        ("no2", 80, 100),
        ("co", 2.0, 100),
        ("o3", 1001, 500),
    ],
)
def test_calculate_sub_index_at_breakpoints_and_above_maximum(
    parameter, concentration, expected
):
    assert calculate_sub_index(parameter, concentration) == expected


@pytest.mark.parametrize(
    ("parameter", "concentration"),
    [
        ("pm25", None),
        ("pm25", -0.1),
        ("unknown", 25),
    ],
)
def test_calculate_sub_index_ignores_missing_negative_or_unsupported_values(
    parameter, concentration
):
    assert calculate_sub_index(parameter, concentration) is None


def test_calculate_aqi_uses_worst_supported_pollutant():
    assert calculate_aqi({"pm25": 30, "pm10": 150, "unknown": 100}) == 134


@pytest.mark.parametrize(
    ("value", "category"),
    [
        (None, AQICategoryEnum.UNKNOWN),
        (-1, AQICategoryEnum.UNKNOWN),
        (0, AQICategoryEnum.GOOD),
        (50, AQICategoryEnum.GOOD),
        (51, AQICategoryEnum.SATISFACTORY),
        (100, AQICategoryEnum.SATISFACTORY),
        (101, AQICategoryEnum.MODERATE),
        (200, AQICategoryEnum.MODERATE),
        (201, AQICategoryEnum.POOR),
        (300, AQICategoryEnum.POOR),
        (301, AQICategoryEnum.VERY_POOR),
        (400, AQICategoryEnum.VERY_POOR),
        (401, AQICategoryEnum.SEVERE),
    ],
)
def test_classify_aqi_respects_category_boundaries(value, category):
    assert classify_aqi(value) is category
