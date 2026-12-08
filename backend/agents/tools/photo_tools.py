"""Event Planner image tools: choose a cover photo for a hosted walk from the Pictures folder.

The folder (one sub-folder per city) is scanned on every request, so photos added there are picked up
automatically. NOTES describes the photos already reviewed; any new file is described from its file name.
Photos already shown on the site are never suggested, and only real files from the folder can be returned."""

import os
import re
from pathlib import Path
from urllib.parse import quote, unquote

from database.local_store import connect

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
GENERAL_FOLDERS = {"walks"}  # group shots used on the homepage, not tied to a place

# "City/file name": (styles, places, themes, label, copy in frontend/public/photos used by the homepage and seeded walks)
NOTES: dict[str, tuple[list[str], list[str], list[str], str, str]] = {
    'Bangalore/Bangalore (1).png': (['Wildlife', 'Nature'], [], ['birds', 'rooftop', 'silhouette'], 'Birds perched on a rooftop', 'bangalore/birds-rooftop'),
    'Bangalore/Bangalore (2).png': (['Travel', 'Street'], [], ['market', 'fruit', 'oranges', 'food'], 'Oranges at a market', 'bangalore/market-oranges'),
    'Bangalore/Bangalore (3).png': (['Travel', 'Street'], [], ['market', 'fruit', 'apples', 'food'], 'Apples piled at a market', 'bangalore/market-apples'),
    'Bangalore/Bangalore (4).png': (['Street', 'Travel'], [], ['market', 'awnings', 'street', 'colour'], 'Market awnings', 'bangalore/market-awnings'),
    'Bangalore/Bangalore (5).png': (['Portrait', 'Street', 'Travel'], [], ['flowers', 'market', 'seller', 'people', 'vendor'], 'Flower seller at her stall', 'bangalore/flower-seller'),
    'Bangalore/street.jpg': (['Street', 'Travel'], [], ['street', 'city', 'people'], 'Bangalore street scene', 'bangalore/street-photo'),
    'Bangalore/Cubbon park.jpg': (['Nature', 'Portrait', 'Landscape'], ['cubbon'], ['park', 'trees', 'garden', 'morning', 'lawn'], 'Cubbon Park', 'bangalore/cubbon-park'),
    'Bangalore/Lalbagh lotus pond.jpg': (['Nature', 'Landscape', 'Wildlife'], ['lalbagh', 'lal bagh'], ['lotus', 'pond', 'garden', 'flowers', 'botanical', 'glasshouse'], 'Lotus pond at Lalbagh', 'bangalore/lalbagh-lotus'),
    'Bangalore/Screenshot 2026-11-24 135955.png': (['Architecture', 'Travel'], ['bangalore palace', 'mysore palace'], ['palace', 'heritage', 'domes'], 'Palace with red domes', 'bangalore/palace'),
    'Bangalore/Screenshot 2026-11-24 140015.png': (['Portrait', 'Street'], [], ['market', 'vendor', 'people', 'portrait'], 'Vendor portrait at a market', 'bangalore/market-portrait'),
    'Bangalore/Screenshot 2026-11-24 141108.png': (['Travel', 'Street'], ['kr market'], ['market', 'leaves', 'food', 'colour'], 'Betel leaves at a market stall', 'bangalore/betel-leaves'),
    'Bangalore/Screenshot 2026-11-24 141121.png': (['Street', 'Portrait'], [], ['porter', 'street', 'people', 'market', 'labour'], 'Street porter carrying a sack', 'bangalore/street-porter'),
    'Bangalore/Screenshot 2026-11-24 141140.png': (['Nature', 'Landscape'], [], ['trees', 'blossom', 'flowers', 'spring'], 'Pink blossom trees in the city', 'bangalore/blossom-trees'),
    'Bangalore/street or market photos.png': (['Street', 'Travel'], ['kr market', 'krishna rajendra'], ['flowers', 'market', 'bazaar', 'morning'], 'Flower stalls at KR Market', 'bangalore/kr-market-flowers'),
    'Bangalore/Vidhana Soudha.jpg': (['Architecture'], ['vidhana soudha'], ['heritage', 'dome', 'government'], 'Vidhana Soudha', 'bangalore/vidhana-soudha'),
    'Chennai/Chennai (1).jpg': (['Architecture'], ['high court'], ['domes', 'heritage', 'colonial'], 'Madras High Court domes', 'chennai/high-court-domes'),
    'Chennai/Chennai (2).jpg': (['Street', 'Night', 'Architecture'], ['central station', 'chennai central'], ['station', 'railway', 'black and white'], 'Chennai Central in black and white', 'chennai/central-station-bw'),
    'Chennai/Chennai (3).jpg': (['Architecture', 'Travel'], ['mahabalipuram', 'mamallapuram'], ['carvings', 'rock', 'sculpture', 'heritage'], 'Rock carvings at Mahabalipuram', 'chennai/mahabalipuram-carvings'),
    'Chennai/Chennai (4).jpg': (['Travel', 'Street'], ['central station', 'chennai central'], ['train', 'railway', 'station'], 'Train at Chennai Central', 'chennai/central-station-train'),
    'Chennai/Chennai (5).jpg': (['Architecture', 'Travel', 'Landscape'], ['shore temple', 'mahabalipuram', 'mamallapuram'], ['temple', 'sea', 'heritage'], 'Shore Temple, Mahabalipuram', 'chennai/shore-temple'),
    'Chennai/Chennai (6).jpg': (['Street', 'Portrait', 'Travel'], ['kasimedu'], ['harbour', 'fishing', 'boats', 'fish', 'fishermen'], 'Fishing harbour', 'chennai/fishing-harbour'),
    'Chennai/Chennai (7).jpg': (['Travel', 'Landscape', 'Street'], ['marina'], ['beach', 'boats', 'sea', 'fishermen', 'sunrise'], 'Fishing boats on Marina Beach', 'chennai/beach-boats'),
    "Chennai/elliot's beach.jpg": (['Landscape', 'Night', 'Nature'], ['elliot', 'besant nagar'], ['beach', 'sea', 'dusk', 'blue hour', 'sunset'], "Elliot's Beach at dusk", 'chennai/elliots-beach'),
    'Chennai/Flamingos.jpg': (['Wildlife', 'Nature'], ['pulicat'], ['flamingos', 'birds', 'lake', 'lagoon', 'birding'], 'Flamingos at Pulicat Lake', 'chennai/pulicat-flamingos'),
    'Chennai/Kapaleeshwarar Temple gopuram.jpg': (['Architecture', 'Travel'], ['kapaleeshwar', 'mylapore'], ['temple', 'gopuram', 'heritage'], 'Kapaleeshwarar Temple gopuram', 'chennai/kapaleeshwarar-gopuram'),
    'Delhi/Delhi (1).jpg': (['Architecture', 'Nature'], ['safdarjung'], ['tomb', 'mughal', 'garden', 'heritage'], 'Safdarjung Tomb', 'delhi/safdarjung-tomb'),
    'Delhi/Delhi (2).jpg': (['Street', 'Travel'], ['chandni chowk', 'old delhi'], ['lane', 'crowd', 'bazaar', 'market'], 'Old Delhi lane', 'delhi/old-delhi-lane'),
    'Delhi/Delhi (3).jpg': (['Street', 'Portrait'], ['old delhi', 'chandni chowk'], ['shop', 'shopkeeper', 'bazaar'], 'Old Delhi shopkeeper', 'delhi/old-delhi-shop'),
    'Delhi/Delhi (4).jpg': (['Architecture', 'Travel'], ['red fort', 'lal qila'], ['fort', 'mughal', 'heritage'], 'Red Fort', 'delhi/red-fort'),
    'Delhi/Delhi (5).jpg': (['Night', 'Architecture'], ['india gate', 'kartavya'], ['night', 'lights', 'monument'], 'India Gate at night', 'delhi/india-gate-night'),
    'Delhi/Delhi (6).jpg': (['Portrait', 'Street', 'Travel'], [], ['street food', 'food', 'vendor', 'chaat'], 'Street food vendor', 'delhi/street-food-vendor'),
    'Delhi/Delhi (7).jpg': (['Architecture'], ['humayun'], ['tomb', 'dome', 'mughal', 'heritage'], "Humayun's Tomb dome", 'delhi/humayun-tomb-dome'),
    'Delhi/Delhi (8).jpg': (['Architecture', 'Landscape'], ['rashtrapati bhavan', 'raisina'], ['heritage', 'government', 'dome'], 'Rashtrapati Bhavan', 'delhi/rashtrapati-bhavan'),
    'Delhi/Lodhi Garden tombs.jpg': (['Nature', 'Architecture', 'Portrait'], ['lodhi'], ['garden', 'tomb', 'lawns', 'park'], 'Lodhi Garden', 'delhi/lodhi-garden'),
    'Hyderabad/Hyderabad (1).jpg': (['Street', 'Travel', 'Portrait'], ['old city'], ['photographer', 'street', 'people'], 'Photographer in the Old City', 'hyderabad/old-city-photographer'),
    'Hyderabad/Hyderabad (10).jpg': (['Wildlife', 'Nature'], [], ['egrets', 'birds', 'lake', 'birding'], 'Egrets by a lake', 'hyderabad/lake-egrets'),
    'Hyderabad/Hyderabad (2).jpg': (['Architecture', 'Landscape'], ['golconda'], ['fort', 'ruins', 'heritage'], 'Golconda Fort', 'hyderabad/golconda-fort'),
    'Hyderabad/Hyderabad (3).jpg': (['Street', 'Travel'], ['old city'], ['market', 'bazaar', 'street'], 'Old City market', 'hyderabad/old-city-market'),
    'Hyderabad/Hyderabad (4).jpg': (['Portrait', 'Street'], [], ['tailor', 'shop', 'craftsman', 'portrait', 'people'], 'Tailor at work', 'hyderabad/tailor-shop'),
    'Hyderabad/Hyderabad (5).jpg': (['Architecture', 'Travel'], ['chowmahalla'], ['palace', 'nizam', 'heritage', 'courtyard'], 'Chowmahalla Palace', 'hyderabad/chowmahalla-palace'),
    'Hyderabad/Hyderabad (6).jpg': (['Night', 'Landscape'], ['hitech city', 'hi-tech city'], ['skyline', 'city', 'night', 'buildings'], 'Hyderabad skyline', 'hyderabad/skyline'),
    'Hyderabad/Hyderabad (7).jpg': (['Landscape', 'Night', 'Nature'], ['durgam cheruvu', 'cable bridge'], ['lake', 'bridge', 'lights'], 'Durgam Cheruvu cable bridge', 'hyderabad/durgam-cheruvu-bridge'),
    'Hyderabad/Hyderabad (8).jpg': (['Architecture'], ['mecca masjid'], ['minaret', 'mosque', 'heritage'], 'Minaret against the sky', 'hyderabad/minaret'),
    'Hyderabad/Hyderabad (9).jpg': (['Landscape', 'Night'], ['hussain sagar', 'necklace road', 'tank bund'], ['lake', 'buddha', 'sunset'], 'Hussain Sagar lake', 'hyderabad/hussain-sagar'),
    'Hyderabad/Hyderabad(11).jpg': (['Street', 'Architecture', 'Travel'], ['charminar', 'laad bazaar'], ['old city', 'bazaar', 'market', 'heritage'], 'Charminar from a busy lane', 'hyderabad/charminar-lane'),
    'Mumbai/Bandra street art or murals.jpg': (['Street', 'Travel'], ['bandra'], ['mural', 'street art', 'graffiti', 'wall art'], 'Bandra street mural', 'mumbai/bandra-mural'),
    'Mumbai/Dhobi Ghat.jpg': (['Street', 'Travel'], ['dhobi ghat', 'mahalaxmi'], ['laundry', 'washing'], 'Dhobi Ghat', 'mumbai/dhobi-ghat'),
    'Mumbai/Marine Drive at night.jpg': (['Night', 'Landscape'], ['marine drive', "queen's necklace"], ['night', 'sea', 'promenade', 'lights'], 'Marine Drive at night', 'mumbai/marine-drive-night'),
    'Mumbai/Mumbai (1).jpg': (['Street', 'Travel', 'Architecture'], ['colaba', 'kala ghoda', 'fort'], ['double decker', 'bus', 'heritage'], 'Double-decker bus in Fort', 'mumbai/fort-double-decker'),
    'Mumbai/Mumbai (2).jpg': (['Architecture', 'Travel'], ['cst', 'chhatrapati shivaji', 'victoria terminus'], ['railway', 'station', 'heritage', 'gothic'], 'Chhatrapati Shivaji Terminus', 'mumbai/cst'),
    'Mumbai/Mumbai (3).jpg': (['Architecture', 'Night'], ['cst', 'chhatrapati shivaji', 'victoria terminus'], ['heritage', 'black and white', 'gothic'], 'CST in black and white', 'mumbai/cst-bw'),
    'Mumbai/Mumbai (4).jpg': (['Architecture', 'Street', 'Travel'], ['mohammed ali road', 'haji ali'], ['mosque', 'minarets'], 'Mosque minarets', 'mumbai/mosque-minarets'),
    'Mumbai/Mumbai (5).jpg': (['Street', 'Night'], [], ['street light', 'lamp', 'night'], 'Old street lamp', 'mumbai/old-street-light'),
    'Mumbai/Mumbai (6).jpg': (['Street', 'Travel'], [], ['rain', 'monsoon', 'umbrellas', 'street', 'black and white'], 'Rainy street in black and white', 'mumbai/rainy-street-bw'),
    'Mumbai/Mumbai (7).jpg': (['Architecture', 'Street'], ['fort'], ['heritage', 'bus', 'colonial'], 'Heritage building and bus', 'mumbai/heritage-building-bus'),
    'Mumbai/Mumbai (8).jpg': (['Street', 'Portrait', 'Landscape'], [], ['cricket', 'kids', 'street', 'evening', 'sport'], 'Evening street cricket', 'mumbai/evening-street-cricket'),
    'Pune/Pashan Lake.jpg': (['Nature', 'Wildlife', 'Landscape'], ['pashan'], ['lake', 'sunrise', 'birds', 'water'], 'Pashan Lake', 'pune/pashan-lake'),
    'Pune/Pune (1).jpg': (['Landscape', 'Travel', 'Architecture'], ['sinhagad'], ['fort', 'trek', 'hills'], 'Sinhagad Fort', 'pune/sinhagad-fort'),
    'Pune/Pune (2).jpg': (['Street', 'Portrait'], [], ['bus', 'street', 'commute', 'traffic'], 'City bus', 'pune/city-bus'),
    'Pune/Pune (3).jpg': (['Architecture', 'Travel'], ['shaniwar wada', 'wada'], ['peshwa', 'heritage', 'fort'], 'Shaniwar Wada', 'pune/heritage-wada'),
    'Pune/Pune (4).jpg': (['Landscape', 'Nature', 'Travel'], [], ['fort', 'mist', 'monsoon', 'trek', 'hills'], 'Fort in the mist', 'pune/misty-fort'),
    'Pune/Pune (5).jpg': (['Nature', 'Landscape'], ['western ghats', 'sahyadri'], ['ghats', 'mountains', 'valley', 'green', 'monsoon'], 'Western Ghats', 'pune/western-ghats'),
    'Pune/Pune (6).jpg': (['Nature', 'Landscape'], [], ['monsoon', 'skyline', 'mist', 'rain', 'city'], 'City skyline in monsoon mist', 'pune/monsoon-skyline'),
    'Pune/Pune (7).jpg': (['Nature', 'Landscape', 'Night'], [], ['hills', 'dusk', 'sunset', 'sunrise', 'hillside'], 'Hillside at dusk', 'pune/hillside-dusk'),
}

