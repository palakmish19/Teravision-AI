# Express integration

Express `.env`:

    AI_ENGINE_URL=http://localhost:8000
    AI_ENGINE_API_KEY=same-value-as-the-engine

Call the engine from Express only, never from React.

```js
// aiClient.js  (npm install axios)
const axios = require("axios");

const ai = axios.create({
  baseURL: process.env.AI_ENGINE_URL || "http://localhost:8000",
  timeout: 120000, // satellite analysis can be slow
  headers: process.env.AI_ENGINE_API_KEY
    ? { "X-API-Key": process.env.AI_ENGINE_API_KEY } : {},
  validateStatus: () => true,
});

async function callAI(config) {
  try {
    const res = await ai.request(config);
    return { status: res.status, body: res.data };
  } catch (err) {
    const timeout = err.code === "ECONNABORTED";
    return {
      status: timeout ? 504 : 502,
      body: { success: false, data: null, error: {
        code: timeout ? "AI_TIMEOUT" : "AI_UNREACHABLE", message: err.message } },
    };
  }
}
module.exports = { callAI };
```

## Response shape (all endpoints)
    {"success": false, "data": null,
     "error": {"code": "NOT_IMPLEMENTED", "message": "...", "details": null},
     "timestamp": "2026-12-31T00:00:00Z"}

| Status | code | Meaning |
|---|---|---|
| 401 | UNAUTHORIZED | wrong or missing X-API-Key |
| 422 | VALIDATION_ERROR | see error.details[] |
| 501 | NOT_IMPLEMENTED | input valid, engine not built yet |
| 503 | EARTH_ENGINE_UNAVAILABLE | imagery backend not configured or unreachable (used once imagery endpoints exist) |
| 502 | EARTH_ENGINE_ERROR | the Earth Engine query failed |
| 500 | INTERNAL_ERROR | check engine logs using X-Request-ID |

## Request bodies (prefix /api/v1)
`bbox` = `{"west":92.7,"south":24.75,"east":92.9,"north":24.9}`; dates are `YYYY-MM-DD`; unknown fields are rejected.

| Endpoint | Body |
|---|---|
| POST /flood/analyze | `{"bbox":..., "pre_event":{"start","end"}, "post_event":{"start","end"}}` (implemented Phase 3 workflow) |
| POST /flood/detect | legacy request shape; currently returns 501 |
| POST /flood/predict | `{"location":{"latitude","longitude"}, "target_date"?}` |
| POST /landslide/predict | `{"bbox":...}` |
| POST /roads/analyze | `{"bbox":..., "hazards"?: GeoJSON FeatureCollection}` |
| GET /satellite/metadata | query: latitude, longitude, radius_km (0.1-25, default 5) **or** west, south, east, north; start_date, end_date (inclusive, max 366 days); orbit_pass? (ascending, descending); source (sentinel1, sentinel2, landsat); orbit_pass is sentinel1 only; max_cloud_percent? (0-100) is sentinel2/landsat only |
| GET /terrain/summary | query: latitude, longitude, radius_km (0.1-25, default 5) **or** west, south, east, north |
| GET /rainfall/history | query: area as above; start_date, end_date (max 366 days); product? (rnl, sat); aggregation? (daily, monthly) |
| POST /geospatial/disaster-map | `{"bbox":..., "date_range":{"start","end"}, "hazard_types"?:["flood"]}` |
| POST /geospatial/road-map | same as /roads/analyze |

API fields use latitude/longitude by name. GeoJSON coordinates are `[longitude, latitude]`.
Success `data` payloads will be fixed as each phase lands.

## Satellite metadata `data` (sentinel1)
`source, aoi, date_range, collection, instrument_mode, orbit_pass_filter, available, image_count,
returned_count, truncated, acquisition_dates[], platforms{}, orbit_passes{}, relative_orbits[], images[]`

Each image: `id, acquisition_time, platform, orbit_pass, relative_orbit, orbit_number,
instrument_mode, polarisations[], bands[], resolution_meters, aoi_coverage_percent` (null if unknown).

No imagery is a normal 200 with `available: false`. Lists and counts other than `image_count`
cover the returned images (at most 200).

## Satellite metadata `data` (sentinel2, landsat)
`source, aoi, date_range, datasets[], max_cloud_percent, cloud_scope, surface_reflectance{}, available,
image_count, returned_count, truncated, acquisition_dates[], platforms{},
max_single_image_coverage_percent, pixel_sizes_meters[], images[]`

Common image fields: `id, dataset_id, product_id, acquisition_time, platform, scene_cloud_percent,
bands[], band_pixel_size_meters{}, aoi_coverage_percent, footprint_bbox` ([west, south, east, north]).
Sentinel-2 adds `tile_id, processing_baseline`. Landsat adds `sensor, wrs_path, wrs_row,
processing_level, collection_category, sun_elevation, land_cloud_percent,
surface_reflectance_bands[], scan_line_gaps`. Unknown values are null.

## Terrain summary `data`
`aoi, dataset{id, name, band, acquired, vertical_datum, surface_type, licence, native_resolution_m, crs},
analysis_scale_m, available, valid_data_percent, elevation_m{min,max,mean},
slope_degrees{min,max,mean}, warning`

No terrain data is a 200 with `available: false` and null statistics.

## Rainfall `data`
`aoi, date_range, dataset{id, name, daily_partitioning, resolution_degrees, licence,
latest_available_date}, units, spatial_statistic, aggregation, period{}, warning` plus
`daily[] {date, rainfall_mm, status}` or `monthly[] {month, ...period fields}`.

`period`: `status` (complete, partial, unavailable), `requested_days, observed_days, missing_days,
total_mm, observed_days_total_mm, max_daily_mm`. Show "unknown" when `total_mm` is null; do not
treat null as zero rain. Day status is available, no_image or no_valid_pixels.


## Phase 3 flood analysis

`POST /api/v1/flood/analyze` accepts:

```json
{
  "bbox": {"west": 92.68, "south": 24.743, "east": 92.878, "north": 24.923},
  "pre_event": {"start": "2022-02-01", "end": "2022-03-31"},
  "post_event": {"start": "2022-06-18", "end": "2022-06-30"}
}
```

The response `data` contains `flood_detection`, `rainfall`, `terrain`, `risk_estimation`,
`date_ranges` and limitations. `flood_detection.flood_extent` includes estimated flood area,
analysed area, AOI area and valid coverage. `flood_detection.map_layer.tile_url` is a temporary
Earth Engine URL; request a new analysis to refresh it.

The endpoint requires a configured Earth Engine project and authenticated user/service account.
It is a historical rule-based estimate, not a trained prediction model or official flood boundary.
The legacy `POST /flood/detect` contract remains available but still returns 501; use `/flood/analyze`
for the Phase 3 workflow.
