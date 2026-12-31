# TerraVision AI

## Run the backend
1. `cp .env.example .env` and change the secrets
2. `docker compose up -d` (or use a MongoDB Atlas URI)
3. `cd backend && npm install && npm run dev`

## Run the frontend
`cd frontend && npm install && npm run dev`, then open http://localhost:5173

## API (prefix `/api`)
| Method | Path | Access |
|---|---|---|
| POST | /auth/register, /auth/login | Public |
| GET | /shelters, /risk-zones, /alerts, /road-reports | Public |
| POST | /shelters, /risk-zones, /alerts | Admin |
| POST | /road-reports | Logged in |
| DELETE | /{resource}/:id | Admin |
| PATCH | /shelters/:id `{occupancy}` | Admin |
| GET | /shelters/nearby?lng=&lat=&maxMeters= | Public |
| POST | /risk-zones/intersecting (GeoJSON LineString) | Public |
| POST | /ai/predictions (header `x-api-key`) | AI service |
| POST | /routes/safe `{start, end?}` | Public |

Without `end`, the route goes to the nearest shelter with space.
Sample data: `npm run seed`. Tests: `npm test`.

Coordinates are always `[longitude, latitude]`.
To make an admin, set `role: "admin"` on your user in MongoDB and log in again.

## Not built yet
Shelter management screen, API tests, automatic change detection (AI engine).