# Copies already shown on the homepage or a seeded sample walk (keep in sync with frontend/lib/photos.ts).
RESERVED = {
    "hyderabad/old-city-market", "pune/western-ghats", "mumbai/cst", "hyderabad/tailor-shop",
    "bangalore/street-photo", "hyderabad/chowmahalla-palace", "mumbai/heritage-building-bus",
    "bangalore/kr-market-flowers", "bangalore/cubbon-park", "bangalore/lalbagh-lotus", "bangalore/vidhana-soudha",
    "hyderabad/golconda-fort", "hyderabad/charminar-lane", "hyderabad/hussain-sagar", "hyderabad/lake-egrets",
    "chennai/kapaleeshwarar-gopuram", "chennai/beach-boats", "chennai/elliots-beach", "chennai/pulicat-flamingos",
    "mumbai/marine-drive-night", "mumbai/fort-double-decker", "mumbai/dhobi-ghat", "mumbai/bandra-mural",
    "delhi/old-delhi-lane", "delhi/humayun-tomb-dome", "delhi/lodhi-garden", "delhi/india-gate-night",
    "pune/pashan-lake", "pune/heritage-wada", "pune/sinhagad-fort",
}

THEME_WORDS = {
    "lake": "lake", "lakes": "lake", "beach": "beach", "sea": "sea", "temple": "temple", "temples": "temple",
    "fort": "fort", "forts": "fort", "palace": "palace", "market": "market", "markets": "market", "bazaar": "bazaar",
    "birds": "birds", "birding": "birding", "flamingo": "flamingos", "flamingos": "flamingos", "garden": "garden",
    "park": "park", "flowers": "flowers", "flower": "flowers", "night": "night", "lights": "lights", "sunrise": "sunrise",
    "sunset": "sunset", "dusk": "dusk", "monsoon": "monsoon", "rain": "rain", "trek": "trek", "hills": "hills",
    "mountains": "mountains", "food": "food", "mural": "mural", "murals": "mural", "graffiti": "graffiti",
    "street art": "street art", "train": "train", "railway": "railway", "station": "station", "heritage": "heritage",
    "mosque": "mosque", "tomb": "tomb", "tombs": "tomb", "skyline": "skyline", "bridge": "bridge", "boats": "boats",
    "harbour": "harbour", "fishing": "fishing", "cricket": "cricket", "portrait": "portrait", "people": "people",
    "mist": "mist", "lotus": "lotus", "colonial": "colonial", "gothic": "gothic", "laundry": "laundry",
}

