export type Walk = {
  id: string;
  title: string;
  city: string;
  area: string;
  category: string;
  level: "Beginner" | "Intermediate" | "Advanced";
  price: number;
  date: string;
  time: string;
  spots: number;
  theme: string;
};

// Sample data for the UI stage. Replaced by the events table in the database stage.
export const sampleWalks: Walk[] = [
  { id: "w1", title: "Street Photography", city: "Bangalore", area: "Indiranagar", category: "Street", level: "Beginner", price: 0, date: "2026-11-30", time: "5:30 PM", spots: 8, theme: "walk-neon" },
  { id: "w2", title: "Morning Markets", city: "Bangalore", area: "KR Market", category: "Travel", level: "Beginner", price: 299, date: "2026-12-01", time: "7:00 AM", spots: 12, theme: "walk-market" },
  { id: "w3", title: "Fort at Golden Hour", city: "Hyderabad", area: "Golconda Fort", category: "Architecture", level: "Intermediate", price: 499, date: "2026-12-05", time: "4:30 PM", spots: 6, theme: "walk-fort" },
  { id: "w4", title: "Monsoon Lakes", city: "Pune", area: "Pashan Lake", category: "Nature", level: "Intermediate", price: 0, date: "2026-12-07", time: "6:15 AM", spots: 10, theme: "walk-monsoon" },
  { id: "w5", title: "Old Delhi Lanes", city: "Delhi", area: "Chandni Chowk", category: "Street", level: "Advanced", price: 699, date: "2026-12-08", time: "8:00 AM", spots: 5, theme: "walk-market" },
  { id: "w6", title: "Marine Drive After Dark", city: "Mumbai", area: "Marine Drive", category: "Night", level: "Intermediate", price: 399, date: "2026-12-12", time: "7:30 PM", spots: 9, theme: "walk-neon" },
  { id: "w7", title: "Temple Light Study", city: "Chennai", area: "Mylapore", category: "Architecture", level: "Beginner", price: 0, date: "2026-12-14", time: "6:00 AM", spots: 14, theme: "walk-fort" },
  { id: "w8", title: "Portraits in the Park", city: "Bangalore", area: "Cubbon Park", category: "Portrait", level: "Beginner", price: 199, date: "2026-12-15", time: "9:00 AM", spots: 7, theme: "walk-monsoon" },
];

export type WalkDetails = {
  summary: string;
  meetingPoint: string;
  duration: string;
  host: string;
  bring: string[];
  plan: string[];
};

// Sample details for the UI stage; replaced by the events table later.
export const walkDetails: Record<string, WalkDetails> = {
  w1: { summary: "Chase neon signs, reflections and late-evening street characters as Indiranagar lights up.", meetingPoint: "12th Main Metro exit, Indiranagar", duration: "2.5 hours", host: "Asha R.", bring: ["Any camera or phone", "Comfortable shoes", "Water"], plan: ["Meet and warm-up exercise", "Golden-hour street frames", "Neon after dusk", "Share favourites"] },
  w2: { summary: "A sensory early-morning walk through flower, fruit and vegetable stalls.", meetingPoint: "KR Market main gate", duration: "2 hours", host: "Ravi K.", bring: ["Small bag", "Prime lens if you have one", "Cash for tea"], plan: ["Introductions", "Market stalls and portraits (ask permission)", "Tea and photo review"] },
  w3: { summary: "Study stone, arches and warm light at one of Hyderabad's great forts.", meetingPoint: "Golconda Fort ticket counter", duration: "3 hours", host: "Meera S.", bring: ["Wide-angle lens", "Entry ticket", "Hat and water"], plan: ["Composition basics", "Fort walk-through", "Golden-hour frames"] },
  w4: { summary: "Mist, reflections and birdlife around the lake at sunrise.", meetingPoint: "Pashan Lake entrance", duration: "2.5 hours", host: "Nikhil D.", bring: ["Telephoto if available", "Rain cover", "Light jacket"], plan: ["Sunrise shooting", "Reflections and patterns", "Review session"] },
  w5: { summary: "An advanced walk through dense lanes, focusing on layers, light shafts and candid moments.", meetingPoint: "Chandni Chowk Metro, Gate 2", duration: "3 hours", host: "Imran Q.", bring: ["Compact camera", "Secure bag", "Experience with street shooting"], plan: ["Etiquette briefing", "Lane exploration", "Critique round"] },
  w6: { summary: "Long exposures and city lights along the curve of Marine Drive.", meetingPoint: "Marine Drive near Charni Road station", duration: "2.5 hours", host: "Priya N.", bring: ["Tripod", "Camera with manual mode", "Light jacket"], plan: ["Night exposure basics", "Long-exposure practice", "Share results"] },
  w7: { summary: "Learn to read soft morning light on carved stone and colourful gopurams.", meetingPoint: "Kapaleeshwarar Temple east gate", duration: "2 hours", host: "Lakshmi V.", bring: ["Any camera", "Modest clothing", "Water"], plan: ["Light and shadow intro", "Temple precinct walk", "Quick feedback"] },
  w8: { summary: "Relaxed portrait practice using natural light, with partners swapping roles.", meetingPoint: "Cubbon Park bandstand", duration: "2 hours", host: "Sana M.", bring: ["Camera or phone", "A friendly attitude"], plan: ["Posing and light basics", "Partner portraits", "Review and tips"] },
};

export const walkCities = ["Bangalore", "Hyderabad", "Chennai", "Mumbai", "Delhi", "Pune"];
export const walkCategories = ["Street", "Nature", "Portrait", "Architecture", "Travel", "Night"];
export const walkLevels = ["Beginner", "Intermediate", "Advanced"];
