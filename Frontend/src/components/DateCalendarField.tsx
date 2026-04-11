import { useRef } from "react";

type Props = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
  min?: string;
  max?: string;
};

/** Native date field plus a button that opens the browser calendar (`showPicker` / click fallback). */
export function DateCalendarField({ label, value, onChange, required, min, max }: Props) {
  const ref = useRef<HTMLInputElement>(null);

  function openCalendar() {
    const el = ref.current;
    if (!el) return;
    const anyEl = el as HTMLInputElement & { showPicker?: () => void };
    if (typeof anyEl.showPicker === "function") {
      try {
        anyEl.showPicker();
        return;
      } catch {
        /* Safari may throw if not user gesture — fall through */
      }
    }
    el.focus();
    el.click();
  }

  return (
    <label>
      {label}
      <div className="date-input-row">
        <input
          ref={ref}
          type="date"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          required={required}
          min={min}
          max={max}
        />
        <button type="button" className="btn ghost small calendar-open-btn" onClick={openCalendar}>
          Calendar
        </button>
      </div>
    </label>
  );
}