NAME_NOISE = {"photo", "photos", "picture", "pictures", "image", "or", "and", "the", "at", "of", "in", "street"}


def pictures_dir() -> Path:
    return Path(os.getenv("PHOTOWALK_PICTURES_DIR") or Path(__file__).resolve().parents[3] / "Pictures")


def describe_from_name(city: str, name: str) -> tuple[list[str], list[str], list[str], str, str]:
    """Best guess for a photo nobody has described yet, from its file name (e.g. 'Golconda fort at dawn.jpg')."""
    stem = re.sub(r"\(\d+\)|screenshot[\d\s_-]*|img[_-]?\d+", " ", Path(name).stem, flags=re.I)
    words = [w for w in re.findall(r"[a-z']+", stem.lower()) if w != city.lower()]
    if not words:
        return [], [], [], f"Photo from {city}", ""
    text = " ".join(words)
    themes = sorted({t for w, t in THEME_WORDS.items() if re.search(rf"\b{re.escape(w)}\b", text)})
    places = [w for w in words if len(w) >= 4 and w not in THEME_WORDS and w not in NAME_NOISE]
    return [], places, themes, text.capitalize(), ""


def scan_pictures() -> dict[str, dict]:
    root = pictures_dir()
    found: dict[str, dict] = {}
    if not root.is_dir():
        return found
    for folder in sorted(p for p in root.iterdir() if p.is_dir() and p.name.lower() not in GENERAL_FOLDERS):
        for file in sorted(f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_TYPES):
            pid = f"{folder.name}/{file.name}"
            styles, places, themes, label, app = NOTES.get(pid) or describe_from_name(folder.name, file.name)
            found[pid] = {"id": pid, "city": folder.name, "path": file, "styles": styles, "places": places,
                          "themes": themes, "label": label, "app": app}
    return found


