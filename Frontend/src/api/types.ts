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
  sold_by_user_id?: number | null;
  agent_commission_bdt?: string | null;
  created_at: string;
  lines: BookingLineOut[];
};

/** GET /transport/bookings/me — includes trip + passenger summary for My bookings. */
export type BookingMeOut = BookingOut & {
  customer_name: string;
  customer_phone: string;
  customer_email: string | null;
  route_label: string;
  bus_name: string;
  /** Fleet / course bus number */
  bus_number: string;
  license_number: string;
  departs_at: string;
  arrives_at: string;
  start_time: string;
  /** YYYY-MM-DD */
  travel_date: string;
};

export type TicketOut = {
  ticket_code: string;
  bus_name: string;
  bus_number: string;
  license_number: string;
  seat_numbers: number[];
  departs_at: string;
  arrives_at: string;
  route_label: string;
  segment_label?: string | null;
  passengers: BookingLineOut[];
  total_amount: string;
  payment_method: string;
  payment_status: string;
  /** Booking owner profile photo (print / display). */
  buyer_avatar_url?: string | null;
  qr_payload: string;
  start_time: string;
  agent_commission_bdt?: string | null;
};

export type AgentCashConfirmOut = {
  ticket: TicketOut;
  agent_commission_bdt: string;
};

export type CommissionPayoutStatus = "pending" | "paid" | "rejected";

export type CommissionPayoutRequestOut = {
  id: number;
  amount_bdt: string;
  agent_note: string | null;
  status: CommissionPayoutStatus;
  admin_note: string | null;
  created_at: string;
  resolved_at: string | null;
};

export type AgentCommissionAccountOut = {
  total_earned_bdt: string;
  reserved_bdt: string;
  available_bdt: string;
  requests: CommissionPayoutRequestOut[];
};

export type AdminCommissionPayoutRequestRow = CommissionPayoutRequestOut & {
  agent_user_id: number;
  agent_email: string;
  agent_full_name: string;
};

export type AgentProfileOut = {
  profile_image_url: string;
  national_id: string;
  date_of_birth: string;
  voter_id: string;
  area: string;
  thana: string;
  post_office: string;
  mobile_number: string;
};

/** Paginated list envelope (tickets, users, admin transport lists). */
export type OffsetPage<T> = {
  items: T[];
  total: number;
  limit: number;
  offset: number;
};

/** PATCH /admin/users/{id} — include at least one field. */
export type UserAdminUpdatePayload = {
  email?: string;
  full_name?: string;
  password?: string;
  agent_profile?: Partial<AgentProfileOut>;
};

export type UserOut = {
  id: number;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
  /** Public URL path for profile photo (tickets, profile page). */
  avatar_url?: string | null;
  agent_profile?: AgentProfileOut | null;
};

/** PATCH /users/me — at least one field. */
export type UserSelfUpdatePayload = {
  email?: string;
  full_name?: string;
  password?: string;
};

export type TokenResponse = { access_token: string; token_type: string };

export type AgentWalkInBuyerPayload = {
  full_name: string;
  phone: string;
  email: string;
};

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
  /** Optional: existing customer id (admin, or agent if not using ``walk_in_buyer``). */
  buyer_user_id?: number;
  /** Agent counter: passenger name, phone, Gmail — finds or creates a customer account. */
  walk_in_buyer?: AgentWalkInBuyerPayload;
  /** Optional: both required together — must appear on the trip `path` in order */
  boarding_stop?: string | null;
  alight_stop?: string | null;
};

export type DashboardResponse = {
  total_tickets: number;
  open_tickets: number;
  high_priority_tickets: number;
  /** AI-routed support ticket counts (``unclassified`` / ``unknown`` = legacy rows). */
  ticket_insights?: {
    by_department: Record<string, number>;
    by_sentiment: Record<string, number>;
  };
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
