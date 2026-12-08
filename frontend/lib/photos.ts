// Real photos live in public/photos/<city>/. No photo is shown in two places (except a homepage featured walk
// and its own event): every seeded event and homepage slot has its own photo, and new events only draw from
// the photos nobody else uses.

type Pick = { title: string; location: string; city: string; style?: string; id?: number; is_sample?: boolean; image?: string | null };

const url = (key: string) => `/photos/${key}.jpg`;

export const walkPhotos = {
  group: url("walks/group-heritage-lane"),
  guide: url("walks/guide-hilltop"),
  circle: url("walks/camera-circle"),
  silhouette: url("walks/photographer-silhouette"),
};

export const stylePhotos: Record<string, string> = {
  Street: url("hyderabad/old-city-market"),
  Nature: url("pune/western-ghats"),
  Architecture: url("mumbai/cst"),
  Portrait: url("hyderabad/tailor-shop"),
};

export const featuredPhotos = {
  // Same walk as the seeded "Street Photography" event, so it shares that event's photo.
  bangaloreStreet: url("bangalore/street-photo"),
  hyderabadPalace: url("hyderabad/chowmahalla-palace"),
  mumbaiHeritage: url("mumbai/heritage-building-bus"),
};

// Tall subjects whose tops would be cropped off in wide frames; vertical focus as a CSS object-position.
export const photoFocus: Record<string, string> = {
  [url("chennai/kapaleeshwarar-gopuram")]: "center 0%",
  [url("bangalore/vidhana-soudha")]: "center 25%",
  [url("delhi/lodhi-garden")]: "center 35%",
};

// Seeded events, matched on title + meeting point (only within the event's own city).
const eventLandmarks: [RegExp, string][] = [
  [/street photography|indiranagar/i, "bangalore/street-photo"],
  [/kr market|morning markets/i, "bangalore/kr-market-flowers"],
  [/cubbon park|portraits in the park/i, "bangalore/cubbon-park"],
  [/lalbagh/i, "bangalore/lalbagh-lotus"],
  [/vidhana soudha/i, "bangalore/vidhana-soudha"],
  [/golconda/i, "hyderabad/golconda-fort"],
  [/charminar/i, "hyderabad/charminar-lane"],
  [/hussain sagar|necklace road/i, "hyderabad/hussain-sagar"],
  [/durgam cheruvu/i, "hyderabad/lake-egrets"],
  [/kapaleeshwar|temple light/i, "chennai/kapaleeshwarar-gopuram"],
  [/marina/i, "chennai/beach-boats"],
  [/besant nagar|elliot/i, "chennai/elliots-beach"],
  [/pulicat/i, "chennai/pulicat-flamingos"],
  [/marine drive/i, "mumbai/marine-drive-night"],
  [/colaba/i, "mumbai/fort-double-decker"],
  [/dhobi ghat|mahalaxmi/i, "mumbai/dhobi-ghat"],
  [/bandra/i, "mumbai/bandra-mural"],
  [/chandni chowk|old delhi/i, "delhi/old-delhi-lane"],
  [/humayun/i, "delhi/humayun-tomb-dome"],
  [/lodhi/i, "delhi/lodhi-garden"],
  [/india gate|kartavya/i, "delhi/india-gate-night"],
  [/pashan|monsoon lakes/i, "pune/pashan-lake"],
  [/shaniwar wada/i, "pune/heritage-wada"],
  [/sinhagad/i, "pune/sinhagad-fort"],
];

// Photos not used anywhere else, tagged with the styles they suit. New events pick from these.
const spare: Record<string, [string, string[]][]> = {
  bangalore: [
    ["bangalore/market-portrait", ["Portrait", "Street"]],
    ["bangalore/street-porter", ["Portrait", "Street", "Travel"]],
    ["bangalore/market-awnings", ["Street", "Travel"]],
    ["bangalore/birds-rooftop", ["Wildlife", "Nature"]],
    ["bangalore/blossom-trees", ["Nature", "Landscape"]],
    ["bangalore/palace", ["Architecture", "Travel"]],
    ["bangalore/market-oranges", ["Travel", "Street"]],
    ["bangalore/betel-leaves", ["Travel", "Street"]],
    ["bangalore/market-apples", ["Travel", "Street"]],
  ],
  hyderabad: [
    ["hyderabad/minaret", ["Architecture"]],
    ["hyderabad/old-city-photographer", ["Street", "Travel", "Portrait"]],
    ["hyderabad/skyline", ["Night", "Landscape"]],
    ["hyderabad/durgam-cheruvu-bridge", ["Landscape", "Nature", "Night"]],
  ],
  chennai: [
    ["chennai/shore-temple", ["Architecture", "Travel"]],
    ["chennai/fishing-harbour", ["Street", "Portrait", "Travel"]],
    ["chennai/mahabalipuram-carvings", ["Architecture", "Travel"]],
    ["chennai/high-court-domes", ["Architecture"]],
    ["chennai/central-station-bw", ["Street", "Night"]],
    ["chennai/central-station-train", ["Travel", "Street"]],
  ],
  mumbai: [
    ["mumbai/cst-bw", ["Architecture", "Night"]],
    ["mumbai/evening-street-cricket", ["Street", "Portrait", "Landscape"]],
    ["mumbai/rainy-street-bw", ["Street", "Travel"]],
    ["mumbai/old-street-light", ["Street", "Night"]],
    ["mumbai/mosque-minarets", ["Architecture", "Street", "Travel"]],
  ],
  delhi: [
    ["delhi/red-fort", ["Architecture", "Travel"]],
    ["delhi/safdarjung-tomb", ["Architecture", "Nature"]],
    ["delhi/street-food-vendor", ["Portrait", "Street", "Travel"]],
    ["delhi/old-delhi-shop", ["Street", "Portrait"]],
    ["delhi/rashtrapati-bhavan", ["Architecture", "Landscape"]],
  ],
  pune: [
    ["pune/monsoon-skyline", ["Nature", "Landscape"]],
    ["pune/hillside-dusk", ["Nature", "Landscape", "Night"]],
    ["pune/misty-fort", ["Landscape", "Nature", "Travel"]],
    ["pune/city-bus", ["Street", "Portrait"]],
  ],
};

export function eventPhoto(event: Pick): string {
  // The host's cover photo (picked by the Event Planner or uploaded) wins.
  if (event.image) return event.image;
  const city = event.city.toLowerCase();
  const text = `${event.title} ${event.location}`;
  // Sample events own their landmark photo; a user-created event at the same place takes a spare one.
  const landmark = event.is_sample !== false && eventLandmarks.find(([pattern, key]) => key.startsWith(city + "/") && pattern.test(text));
  if (landmark) return url(landmark[1]);
  const pool = spare[city] ?? Object.values(spare).flat();
  const matching = pool.filter(([, styles]) => styles.includes(event.style ?? ""));
  const choices = matching.length ? matching : pool;
  return url(choices[(event.id ?? 0) % choices.length][0]);
}