def picture_url(pid: str) -> str:
    return "/api/pictures/" + quote(pid)


def picture_id(value: str) -> str | None:
    match = re.fullmatch(r"/api/pictures/(.+)", value)
    return unquote(match.group(1)) if match else None


def is_picture(value: str) -> bool:
    pid = picture_id(value)
    return bool(pid and pid in scan_pictures())


def used_pictures(pictures: dict[str, dict]) -> set[str]:
    """Photos already on the homepage, a seeded walk or another hosted walk."""
    used = {pid for pid, p in pictures.items() if p["app"] in RESERVED}
    with connect() as conn:
        rows = conn.execute(
            "SELECT image_url FROM events WHERE image_url LIKE '/api/pictures/%' AND event_status != 'cancelled'"
        ).fetchall()
    return used | {picture_id(r["image_url"]) for r in rows}


def _has(text: str, phrase: str) -> bool:
    return re.search(rf"(?<![a-z]){re.escape(phrase)}", text) is not None


def analyse(title: str, location: str, description: str, city: str, style: str, pictures: dict[str, dict]) -> dict:
    """What the walk is about: named places, visual themes, style and city."""
    text = f"{title} {location} {description}".lower()
    city_key = city.strip().lower()
    places = sorted({p for pic in pictures.values() if pic["city"].lower() == city_key for p in pic["places"] if _has(text, p)})
    themes = sorted({theme for word, theme in THEME_WORDS.items() if re.search(rf"\b{re.escape(word)}\b", text)})
    return {"city": city.strip(), "style": style, "places": places, "themes": themes}


