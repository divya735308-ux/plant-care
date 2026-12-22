from datetime import date, datetime, timedelta
import requests

# Smart care presets for common plants (intervals in days + sunlight tips)
PLANT_GUIDES = {
    "Rose": {
        "watering_days": 2,
        "fertilizing_days": 14,
        "pruning_days": 30,
        "is_outdoor": True,
        "sunlight_tip": "Needs 5-6 hours of direct morning sunlight daily in well-drained soil.",
    },
    "Tulsi": {
        "watering_days": 2,
        "fertilizing_days": 21,
        "pruning_days": 14,
        "is_outdoor": True,
        "sunlight_tip": "Thrives in 4-6 hours of direct sunlight; pinch off flower buds to grow bushy.",
    },
    "Money Plant": {
        "watering_days": 5,
        "fertilizing_days": 30,
        "pruning_days": 45,
        "is_outdoor": False,
        "sunlight_tip": "Prefers bright indirect light; avoid harsh afternoon sunlight.",
    },
    "Aloe Vera": {
        "watering_days": 14,
        "fertilizing_days": 60,
        "pruning_days": 90,
        "is_outdoor": False,
        "sunlight_tip": "Loves a bright sunny windowsill; let the top soil dry out completely first.",
    },
    "Snake Plant": {
        "watering_days": 14,
        "fertilizing_days": 60,
        "pruning_days": 90,
        "is_outdoor": False,
        "sunlight_tip": "Grows well in low to bright indirect light; very drought tolerant.",
    },
    "Peace Lily": {
        "watering_days": 5,
        "fertilizing_days": 30,
        "pruning_days": 30,
        "is_outdoor": False,
        "sunlight_tip": "Prefers medium to low indirect light and slightly moist soil.",
    },
    "Monstera": {
        "watering_days": 7,
        "fertilizing_days": 30,
        "pruning_days": 45,
        "is_outdoor": False,
        "sunlight_tip": "Needs bright indirect light; wipe dust off leaves occasionally.",
    },
    "Succulent": {
        "watering_days": 12,
        "fertilizing_days": 60,
        "pruning_days": 90,
        "is_outdoor": False,
        "sunlight_tip": "Needs bright light for 4-6 hours; always let soil dry between waterings.",
    },
    "Tomato": {
        "watering_days": 2,
        "fertilizing_days": 14,
        "pruning_days": 14,
        "is_outdoor": True,
        "sunlight_tip": "Needs 6-8 hours of full sun; water at the soil base instead of leaves.",
    },
    "Mint": {
        "watering_days": 2,
        "fertilizing_days": 21,
        "pruning_days": 14,
        "is_outdoor": True,
        "sunlight_tip": "Enjoys morning sun with afternoon shade; keep soil lightly moist.",
    },
}

# Simple in-memory weather cache so reloads stay fast
_weather_cache = {}


def get_plant_guide(plant_type):
    # Find a matching plant guide ignoring letter case
    if not plant_type:
        return None

    clean_type = plant_type.strip().lower()
    for name, guide in PLANT_GUIDES.items():
        if name.lower() == clean_type or name.lower() in clean_type:
            return {"name": name, **guide}
    return None


