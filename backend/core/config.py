"""Settings and the trade -> Overture category map."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"
LEADS_CSV = DATA_DIR / "leads.csv"
SEEN_CSV = DATA_DIR / "seen.csv"
HISTORY_CSV = DATA_DIR / "search_history.csv"

OVERTURE_RELEASE = os.getenv("OVERTURE_RELEASE", "2026-12-16.0")
OVERTURE_PLACES = (
    f"s3://overturemaps-us-west-2/release/{OVERTURE_RELEASE}/theme=places/type=place/*"
)
MIN_CONFIDENCE = float(os.getenv("MIN_CONFIDENCE", "0.6"))

PHONE_PROVIDER = os.getenv("PHONE_PROVIDER", "serper").lower()  # serper | google | none
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "")

USE_TWILIO = os.getenv("USE_TWILIO", "false").lower() == "true"
TWILIO_SID = os.getenv("TWILIO_SID", "")
TWILIO_TOKEN = os.getenv("TWILIO_TOKEN", "")

# Address(es) of a separately deployed frontend allowed to call this API (CORS),
# e.g. https://blackshoe.vercel.app — comma-separate several. Empty = same origin only.
FRONTEND_URLS = [u.strip().rstrip("/") for u in os.getenv("FRONTEND_URL", "").split(",") if u.strip()]

HTTP_TIMEOUT = 6.0
USER_AGENT = "lead-finder-demo/0.1"

# Trades offered in the UI, grouped the way Black Shoe Digital describes its market.
# Each trade: (Overture `taxonomy.primary` values to search,
#              words expected in the Google Maps category of a real business of
#              that trade, e.g. "Roofing contractor"; a listing matching none of
#              them is dropped as the wrong trade).
# Category names checked against the 2026-12-16.0 release for Orlando, FL.
TRADES = {
    "Home building": {
        "General contractor": (["contractor", "building_or_construction_service", "handyman",
                                "masonry_concrete", "paving_contractor"],
                               ["contractor", "construction", "builder", "handyman",
                                "concrete", "masonry", "paving", "remodel"]),
        "Roofer": (["roofing"], ["roof"]),
        "Solar installer": (["solar_installation"], ["solar"]),
        "Fence & gate installer": (["fence_and_gate_sales_service"], ["fence", "gate"]),
        "Window & door installer": (["windows_installation"], ["window", "door", "glass"]),
    },
    "Home improvement": {
        "Remodeler": (["kitchen_remodeling", "flooring_contractor", "countertop_installation",
                       "carpenter"],
                      ["remodel", "kitchen", "bathroom", "floor", "countertop", "cabinet",
                       "carpent", "contractor"]),
        "Painter": (["painting"], ["paint"]),
        "Pool service": (["pool_cleaning", "pool_and_hot_tub_service"], ["pool"]),
        "Garage door": (["garage_door_service"], ["garage"]),
        "Gutter service": (["gutter_service"], ["gutter"]),
        "Damage restoration": (["damage_restoration"],
                               ["restoration", "water damage", "fire damage", "mold"]),
    },
    "Service trades": {
        "Plumber": (["plumbing"], ["plumb", "drain", "septic", "water heater"]),
        "HVAC": (["hvac_service"], ["hvac", "air condition", "heating", "furnace", "cooling"]),
        "Electrician": (["electrician"], ["electric"]),
        "Landscaper": (["landscaping", "lawn_service", "gardener", "tree_service"],
                       ["landscap", "lawn", "garden", "tree", "irrigation"]),
        "Pest control": (["pest_control_service"], ["pest", "extermin", "termite"]),
        "Pressure washing": (["pressure_washing"], ["pressure wash", "power wash"]),
        "Appliance repair": (["appliance_repair_service"], ["appliance"]),
        "Locksmith": (["key_and_locksmith"], ["locksmith", "lock"]),
        "Security systems": (["security_systems"], ["security", "alarm", "camera"]),
        "Home cleaning": (["home_cleaning"], ["clean", "maid", "janitor"]),
        "Home inspector": (["home_inspector"], ["inspect"]),
    },
}
TRADE_GROUPS = {g: list(ts) for g, ts in TRADES.items()}
TRADE_CATEGORIES = {t: cats for ts in TRADES.values() for t, (cats, _) in ts.items()}
TRADE_KEYWORDS = {t: words for ts in TRADES.values() for t, (_, words) in ts.items()}

# The broad Overture buckets that hold all of the above; one download per city.
BASIC_CATEGORIES = ["home_service", "building_or_construction_service"]
