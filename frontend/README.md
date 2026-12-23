# SportsArb frontend

Next.js 16 (App Router) + Tailwind v4 + shadcn/ui dashboard for the SportsArb API.

```bash
echo "NEXT_PUBLIC_API_BASE=http://localhost:8000" > .env.local
npm install
npm run dev        # http://localhost:3000
```

- `http://localhost:3000/?demo=1` renders sample opportunities (dev only) so you can check the UI without live arbs.
- `npm test` runs the Vitest suite (API mapper, arbitrage math/formatting).
- `npm run lint` / `npx tsc --noEmit` for static checks.

Layout: `src/lib/api.ts` fetches and maps API responses (snake_case, naive-UTC timestamps) to the UI model,
`src/lib/arbitrage.ts` holds stake/ROI math and formatting, `src/app/page.tsx` wires the dashboard.
