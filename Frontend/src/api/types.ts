export type TripListItem = {
  id: number;
  bus_name: string;
  bus_number: string;
  license_number: string;
  bus_type: string;
  total_seats: number;
  origin: string;
  destination: string;
  stops: string[] | null;
  /** Ordered waypoints: origin, intermediate stops, destination */
  path: string[];
  departs_at: string;
  arrives_at: string;
  /** Departure clock time (HH:MM:SS), same instant as departs_at */
  start_time: string;
  ticket_price: string;
  available_seats: number;
};

export type TripSeatCell = { seat_number: number; status: string };
export type SeatRow = { left: TripSeatCell[]; right: TripSeatCell[] };
export type TripSeatMapOut = {
  trip_id: number;
  bus_name: string;
  bus_number: string;
  license_number: string;
  bus_type: string;
  total_seats: number;
  rows: SeatRow[];
};

export type TripDetailOut = TripListItem & { seat_map: TripSeatMapOut };

export type BookingLineOut = {
  seat_number: number;
  passenger_name: string;
  passenger_phone: string;
  passenger_email: string | null;
};

export type BookingOut = {
  id: number;
  ticket_code: string;
  trip_id: number;
  total_amount: string;
  payment_method: string;
  payment_status: string;
  boarding_stop?: string | null;
  alight_stop?: string | null;
  created_at: string;
  lines: BookingLineOut[];
};

export type UserOut = {
  id: number;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
};

export type TokenResponse = { access_token: string; token_type: string };

export type BookingCreatePayload = {
  trip_id: number;
  passengers: Array<{
    seat_number: number;
    passenger_name: string;
    passenger_phone: string;
    passenger_email?: string | null;
  }>;
  payment_method?: string;
  payment_status?: string;
  /** Optional: both required together — must appear on the trip `path` in order */
  boarding_stop?: string | null;
  alight_stop?: string | null;
};

export type DashboardResponse = {
  total_tickets: number;
  open_tickets: number;
  high_priority_tickets: number;
  users: { total: number; admins: number; agents: number; customers: number };
  transport: {
    buses: number;
    routes: number;
    trips: number;
    upcoming_trips: number;
    bookings: number;
    bookings_last_7_days: number;
    total_revenue_bdt: number;
  };
};

export type BusOut = {
  id: number;
  name: string;
  bus_number: string;
  license_number: string;
  bus_type: string;
  total_seats: number;
  created_at: string;
};

export type RouteOut = {
  id: number;
  origin: string;
  destination: string;
  stops: string[] | null;
  created_at: string;
};

export type BusWithScheduleOut = {
  bus: BusOut;
  route: RouteOut;
  trip: TripListItem;
};

export type BookingAdminRow = {
  id: number;
  ticket_code: string;
  trip_id: number;
  user_id: number;
  user_email: string;
  bus_name: string;
  bus_number: string;
  license_number: string;
  route_label: string;
  segment_label?: string | null;
  departs_at: string;
  start_time: string;
  total_amount: string;
  payment_method: string;
  payment_status: string;
  seat_count: number;
  created_at: string;
};

export type BookingAdminListResponse = {
  items: BookingAdminRow[];
  total: number;
  limit: number;
  offset: number;
};
