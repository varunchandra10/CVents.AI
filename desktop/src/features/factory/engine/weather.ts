import { AtmosphericWeights, ClimateMode, LiveWeatherData } from "./types";

export interface PresetArea {
  name: string;
  lat: number;
  lon: number;
  tz: string;
}

export const PRESET_AREAS: PresetArea[] = [
  { name: "Hyderabad, India", lat: 17.385, lon: 78.4867, tz: "Asia/Kolkata" },
  { name: "Bangalore, India", lat: 12.9716, lon: 77.5946, tz: "Asia/Kolkata" },
  { name: "London, UK", lat: 51.5074, lon: -0.1278, tz: "Europe/London" },
  { name: "Tokyo, Japan", lat: 35.6762, lon: 139.6503, tz: "Asia/Tokyo" },
  { name: "New York, USA", lat: 40.7128, lon: -74.006, tz: "America/New_York" },
  { name: "San Francisco, USA", lat: 37.7749, lon: -122.4194, tz: "America/Los_Angeles" },
];

export function parseHex(hex: string): [number, number, number] {
  const clean = hex.replace("#", "");
  const num = parseInt(clean, 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

export function blendColors(
  cDawn: string,
  cDay: string,
  cDusk: string,
  cNight: string,
  wDawn: number,
  wDay: number,
  wDusk: number,
  wNight: number
): string {
  const [r1, g1, b1] = parseHex(cDawn);
  const [r2, g2, b2] = parseHex(cDay);
  const [r3, g3, b3] = parseHex(cDusk);
  const [r4, g4, b4] = parseHex(cNight);

  const r = Math.round(r1 * wDawn + r2 * wDay + r3 * wDusk + r4 * wNight);
  const g = Math.round(g1 * wDawn + g2 * wDay + g3 * wDusk + g4 * wNight);
  const b = Math.round(b1 * wDawn + b2 * wDay + b3 * wDusk + b4 * wNight);

  return `rgb(${r}, ${g}, ${b})`;
}

export function getAtmosphericWeights(hour: number, climate: ClimateMode): AtmosphericWeights {
  if (climate === "DAWN") return { dawn: 1.0, day: 0.0, dusk: 0.0, night: 0.0 };
  if (climate === "DAY") return { dawn: 0.0, day: 1.0, dusk: 0.0, night: 0.0 };
  if (climate === "DUSK") return { dawn: 0.0, day: 0.0, dusk: 1.0, night: 0.0 };
  if (climate === "NIGHT") return { dawn: 0.0, day: 0.0, dusk: 0.0, night: 1.0 };
  if (climate === "RAIN") return { dawn: 0.0, day: 0.35, dusk: 0.35, night: 0.3 };

  // Smooth cyclic 24-hour sinusoidal wave curve
  let dawn = 0, day = 0, dusk = 0, night = 0;

  if (hour >= 4.5 && hour < 7.5) {
    const t = (hour - 4.5) / 3.0;
    dawn = Math.sin(t * Math.PI);
    night = Math.max(0, 1.0 - t * 1.5);
    day = Math.max(0, t * 1.2 - 0.2);
  } else if (hour >= 7.5 && hour < 17.0) {
    day = 1.0;
    dawn = Math.max(0, 1.0 - (hour - 7.5) / 2.0) * 0.3;
  } else if (hour >= 17.0 && hour < 20.0) {
    const t = (hour - 17.0) / 3.0;
    dusk = Math.sin(t * Math.PI);
    day = Math.max(0, 1.0 - t * 1.4);
    night = Math.max(0, t * 1.3 - 0.3);
  } else {
    night = 1.0;
    if (hour >= 20.0 && hour < 22.0) {
      dusk = (22.0 - hour) / 2.0 * 0.3;
    }
  }

  const sum = dawn + day + dusk + night || 1.0;
  return { dawn: dawn / sum, day: day / sum, dusk: dusk / sum, night: night / sum };
}

export async function fetchOpenMeteoWeather(lat: number, lon: number, areaName: string): Promise<LiveWeatherData> {
  const url = `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,weather_code,is_day&timezone=auto`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Weather fetch failed: ${res.statusText}`);
  const data = await res.json();
  const current = data.current;

  // Compute local area solar time
  const now = new Date();
  const utcMins = now.getUTCHours() * 60 + now.getUTCMinutes();
  const offsetMins = (data.utc_offset_seconds || 0) / 60;
  const localTotalMins = (utcMins + offsetMins + 1440) % 1440;
  const simHour = localTotalMins / 60;

  const hr = Math.floor(simHour);
  const mn = Math.floor((simHour - hr) * 60);
  const timeString = `${String(hr).padStart(2, "0")}:${String(mn).padStart(2, "0")}`;

  return {
    areaName,
    temperatureC: Math.round(current.temperature_2m),
    weatherCode: current.weather_code,
    isDay: Boolean(current.is_day),
    simHour,
    timeString,
    latitude: lat,
    longitude: lon,
  };
}