def get_weather_for_city(city):
    # Look up today's forecast using the free Open-Meteo API (no API key needed)
    if not city or not city.strip():
        return {"ok": False, "message": "Enter your city to check rain alerts."}

    city_clean = city.strip()
    cache_key = (city_clean.lower(), date.today())
    cached = _weather_cache.get(cache_key)
    if cached and cached["expires_at"] > datetime.now():
        return cached["data"]

    try:
        # Step 1: Convert city name into latitude and longitude
        geo_resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city_clean, "count": 1, "language": "en", "format": "json"},
            timeout=4,
        )
        geo_resp.raise_for_status()
        geo_data = geo_resp.json()
        results = geo_data.get("results") or []
        if not results:
            return {"ok": False, "message": f"City '{city_clean}' not found on Open-Meteo."}

        place = results[0]
        lat = place["latitude"]
        lon = place["longitude"]
        resolved_city = place.get("name", city_clean)
        country = place.get("country", "")

        # Step 2: Fetch today's rain probability, precipitation, and max temperature
        wx_resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max",
                "timezone": "auto",
                "forecast_days": 1,
            },
            timeout=4,
        )
        wx_resp.raise_for_status()
        daily = wx_resp.json().get("daily", {})

        rain_mm = (daily.get("precipitation_sum") or [0])[0] or 0
        rain_chance = (daily.get("precipitation_probability_max") or [0])[0] or 0
        temp_max = (daily.get("temperature_2m_max") or [None])[0]

        rain_expected = rain_mm >= 2.0 or rain_chance >= 50
        label = f"{resolved_city}, {country}" if country else resolved_city

        if rain_expected:
            advice = (
                f"Rain is expected in {label} today ({rain_chance}% chance, {rain_mm} mm). "
                "You can skip watering outdoor plants!"
            )
        else:
            advice = (
                f"Low chance of rain in {label} today ({rain_chance}% chance, {rain_mm} mm). "
                "Water outdoor plants as scheduled."
            )

        data = {
            "ok": True,
            "city": label,
            "rain_expected": rain_expected,
            "rain_chance": rain_chance,
            "rain_mm": rain_mm,
            "temp_max": temp_max,
            "message": advice,
        }
        _weather_cache[cache_key] = {
            "data": data,
            "expires_at": datetime.now() + timedelta(minutes=30),
        }
        return data
    except requests.RequestException:
        return {
            "ok": False,
            "message": "Could not reach Open-Meteo weather service right now.",
        }


