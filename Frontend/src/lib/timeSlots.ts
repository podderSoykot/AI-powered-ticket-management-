export type TimeSlotOption = { value: string; label: string };

/** 24h clock options for `<select>` (default: every 15 minutes). */
export function buildTimeSlotOptions(stepMinutes = 15): TimeSlotOption[] {
  const opts: TimeSlotOption[] = [];
  for (let total = 0; total < 24 * 60; total += stepMinutes) {
    const h = Math.floor(total / 60);
    const m = total % 60;
    const value = `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
    const h12 = h % 12 === 0 ? 12 : h % 12;
    const ap = h < 12 ? "AM" : "PM";
    opts.push({
      value,
      label: `${value} (${h12}:${String(m).padStart(2, "0")} ${ap})`,
    });
  }
  return opts;
}

export const TIME_SLOT_OPTIONS = buildTimeSlotOptions();

/** First 15-minute slot strictly after `hhmm` (e.g. `"14:30"`); undefined if none (e.g. after `23:45`). */
export function firstTimeSlotAfter(hhmm: string): string | undefined {
  return TIME_SLOT_OPTIONS.map((o) => o.value).find((t) => t > hhmm);
}