def shortlist(analysis: dict, pictures: dict[str, dict], used: set[str], limit: int = 5) -> list[dict]:
    """Unused photos from the walk's city, best rule-based match first."""
    city_key = analysis["city"].lower()
    ranked = []
    for pic in pictures.values():
        if pic["city"].lower() != city_key or pic["id"] in used:
            continue
        score, reasons = 0, []
        place_match = any(p in analysis["places"] for p in pic["places"])
        if place_match:
            score += 50
            reasons.append(f"Shows {pic['label']}, where your walk happens")
        if analysis["style"] in pic["styles"]:
            score += 25
            reasons.append(f"Suits {analysis['style'].lower()} photography")
        hit_themes = [t for t in pic["themes"] if t in analysis["themes"]]
        if hit_themes:
            score += min(36, 12 * len(hit_themes))
            reasons.append("Matches your themes: " + ", ".join(hit_themes))
        if not reasons:
            reasons.append(f"An unused photo from {pic['city']}")
        ranked.append({"url": picture_url(pic["id"]), "label": pic["label"], "score": score, "reasons": reasons,
                       "themes": pic["themes"], "place_match": place_match})
    ranked.sort(key=lambda r: (-r["score"], r["label"]))
    return ranked[:limit]


def city_counts(city: str, pictures: dict[str, dict], used: set[str]) -> tuple[int, int]:
    """(unused, total) photos in the city's folder."""
    ids = [pid for pid, p in pictures.items() if p["city"].lower() == city.strip().lower()]
    return sum(pid not in used for pid in ids), len(ids)
