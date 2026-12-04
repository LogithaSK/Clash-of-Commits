# AuraRupee Frontend

## Run locally
1. Install Node.js LTS.
2. Open this folder in VS Code.
3. Open Terminal > New Terminal.
4. Run `npm install`.
5. Run `npm run dev`.
6. Open the localhost URL printed by Vite.

## Included
- React + Vite + React Router scaffold.
- All 11 original Stitch HTML screens preserved under `public/stitch/`.
- React route components display each original HTML screen unchanged inside an iframe.
- Mock JSON starter files and a `USE_MOCK` API switch.
- Original Stitch design-system documentation in `docs/`.

## Important limitations
This is a preservation-first React scaffold, not a completed native React rewrite. The exported designs are HTML, not reusable React components. The `Budget` route is a placeholder because no dedicated Budget screen was present in the ZIP. Mock data is empty starter data. The original HTML uses Tailwind CDN and Google Fonts, so internet access is needed for those remote assets.

## Routes
`/` Dashboard · `/transactions` Flex Wallet Vault · `/budget` Budget placeholder · `/rewards` Rewards Marketplace · `/quests` Quest Board · `/settings` FlexiFi Modes · `/boss-arena` Spend Boss Arena · `/spendsense-ai` SpendSense AI · `/profile` Player Profile · `/achievements` Achievements · `/entry` Entry · `/character-creation` Character Creation

## Next stage
Convert the preserved HTML screens into native JSX, extract shared layout/components, and connect each page to mock services before integrating the backend.
