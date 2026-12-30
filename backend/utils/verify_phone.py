"""Step 4: is the phone number real, and does it belong to this business?"""
from dataclasses import dataclass

import httpx
import phonenumbers
from rapidfuzz import fuzz

from core import config
from utils.dedupe import clean_name, phone_e164

NAME_MATCH = 85


@dataclass
class Listing:
    name: str
    phone: str  # E.164
    website: str
    closed: bool
    types: str = ""  # Google business categories, lowercase, e.g. "roofing contractor"


class SerperProvider:
    """Google Maps results via serper.dev (cheap, free credits on signup)."""
    label = "Serper"

    def lookup(self, name: str, city: str) -> list[Listing]:
        r = httpx.post(
            "https://google.serper.dev/maps",
            json={"q": f"{name} {city}", "gl": "us"},
            headers={"X-API-KEY": config.SERPER_API_KEY},
            timeout=15,
        )
        r.raise_for_status()
        out = []
        for p in r.json().get("places", [])[:5]:
            out.append(Listing(
                name=p.get("title", ""),
                phone=phone_e164(p.get("phoneNumber")),
                website=p.get("website", "") or "",
                closed="permanently closed" in str(p).lower(),
                types=" | ".join([p.get("type") or "", *(p.get("types") or [])]).lower(),
            ))
        return out


class GooglePlacesProvider:
    """Official Google Places API (New) Text Search."""
    label = "Google Places"
    FIELDS = ("places.displayName,places.nationalPhoneNumber,"
              "places.internationalPhoneNumber,places.websiteUri,places.businessStatus,"
              "places.types")

    def lookup(self, name: str, city: str) -> list[Listing]:
        r = httpx.post(
            "https://places.googleapis.com/v1/places:searchText",
            json={"textQuery": f"{name} {city}", "pageSize": 5, "regionCode": "US"},
            headers={"X-Goog-Api-Key": config.GOOGLE_PLACES_API_KEY,
                     "X-Goog-FieldMask": self.FIELDS},
            timeout=15,
        )
        r.raise_for_status()
        out = []
        for p in r.json().get("places", []):
            out.append(Listing(
                name=p.get("displayName", {}).get("text", ""),
                phone=phone_e164(p.get("internationalPhoneNumber") or p.get("nationalPhoneNumber")),
                website=p.get("websiteUri", "") or "",
                closed=p.get("businessStatus") == "CLOSED_PERMANENTLY",
                types=" | ".join(p.get("types") or []).replace("_", " ").lower(),
            ))
        return out


def get_provider():
    if config.PHONE_PROVIDER == "google" and config.GOOGLE_PLACES_API_KEY:
        return GooglePlacesProvider()
    if config.PHONE_PROVIDER == "serper" and config.SERPER_API_KEY:
        return SerperProvider()
    return None


def twilio_line_type(e164: str) -> tuple[bool, str]:
    """(valid, line type) from Twilio Lookup v2. ~$0.008 per call."""
    r = httpx.get(
        f"https://lookups.twilio.com/v2/PhoneNumbers/{e164}",
        params={"Fields": "line_type_intelligence"},
        auth=(config.TWILIO_SID, config.TWILIO_TOKEN),
        timeout=15,
    )
    r.raise_for_status()
    data = r.json()
    lti = data.get("line_type_intelligence") or {}
    return bool(data.get("valid")), lti.get("type") or "unknown"


@dataclass
class PhoneCheck:
    phone: str | None      # best number to call; None => reject the business
    status: str = ""       # 'Verified' or 'Needs check (...)'
    reject: str = ""       # why rejected, e.g. 'invalid_phone', 'closed', 'wrong_trade'
    listing_site: str = "" # website on the live map listing ('' if none/unknown)
    other_phone: str = ""  # the second number when the two sources disagree


def verify(place: dict, city: str, provider, trade: str = "") -> PhoneCheck:
    """Phase 1: is it a valid US number? Phase 2: does Google Maps show the same number?"""
    phone = phone_e164(place["phone"])
    listing_site = other_phone = ""
    try:
        num = phonenumbers.parse(phone, "US")
        if not (phonenumbers.is_valid_number(num) and phonenumbers.region_code_for_number(num) == "US"):
            return PhoneCheck(None, reject="invalid_phone")
    except phonenumbers.NumberParseException:
        return PhoneCheck(None, reject="invalid_phone")

    if provider is None:
        status = "Needs check (no lookup key set)"
    else:
        try:
            listings = provider.lookup(place["name"], city)
        except httpx.HTTPError as e:
            listings, status = [], f"Needs check ({provider.label} error: {e.__class__.__name__})"
        else:
            status = "Needs check (not found on map listing)"
        target = clean_name(place["name"])
        exact = next((l for l in listings if l.phone == phone), None)
        named = next((l for l in listings
                      if fuzz.token_set_ratio(target, clean_name(l.name)) >= NAME_MATCH), None)
        match = exact or named
        if match and match.closed:
            return PhoneCheck(None, reject="closed")
        words = config.TRADE_KEYWORDS.get(trade)
        if match and match.types and words and not any(w in match.types for w in words):
            # Overture sometimes files a business under the wrong trade; Google's
            # category for the same listing is the better judge.
            return PhoneCheck(None, reject="wrong_trade")
        if match:
            listing_site = match.website
        if exact:
            status = "Verified"
        elif named and named.phone:
            # Keep both: Google's (usually more current) as Phone, Overture's as Other Phone.
            status = "Needs check (numbers differ)"
            phone, other_phone = named.phone, phone
        elif named:
            status = "Needs check (listing has no phone)"

    if config.USE_TWILIO and config.TWILIO_SID:
        try:
            valid, line = twilio_line_type(phone)
        except httpx.HTTPError:
            status += "; Twilio error"
        else:
            if not valid:
                return PhoneCheck(None, reject="twilio_invalid")
            status += f"; {line}"
    return PhoneCheck(phone, status, "", listing_site, other_phone)
