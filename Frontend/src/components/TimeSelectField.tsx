import { TIME_SLOT_OPTIONS } from "../lib/timeSlots";

type Props = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
  placeholderOption?: string;
};

/** Time as a dropdown (15-minute steps) instead of a free-form time input. */
export function TimeSelectField({
  label,
  value,
  onChange,
  required,
  placeholderOption = "Select time…",
}: Props) {
  return (
    <label>
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        required={required}
        className="time-select"
      >
        <option value="" disabled={!!required}>
          {placeholderOption}
        </option>
        {TIME_SLOT_OPTIONS.map(({ value: v, label: lab }) => (
          <option key={v} value={v}>
            {lab}
          </option>
        ))}
      </select>
    </label>
  );
}
