import { TIME_SLOT_OPTIONS } from "./timeSlots";

/** Convert `<input type="datetime-local">` value to ISO string for the API. */
export function localDateTimeToIso(value: string): string {
  if (!value.trim()) return value;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toISOString();
}

/** Combine HTML `date` + `time` (HH:mm) into an ISO string for the API. */
export function combineLocalDateAndTimeToIso(date: string, time: string): string {
  const d = date.trim();
  const t = time.trim();
  if (!d || !t) return "";
  const normalizedTime = t.length === 5 ? `${t}:00` : t;
  return localDateTimeToIso(`${d}T${normalizedTime}`);
}

/** Add calendar days to a `YYYY-MM-DD` string (local date, no TZ shift). */
export function addDaysToYmd(ymd: string, delta: number): string {
  const [y, mo, d] = ymd.split("-").map(Number);
  const dt = new Date(y, mo - 1, d + delta);
  const yyyy = dt.getFullYear();
  const mm = String(dt.getMonth() + 1).padStart(2, "0");
  const dd = String(dt.getDate()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd}`;
}

export function isArrivalAfterDeparture(departsIso: string, arrivesIso: string): boolean {
  return new Date(arrivesIso) > new Date(departsIso);
}

/**
 * Split an API ISO datetime into local `YYYY-MM-DD` and the closest 15-minute `HH:mm`
 * slot (for {@link TimeSelectField}).
 */
export function splitIsoToLocalDateAndTimeSlot(iso: string): { date: string; time: string } {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return { date: "", time: "" };
  const y = d.getFullYear();
  const mo = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  const date = `${y}-${mo}-${day}`;
  const totalMin = d.getHours() * 60 + d.getMinutes();
  let best = TIME_SLOT_OPTIONS[0]?.value ?? "00:00";
  let bestDiff = Infinity;
  for (const { value: v } of TIME_SLOT_OPTIONS) {
    const [h, m] = v.split(":").map(Number);
    const slotMin = h * 60 + m;
    const diff = Math.abs(slotMin - totalMin);
    if (diff < bestDiff) {
      bestDiff = diff;
      best = v;
    }
  }
  return { date, time: best };
}
