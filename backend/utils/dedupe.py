"""Step 2: normalise a business into match keys, so repeats are caught."""
import re

import phonenumbers
import tldextract

# Hosts that are not the business's own website (shared by many businesses).
SHARED_HOSTS = {
    "facebook.com", "instagram.com", "yelp.com", "google.com", "business.site",
    "wixsite.com", "linktr.ee", "nextdoor.com", "angi.com", "homeadvisor.com",
    "thumbtack.com", "houzz.com", "bbb.org", "yellowpages.com", "godaddysites.com",
    "square.site", "weebly.com", "wordpress.com", "blogspot.com", "sites.google.com",
}

_extract = tldextract.TLDExtract(suffix_list_urls=())  # offline, bundled list

_LEGAL = re.compile(r"\b(llc|inc|corp|co|company|ltd|l\.l\.c|pllc|the)\b\.?")


def phone_e164(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        num = phonenumbers.parse(raw, "US")
    except phonenumbers.NumberParseException:
        return ""
    return phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)


def domain(url: str | None) -> str:
    """Registrable domain, e.g. 'https://www.abc.com/contact' -> 'abc.com'."""
    if not url:
        return ""
    ext = _extract(url)
    if not ext.domain:
        return ""
    return f"{ext.domain}.{ext.suffix}".lower() if ext.suffix else ext.domain.lower()


def own_domain(url: str | None) -> str:
    """Domain only if it is the business's own site (not Facebook, Yelp, ...)."""
    d = domain(url)
    return "" if not d or d in SHARED_HOSTS else d


def clean_name(name: str | None) -> str:
    n = (name or "").lower().replace("&", " and ")
    n = _LEGAL.sub(" ", n)
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def name_city_key(name: str | None, city: str | None) -> str:
    return f"{clean_name(name)}|{(city or '').lower().strip()}"


def keys_for(place: dict) -> set[str]:
    """All keys that identify this business; a match on any one is a duplicate."""
    keys = {f"id:{place['id']}"}
    if p := phone_e164(place.get("phone")):
        keys.add(f"phone:{p}")
    if d := own_domain(place.get("website")):
        keys.add(f"domain:{d}")
    if clean_name(place.get("name")):
        keys.add(f"name:{name_city_key(place.get('name'), place.get('locality'))}")
    return keys
