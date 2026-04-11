/**
 * Common stops for search autocomplete (users can still type any stop the API accepts).
 * Order is not critical — browser datalist shows matches as the user types.
 */
export const STOP_SUGGESTIONS: readonly string[] = [
  "Barisal",
  "Bogura",
  "Chattogram",
  "Chittagong",
  "Comilla",
  "Cox's Bazar",
  "Dhaka",
  "Dinajpur",
  "Faridpur",
  "Jessore",
  "Joshore",
  "Khulna",
  "Kushtia",
  "Magura",
  "Mymensingh",
  "Rajshahi",
  "Rangpur",
  "Sylhet",
  "Tangail",
] as const;

/** Shown as one-click chips under the From / To fields. */
export const POPULAR_ROUTE_CHIPS: readonly { from: string; to: string; label: string }[] = [
  { from: "Dhaka", to: "Jessore", label: "Dhaka → Jessore" },
  { from: "Dhaka", to: "Magura", label: "Dhaka → Magura" },
  { from: "Dhaka", to: "Chattogram", label: "Dhaka → Chattogram" },
  { from: "Dhaka", to: "Khulna", label: "Dhaka → Khulna" },
  { from: "Dhaka", to: "Sylhet", label: "Dhaka → Sylhet" },
  { from: "Chattogram", to: "Dhaka", label: "Chattogram → Dhaka" },
] as const;
