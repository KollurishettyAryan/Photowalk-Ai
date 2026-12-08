"""Photography Expert tools. Advice comes from a fixed, reviewed knowledge base so the
agent can't recommend gear or settings that don't suit the camera or the style."""

import json
from datetime import date

from database.local_store import connect

PHONE, CAMERA, FILM = "phone", "camera", "film"


def camera_class(camera_type: str) -> str:
    kind = (camera_type or "").lower()
    if kind == "smartphone":
        return PHONE
    if kind == "film camera":
        return FILM
    return CAMERA


def get_camera_profile(user_id: int) -> dict:
    with connect() as conn:
        row = conn.execute("SELECT preferences FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    prefs = json.loads(row["preferences"]) if row else {}
    camera_type = prefs.get("cameraType") or ""
    return {
        "camera_type": camera_type or "Not specified",
        "camera_class": camera_class(camera_type),
        "model": prefs.get("cameraModel", ""),
        "lens_details": prefs.get("lensDetails", ""),
        "experience": prefs.get("experience") or "Beginner",
        "interests": prefs.get("interests", []),
        "known": bool(camera_type),
    }


def time_of_day(start_time: str | None) -> str:
    if not start_time:
        return "daylight"
    hour = int(start_time.split(":")[0])
    if hour >= 18 or hour < 5:
        return "night"
    if 16 <= hour < 18 or 5 <= hour < 8:
        return "golden hour"
    return "daylight"


# style -> themes, challenge, gear per camera class, tips per camera class, settings per camera class
KB: dict[str, dict] = {
    "Street": {
        "themes": ["Decisive moments", "Shadows and light shafts", "Layers and reflections"],
        "challenge": ["Shoot only from one corner for ten minutes and wait for the scene to come to you.",
                      "Find five frames where a shadow is the main subject."],
        "gear": {PHONE: ["Phone with a clean lens", "Power bank", "Wrist strap or secure grip"],
                 CAMERA: ["35mm or 50mm prime lens", "Spare battery and card", "Comfortable camera strap"],
                 FILM: ["35mm or 50mm lens", "2-3 rolls of ISO 400 film", "Light meter or a meter app"]},
        "tips": {PHONE: ["Use burst mode for moving subjects.", "Tap to lock focus and drag the exposure slider down slightly to protect highlights.", "Shoot from waist height for a discreet, low angle."],
                 CAMERA: ["Pre-focus (zone focus) at about 3 metres and shoot quickly.", "Stay at a wide angle and move closer instead of zooming.", "Be polite: ask before photographing people up close."],
                 FILM: ["Pre-focus and trust zone focusing.", "Frame deliberately: you have limited shots.", "Be polite: ask before photographing people up close."]},
        "settings": {PHONE: "Auto mode with exposure compensation around -0.3 to -0.7; 1x main lens.",
                     CAMERA: "Aperture priority f/5.6-f/8, ISO 200-800, minimum shutter 1/250 s.",
                     FILM: "ISO 400 film, f/8, 1/250 s works in most daylight."},
    },
    "Nature": {
        "themes": ["Textures and patterns", "Leaves, water and light", "Small details, big stories"],
        "challenge": ["Photograph one subject (a leaf, a flower) from five different distances.",
                      "Find a pattern in nature and fill the frame with it."],
        "gear": {PHONE: ["Phone with macro or 2x lens if available", "Small clip-on lens (optional)", "Water bottle and hat"],
                 CAMERA: ["24-70mm or kit zoom", "Macro lens or close-focus option", "Lens cloth"],
                 FILM: ["Normal lens", "ISO 200 colour film", "Lens cloth"]},
        "tips": {PHONE: ["Get close and let the phone's close-focus do the work.", "Shoot at the subject's eye level.", "Look for backlit leaves and water drops."],
                 CAMERA: ["Use a wide aperture to separate the subject from the background.", "Check the background before pressing the shutter.", "Shoot in RAW to recover colour."],
                 FILM: ["Backlight is gorgeous on film, so expose for the shadows.", "Check the background before pressing the shutter.", "Carry spare rolls."]},
        "settings": {PHONE: "Auto or portrait mode for close subjects; tap to focus on the subject.",
                     CAMERA: "Aperture priority f/2.8-f/5.6 for close-ups, ISO 100-400.",
                     FILM: "ISO 200 film, f/5.6, adjust shutter to your meter."},
    },
    "Wildlife": {
        "themes": ["Behaviour and habitat", "Birds in flight", "Eye-level portraits of animals"],
        "challenge": ["Spend ten quiet minutes in one spot and photograph what arrives."],
        "gear": {PHONE: ["Phone with 3x/5x zoom if available", "Binoculars to spot subjects", "Muted, quiet clothing"],
                 CAMERA: ["70-300mm or longer telephoto lens", "Monopod or beanbag", "Spare battery and card"],
                 FILM: ["200mm lens or longer", "ISO 400 film", "Binoculars"]},
        "tips": {PHONE: ["Don't rely on digital zoom: crop later from a clean image.", "Stay still and let animals settle.", "Never approach or disturb wildlife."],
                 CAMERA: ["Use continuous autofocus and burst mode.", "Focus on the eye.", "Never approach or disturb wildlife."],
                 FILM: ["Anticipate behaviour: you can't shoot hundreds of frames.", "Use the fastest film you have.", "Never approach or disturb wildlife."]},
        "settings": {PHONE: "Auto mode, burst on; keep to the optical zoom range.",
                     CAMERA: "Shutter priority 1/1000 s or faster, continuous AF, ISO as needed (auto ISO is fine).",
                     FILM: "ISO 400, widest aperture, 1/500 s or faster."},
    },
    "Portrait": {
        "themes": ["Window-light portraits", "Environmental portraits", "Candid laughter"],
        "challenge": ["Take three portraits using only natural light from different directions."],
        "gear": {PHONE: ["Phone with portrait mode / 2x lens", "A small reflector or white card", "A willing subject"],
                 CAMERA: ["50mm or 85mm prime lens", "Small reflector", "Spare battery"],
                 FILM: ["50mm lens", "ISO 400 portrait film", "Small reflector"]},
        "tips": {PHONE: ["Use the 2x lens for flattering proportions, not the ultra-wide.", "Tap on the eyes to focus and set exposure.", "Ask permission and share the photos you take."],
                 CAMERA: ["Focus on the nearest eye.", "Use open shade or window light for soft skin tones.", "Ask permission and share the photos you take."],
                 FILM: ["Meter for the face, not the background.", "Use open shade for soft light.", "Ask permission and share the photos you take."]},
        "settings": {PHONE: "Portrait mode or 2x lens; exposure set on the face.",
                     CAMERA: "Aperture priority f/1.8-f/2.8, ISO 100-400, shutter 1/200 s or faster.",
                     FILM: "ISO 400, f/2.8-f/4, 1/125 s."},
    },
    "Architecture": {
        "themes": ["Leading lines", "Symmetry and repetition", "Details and textures"],
        "challenge": ["Find three different ways to frame one doorway or arch: wide, symmetrical and a detail."],
        "gear": {PHONE: ["Phone with 0.5x ultra-wide lens", "Mini tripod (optional)", "Microfibre cloth"],
                 CAMERA: ["16-35mm wide-angle lens", "Lightweight tripod", "Microfibre cloth"],
                 FILM: ["28mm or 35mm lens", "ISO 200 film", "Light meter or a meter app"]},
        "tips": {PHONE: ["Turn on the grid and keep verticals straight.", "Use the 0.5x lens for tight interiors, but keep subjects away from the edges to avoid distortion.", "Shoot at golden hour for warm stone."],
                 CAMERA: ["Keep the camera level to avoid converging verticals.", "Stop down for front-to-back sharpness.", "Shoot at golden hour for warm stone."],
                 FILM: ["Keep the camera level.", "Stop down for sharpness.", "Meter for the highlights on bright walls."]},
        "settings": {PHONE: "Auto with grid on; tap to focus and lower exposure slightly on bright walls.",
                     CAMERA: "Aperture priority f/8-f/11, ISO 100-200, tripod if the shutter is slow.",
                     FILM: "ISO 200, f/8-f/11, adjust shutter by meter."},
    },
    "Travel": {
        "themes": ["Local life", "Food and markets", "Landmarks, differently"],
        "challenge": ["Tell a story of the place in five frames: wide, medium, detail, portrait and a moment."],
        "gear": {PHONE: ["Phone with power bank", "Light cleaning cloth", "Cross-body bag"],
                 CAMERA: ["24-105mm versatile zoom", "Spare battery and card", "Light cross-body bag"],
                 FILM: ["35mm lens", "Enough film for the whole walk", "Light bag"]},
        "tips": {PHONE: ["Capture establishing shots first, then details.", "Shoot vertically and horizontally.", "Respect local customs when photographing people."],
                 CAMERA: ["Capture establishing shots first, then details.", "One versatile lens beats a heavy bag.", "Respect local customs when photographing people."],
                 FILM: ["Plan your frames: wide, medium and detail.", "One lens keeps you light.", "Respect local customs when photographing people."]},
        "settings": {PHONE: "Auto mode; use HDR in contrasty light.",
                     CAMERA: "Aperture priority f/5.6-f/8, auto ISO with a limit of 1600.",
                     FILM: "ISO 400 film is flexible across all light."},
    },
    "Night": {
        "themes": ["Neon and reflections", "Light trails", "Silhouettes against lit backgrounds"],
        "challenge": ["Find three different light colours in one street and put them in one frame."],
        "gear": {PHONE: ["Phone with Night mode", "Mini tripod or something steady to lean on", "Power bank (cold and night mode drain batteries)"],
                 CAMERA: ["Fast prime lens (f/1.8-f/2.8)", "Lightweight tripod", "Spare battery"],
                 FILM: ["Fast lens", "ISO 800 or 1600 film", "Small tripod"]},
        "tips": {PHONE: ["Use Night mode and hold still for the full capture.", "Brace the phone against a wall or railing.", "Tap on a bright area to avoid blown-out lights, then lift the shadows.", "Wipe the lens: smudges turn into glare at night."],
                 CAMERA: ["Use a tripod or brace the camera for slow shutters.", "Shoot RAW so you can fix white balance later.", "Focus on a light source, then recompose."],
                 FILM: ["Use a tripod and a cable release for long exposures.", "Bracket your exposures.", "Choose a fast film."]},
        "settings": {PHONE: "Night mode on; keep the exposure time the phone suggests; use a timer to avoid shake.",
                     CAMERA: "Manual or aperture priority f/1.8-f/4, ISO 800-3200, shutter 1/60 s handheld or longer on a tripod.",
                     FILM: "ISO 800-1600, widest aperture, 1/30 s or use a tripod."},
    },
    "Landscape": {
        "themes": ["Layers of depth", "Light and weather", "Foreground interest"],
        "challenge": ["Compose three frames with a clear foreground, middle ground and background."],
        "gear": {PHONE: ["Phone with a clean lens", "Mini tripod", "Power bank"],
                 CAMERA: ["16-35mm wide-angle lens", "Sturdy tripod", "Polariser filter (optional)"],
                 FILM: ["28mm wide lens", "ISO 100-200 film", "Tripod"]},
        "tips": {PHONE: ["Add a foreground to give a sense of depth.", "Keep the horizon level.", "Use HDR for bright skies."],
                 CAMERA: ["Add a foreground to give depth.", "Use a small aperture for front-to-back sharpness.", "Keep the horizon level."],
                 FILM: ["Add a foreground to give depth.", "Use a small aperture.", "Meter for the sky highlights."]},
        "settings": {PHONE: "HDR on; tap on the sky and lower exposure slightly.",
                     CAMERA: "Aperture priority f/8-f/11, ISO 100, tripod.",
                     FILM: "ISO 100-200, f/11, tripod."},
    },
}

TIME_TIPS = {
    "night": {PHONE: "It will be dark: switch on Night mode, steady the phone, and bring a power bank.",
              CAMERA: "It will be dark: bring a tripod and a fast lens, and expect ISO 1600+.",
              FILM: "It will be dark: bring fast film (ISO 800+) and a tripod."},
    "golden hour": {PHONE: "Golden-hour light is soft and warm: shoot toward the light for glowing edges.",
                    CAMERA: "Golden-hour light is soft and warm: try backlight, and watch your highlights.",
                    FILM: "Golden-hour light is warm: film loves it. Meter for the shadows."},
    "daylight": {PHONE: "Bright daylight can be harsh: use shade or lower the exposure to protect highlights.",
                 CAMERA: "Bright daylight can be harsh: use open shade or a polariser, and stop down.",
                 FILM: "Bright daylight is easy for film: ISO 200-400 at f/8 will do."},
}

LEVEL_NOTES = {
    "Beginner": "Keep it simple: use auto or aperture-priority and focus on composition over settings.",
    "Intermediate": "Try one manual control per walk (aperture or shutter) and see how it changes the frame.",
    "Advanced": "Challenge yourself: shoot a cohesive series rather than single frames.",
    "Professional": "Consider mentoring a beginner on the walk and sharing your workflow.",
}


def recommend_equipment(style: str, cam_class: str, when: str, lens_details: str = "") -> list[str]:
    items = list(KB[style]["gear"][cam_class])
    if when == "night" and cam_class != PHONE and "tripod" not in " ".join(items).lower():
        items.append("Lightweight tripod")
    if lens_details and cam_class != PHONE:
        items.insert(0, f"Your lenses ({lens_details}): pick the one closest to the suggested focal length")
    return items


def generate_shooting_tips(style: str, cam_class: str, when: str, experience: str) -> dict:
    kb = KB[style]
    return {
        "tips": [*kb["tips"][cam_class], TIME_TIPS[when][cam_class], LEVEL_NOTES.get(experience, LEVEL_NOTES["Beginner"])],
        "settings": kb["settings"][cam_class],
    }


def recommend_photography_themes(style: str, experience: str) -> list[str]:
    themes = list(KB[style]["themes"])
    return themes[:2] if experience == "Beginner" else themes


def daily_challenge(style: str, today: date | None = None) -> str:
    options = KB[style]["challenge"]
    return options[(today or date.today()).toordinal() % len(options)]
