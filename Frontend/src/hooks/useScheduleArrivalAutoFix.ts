import { useEffect } from "react";
import { addDaysToYmd } from "../lib/datetime";
import { firstTimeSlotAfter } from "../lib/timeSlots";

/**
 * Keeps arrival date/time from being accidentally before departure when using
 * separate date + time dropdowns (e.g. bump arrival date or next time slot).
 */
export function useScheduleArrivalAutoFix(
  departsDate: string,
  departsTime: string,
  arrivesDate: string,
  arrivesTime: string,
  setArrivesDate: (v: string) => void,
  setArrivesTime: (v: string) => void
): void {
  useEffect(() => {
    if (!departsDate || !arrivesDate) return;
    if (arrivesDate < departsDate) {
      setArrivesDate(departsDate);
    }
  }, [departsDate, arrivesDate, setArrivesDate]);

  useEffect(() => {
    if (!departsDate || !arrivesDate || departsDate !== arrivesDate) return;
    if (!departsTime || !arrivesTime) return;
    if (arrivesTime <= departsTime) {
      const next = firstTimeSlotAfter(departsTime);
      if (next) setArrivesTime(next);
      else {
        setArrivesDate(addDaysToYmd(departsDate, 1));
        setArrivesTime("00:00");
      }
    }
  }, [departsDate, departsTime, arrivesDate, arrivesTime, setArrivesDate, setArrivesTime]);
}
