# User guide (passengers & customers)

This guide covers the **BusTickets** web app for people who search trips, book seats, and use the travel assistant. Paths assume local dev (`http://localhost:5173`); production URLs are the same paths on your deployed site.

---

## 1. Account: sign up and sign in

1. Open **Sign up** (`/register`) and create an account with email, full name, and password.  
2. Use **Log in** (`/login`) to get a session.  
3. After login you will see **My bookings** and **Profile** in the top navigation.

**Forgot password:** there is no self-service reset in this demo; ask an admin to help or use a new test account.

---

## 2. Search for a bus trip

1. Go to **Search** (home, `/`).  
2. Enter **From**, **To**, and **Date** (ISO `YYYY-MM-DD` or US-style `M/D/YYYY` as shown on the form).  
3. Click **Search buses**.

**Tips**

- Stops must appear **in order** on the same route (e.g. you can book a segment between two intermediate cities if both are on that line).  
- Common spellings such as **Chittagong / Chattogram** (and typical typos) are normalized when matching routes.  
- If results are slow the first time, the API may be talking to a remote database or cache; try again after a few seconds.

---

## 3. Select seats and book

1. From search results, click **Select seats** on a trip (`/trips/:id`).  
2. Tap seats on the map to select them (only **available** seats can be chosen).  
3. Fill **passenger name**, **phone**, and **email** (your account email can be prefilled when you are logged in).  
4. Choose **payment** (e.g. pay later or bKash-style option, depending on deployment).  
5. If the route has segment stops, you can set **boarding** and **alight** stops when offered.  
6. Submit the booking.

You will get a **ticket code** and a confirmation message. You can use **Print ticket** when that action is available.

---

## 4. My bookings

1. Open **My bookings** (`/bookings`) while logged in.

You will see bookings where you are the **owner**, where you are listed as a **passenger email** on a seat, or (for staff) sales you recorded—most customers only see their own purchases.

Each row shows route, time, seats, payment status, and ticket code.

---

## 5. Profile

1. Open **Profile** (`/profile`).

You can update your **full name** and upload a **profile photo** (used on printed tickets where configured). Keep the image under the size limit shown on the page.

---

## 6. Travel & support assistant (full page)

1. Open **Assistant** (`/support-assistant`).

**Chat**

- Ask in plain language about **buses** (e.g. “Dhaka to Magura tomorrow”), **weather / best time to travel**, or **problems** (delays, seats, payment).  
- **Enter** sends; **Shift+Enter** starts a new line.  
- Short messages like **hello**, **thanks**, or **what can you do?** get quick replies without waiting on the full AI pipeline.

**Optional (signed in)**

- **Ticket ID:** link an existing **support** ticket so the assistant can use its title and description in context.  
- **File a ticket:** after chatting, use the drafted title/description or edit them, then submit so staff can follow up.

**Scan confirmation**

- Paste SMS, email, or app text (10+ characters) and run **Run scan** to get a structured read and tips.

The same assistant is available as a **compact Help chat** on other pages (bottom-right). It is hidden on `/support-assistant` so you are not duplicated.

---

## 7. Floating Help chat

- Click **Help** to open the chat panel.  
- **Expand** opens the full assistant page.  
- **Escape** or the backdrop closes the panel.

---

## 8. Who sees “Agent desk”?

**Agent desk** and **Account** appear only for users with the **agent** or **admin** role. Passengers use Search, My bookings, Profile, and Assistant only.

---

## 9. Getting help with errors

- **Network / CORS:** in production the frontend needs `VITE_API_BASE` pointing at the API, and the API must allow your site’s origin in CORS settings.  
- **401 / not authenticated:** log in again; some actions require a valid JWT.  
- **No trips found:** try another date, check spelling, or try the official stop name used by the operator on that route.

For API-level detail, open **`/docs`** on the running backend (OpenAPI).