def get_rewards_summary(user, plant_count, log_count):
    # Compute user's level, progress bar %, growing virtual plant stage, and badges
    points = user.points or 0
    streak = user.streak_days or 0

    level = (points // 50) + 1
    level_progress = (points % 50) * 2
    points_to_next = 50 - (points % 50)

    if level == 1:
        level_name = "Seedling"
    elif level == 2:
        level_name = "Sprout"
    elif level == 3:
        level_name = "Budding Gardener"
    elif level == 4:
        level_name = "Green Thumb"
    else:
        level_name = "Master Botanist"

    # Virtual plant growth stage based on total points
    if points < 30:
        stage_key = "seed"
        stage_name = "Tiny Seed"
        stage_tip = "Complete tasks (+10 pts each) to help your seed sprout!"
    elif points < 80:
        stage_key = "sprout"
        stage_name = "Little Sprout"
        stage_tip = "Your seed sprouted! Reach 80 points to grow leafy stems."
    elif points < 150:
        stage_key = "young"
        stage_name = "Young Leafy Plant"
        stage_tip = "Looking healthy! Reach 150 points to see flower buds."
    elif points < 250:
        stage_key = "budding"
        stage_name = "Budding Plant"
        stage_tip = "Almost in full bloom! Reach 250 points for flowers."
    else:
        stage_key = "blooming"
        stage_name = "Full Bloom"
        stage_tip = "Your virtual plant is thriving in full bloom!"

    badges = [
        {
            "name": "First Care",
            "desc": "Complete 1 care task",
            "earned": log_count >= 1,
        },
        {
            "name": "Plant Parent",
            "desc": "Add 3 or more plants",
            "earned": plant_count >= 3,
        },
        {
            "name": "3-Day Streak",
            "desc": "Care 3 days in a row",
            "earned": streak >= 3,
        },
        {
            "name": "7-Day Streak",
            "desc": "Care 7 days in a row",
            "earned": streak >= 7,
        },
        {
            "name": "Green Thumb",
            "desc": "Earn 100+ points",
            "earned": points >= 100,
        },
    ]

    return {
        "points": points,
        "streak": streak,
        "level": level,
        "level_name": level_name,
        "level_progress": level_progress,
        "points_to_next": points_to_next,
        "stage_key": stage_key,
        "stage_name": stage_name,
        "stage_tip": stage_tip,
        "badges": badges,
    }


def diagnose_plant(symptoms, soil_state="unsure"):
    # Simple beginner-friendly if-else rules to match symptoms to likely causes and fixes
    results = []

    if "yellow_leaves" in symptoms:
        if soil_state == "wet":
            results.append(
                {
                    "symptom": "Yellow Leaves (with wet soil)",
                    "cause": "Overwatering or poor pot drainage is suffocating the roots.",
                    "fixes": [
                        "Stop watering until the top 2 inches of soil feel dry.",
                        "Make sure the pot has drainage holes and empty the saucer.",
                        "Trim any dark, mushy lower leaves.",
                    ],
                }
            )
        elif soil_state == "dry":
            results.append(
                {
                    "symptom": "Yellow Leaves (with dry soil)",
                    "cause": "Underwatering or nutrient deficiency (often low nitrogen).",
                    "fixes": [
                        "Water deeply until a little water drains out the bottom.",
                        "Feed with a balanced liquid fertilizer if not fertilized recently.",
                    ],
                }
            )
        else:
            results.append(
                {
                    "symptom": "Yellow Leaves",
                    "cause": "Most commonly overwatering, low light, or missing nutrients.",
                    "fixes": [
                        "Check the soil moisture with your finger before watering.",
                        "Move the plant closer to bright indirect light.",
                        "Apply mild fertilizer once every 3-4 weeks during growing season.",
                    ],
                }
            )

    if "brown_tips" in symptoms:
        results.append(
            {
                "symptom": "Brown / Crispy Leaf Tips",
                "cause": "Dry indoor air, underwatering, or salt/mineral buildup from tap water.",
                "fixes": [
                    "Water more evenly before the soil becomes bone dry.",
                    "Group plants together or mist lightly to raise humidity.",
                    "Flush the soil with filtered or rested water once a month.",
                ],
            }
        )

    if "drooping" in symptoms:
        if soil_state == "wet":
            results.append(
                {
                    "symptom": "Drooping Stems (with soggy soil)",
                    "cause": "Root rot from excess water preventing roots from taking up oxygen.",
                    "fixes": [
                        "Let the soil dry out and check roots for brown, mushy spots.",
                        "Repot into fresh, airy potting mix if the soil smells sour.",
                    ],
                }
            )
        else:
            results.append(
                {
                    "symptom": "Drooping / Wilting",
                    "cause": "Thirsty plant, sudden heat/draft stress, or root-bound pot.",
                    "fixes": [
                        "If soil is dry, give the plant a thorough watering right away.",
                        "Keep away from hot vents, AC drafts, or harsh midday heat.",
                        "Check if roots are circling the pot and upsize if needed.",
                    ],
                }
            )

    if "white_spots" in symptoms:
        results.append(
            {
                "symptom": "White Powdery Spots",
                "cause": "Powdery mildew fungus or mealybugs on the leaves.",
                "fixes": [
                    "Wipe leaves gently with a damp cloth or mild soap-water spray.",
                    "Improve air circulation around the plant and avoid wetting leaves at night.",
                ],
            }
        )

    if "curling_leaves" in symptoms:
        results.append(
            {
                "symptom": "Curling Leaves",
                "cause": "Heat stress, underwatering, or tiny sap-sucking pests under leaves.",
                "fixes": [
                    "Inspect the underside of curled leaves for aphids or spider mites.",
                    "Move out of intense heat and keep watering consistent.",
                ],
            }
        )

    if "leggy_growth" in symptoms:
        results.append(
            {
                "symptom": "Tall / Leggy Growth",
                "cause": "Not enough sunlight — the plant is stretching toward the light.",
                "fixes": [
                    "Move the plant to a brighter window or add a few hours of morning sun.",
                    "Rotate the pot weekly and pinch back overly long stems.",
                ],
            }
        )

    if "brown_mushy_base" in symptoms:
        results.append(
            {
                "symptom": "Mushy Stem Base",
                "cause": "Stem or root rot caused by standing water.",
                "fixes": [
                    "Remove affected stems immediately with clean scissors.",
                    "Repot healthy parts into fresh, well-draining soil and reduce watering.",
                ],
            }
        )

    if not results:
        results.append(
            {
                "symptom": "No Symptoms Selected",
                "cause": "Select at least one symptom above to get care suggestions.",
                "fixes": [
                    "Check leaf color, leaf tips, stem firmness, and soil moisture first.",
                ],
            }
        )

    return results
