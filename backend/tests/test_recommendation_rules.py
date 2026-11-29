from decision_engine.rules import generate_recommendations
from models.aqi import AQICategoryEnum
from models.user import BudgetEnum, UserProfile
from schemas.aqi import AQIDataSchema


def aqi_data(*, official=None, computed=None):
    return AQIDataSchema(
        station_id="station-1",
        station_name="Test station",
        city="Bengaluru",
        country="IN",
        cpcb_category=official,
        computed_category=computed,
    )


def recommendation_ids(profile, data=None):
    return {recommendation.id for recommendation in generate_recommendations(profile, data)}


def test_unknown_air_quality_returns_general_habits_without_severe_warnings():
    ids = recommendation_ids(UserProfile())

    assert "rec_ventilation_general" in ids
    assert "rec_night_dust" in ids
    assert "rec_windows_peak" not in ids
    assert "rec_children_indoors" not in ids


def test_severe_air_quality_generates_personalized_protection_actions():
    profile = UserProfile(
        has_young_children=True,
        has_children_school_schedule=True,
        age_category="senior",
        occupation_type="outdoor",
        commute_type="motorcycle",
        exercises_outdoors=True,
        has_air_purifier=True,
        cooking_fuel="biomass",
        has_exhaust_fan_kitchen=False,
        uses_incense=True,
    )

    ids = recommendation_ids(profile, aqi_data(computed=AQICategoryEnum.SEVERE))

    assert {
        "rec_children_indoors",
        "rec_school_commute",
        "rec_outdoor_worker_mask",
        "rec_commute_switch",
        "rec_exercise_indoors",
        "rec_sensitive_group",
        "rec_purifier_run",
        "rec_cooking_biomass",
        "rec_incense_coils",
        "rec_windows_peak",
    }.issubset(ids)


def test_verified_category_takes_precedence_over_computed_category():
    profile = UserProfile(has_young_children=True)

    ids = recommendation_ids(
        profile,
        aqi_data(
            official=AQICategoryEnum.GOOD,
            computed=AQICategoryEnum.SEVERE,
        ),
    )

    assert "rec_children_indoors" not in ids
    assert "rec_windows_peak" not in ids


def test_low_budget_does_not_trigger_air_purifier_purchase_recommendation():
    profile = UserProfile(budget=BudgetEnum.LOW, has_air_purifier=False)

    ids = recommendation_ids(profile, aqi_data(computed=AQICategoryEnum.SEVERE))

    assert "rec_consider_purifier" not in ids
