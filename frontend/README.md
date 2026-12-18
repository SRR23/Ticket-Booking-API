# TicketHub — Frontend

React + Vite single-page app for the Event Ticketing API in [`../backend`](../backend).

## Features

- **Customers:** browse events with live availability, pick VIP/Regular quantities, apply a promo code,
  reserve seats (10-minute hold with a live countdown), pay (or simulate a declined card), cancel,
  and request a refund with an up-front quote of the refund policy.
- **My Bookings:** filter by status; pending bookings flip to *Expired* on their own when the hold runs out.
- **Organizers / admins:** dashboard with gross, refunds, retained revenue, 10% platform fee and earnings;
  create events and ticket tiers; publish, cancel (auto-refunds everyone) or delete drafts; create and toggle promo codes.

## Tech

- React 19, React Router 7, Vite 8
- Tailwind CSS v4 (via `@tailwindcss/vite`), `lucide-react` icons, `sonner` toasts
- Plain JSX (no TypeScript) to keep it small and easy to change

## Setup

The backend must be running first (see [`../backend/README.md`](../backend/README.md)); it allows CORS from
`http://localhost:5173` by default.

```bash
cd frontend
npm install
cp .env.example .env      # VITE_API_BASE_URL=http://localhost:8000/api/v1
npm run dev               # http://localhost:5173
```

Demo accounts (created by `python -m scripts.seed` in the backend), password `password123`:

| Role      | Email                     |
| --------- | ------------------------- |
| Customer  | `customer@ticketing.dev`  |
| Organizer | `organizer@ticketing.dev` |
| Admin     | `admin@ticketing.dev`     |

The login page has one-click buttons that fill these in.

## Scripts

| Command           | Purpose                       |
| ----------------- | ----------------------------- |
| `npm run dev`     | Dev server with hot reload    |
| `npm run build`   | Production build into `dist/` |
| `npm run preview` | Serve the production build    |
| `npm run lint`    | Lint with oxlint              |

## Structure

```
src/
  api/          client.js (fetch wrapper, token refresh), endpoints.js (one function per API call)
  context/      AuthContext (current user, login/register/logout)
  hooks/        useAsync (load data with loading/error state), useCountdown
  components/   UI primitives, layout, booking card, reservation timer, dialogs
  pages/        events, event detail, bookings, auth, organizer/*
  lib/format.js money (paisa -> ৳), dates, countdowns
```

## Design decisions

- **The server is the source of truth.** Prices, discounts, refund amounts and expiry times are shown
  from API responses; the client-side order summary is only a preview.
- **Money stays in paisa** (integer minor units) end to end; it is formatted only at display time, and
  organizer price inputs in Taka are converted with `takaToPaisa`.
- **Token refresh:** on a 401, the client refreshes the access token once (concurrent requests share the
  same refresh) and retries; if refreshing fails the user is logged out.
- **Tokens in `localStorage`:** simple for a demo, but readable by any injected script. A production build
  should use an httpOnly refresh-token cookie instead.
