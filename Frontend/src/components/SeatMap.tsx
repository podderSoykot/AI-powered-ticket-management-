import type { TripSeatMapOut } from "../api/types";

type Props = {
  seatMap: TripSeatMapOut;
  selected: Set<number>;
  onToggle: (seatNumber: number) => void;
};

export function SeatMap({ seatMap, selected, onToggle }: Props) {
  return (
    <div className="seat-map">
      <div className="seat-map-legend">
        <span>
          <i className="dot avail" /> Available
        </span>
        <span>
          <i className="dot taken" /> Booked
        </span>
        <span>
          <i className="dot hold" /> Reserved
        </span>
        <span>
          <i className="dot pick" /> Selected
        </span>
      </div>
      <div className="bus-frame">
        <p className="muted small" style={{ margin: "0 0 0.5rem" }}>
          Bus {seatMap.bus_number} · Licence {seatMap.license_number}
        </p>
        <div className="aisle-label">Aisle</div>
        {seatMap.rows.map((row, ri) => (
          <div key={ri} className="seat-row">
            <div className="seat-pair">
              {row.left.map((c) => (
                <SeatButton
                  key={c.seat_number}
                  cell={c}
                  selected={selected.has(c.seat_number)}
                  onToggle={onToggle}
                />
              ))}
            </div>
            <div className="aisle-gap" />
            <div className="seat-pair">
              {row.right.map((c) => (
                <SeatButton
                  key={c.seat_number}
                  cell={c}
                  selected={selected.has(c.seat_number)}
                  onToggle={onToggle}
                />
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function SeatButton({
  cell,
  selected,
  onToggle,
}: {
  cell: { seat_number: number; status: string };
  selected: boolean;
  onToggle: (n: number) => void;
}) {
  const canPick = cell.status === "available";
  const cls = [
    "seat-btn",
    cell.status,
    selected ? "picked" : "",
    canPick ? "" : "disabled",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button
      type="button"
      className={cls}
      disabled={!canPick && !selected}
      title={`Seat ${cell.status}`}
      onClick={() => {
        if (canPick || selected) onToggle(cell.seat_number);
      }}
    >
      {cell.seat_number}
    </button>
  );
}
