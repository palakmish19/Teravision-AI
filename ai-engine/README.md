# TerraVision AI Engine

Python microservice for satellite, hazard and road analysis, called by the Express backend over HTTP.

**Status: Phase 1/2 foundation plus Phase 3 prototype implementation.** Earth Engine setup,
satellite metadata, terrain and rainfall retrieval services are present. Phase 3 adds reusable
SAR/optical processing, spectral indices, a rule-based flood analysis endpoint and explainable
rainfall/terrain risk scoring. The full project test suite and live Silchar Earth Engine analysis
must still be run in the developer's authenticated environment; this archive has not been
independently live-verified here.

## Run (Python 3.11+; tested on 3.12)
    python -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements-dev.txt
    pip install -r requirements-geo.txt   # needed from Phase 2
    cp .env.example .env
    uvicorn app.main:app --reload --port 8000
    pytest

Interactive API docs: http://localhost:8000/docs

## Architecture
    React -> Express (auth, users, MongoDB) --HTTP/JSON--> FastAPI AI engine
                                                            |- Earth Engine (imagery)
                                                            |- OpenStreetMap (roads)
                                                            |- NASA FIRMS (fires)
The engine is stateless, never touches MongoDB, and keeps provider credentials to itself.

## Credentials
| What | Needed for | How |
|---|---|---|
| Google Cloud project with Earth Engine API, registered for Earth Engine | Phase 2+ | console.cloud.google.com, then `earthengine authenticate` or a service account |
| NASA FIRMS MAP_KEY (free; 5,000 transactions / 10 min) | Phase 6 | firms.modaps.eosdis.nasa.gov/api/map_key/ |
| OpenTopography key (optional; SRTM is also in Earth Engine) | optional | opentopography.org |

Noncommercial Earth Engine projects have monthly compute quotas by tier (Community by default).
Commercial use needs a commercial plan.

## Google Earth Engine setup
1. In [Google Cloud Console](https://console.cloud.google.com), create or pick a project and note its **project ID**.
2. Enable the **Google Earth Engine API** for that project.
3. Register the project at https://console.cloud.google.com/earth-engine (noncommercial or commercial).
4. `cp .env.example .env` and set `EE_PROJECT`.
5. Authenticate using one of the options below.
6. Verify: `python -m app.satellite.check_ee`

**Local developer.** Run `earthengine authenticate` once in the activated environment and finish
the browser sign-in. Leave `EE_SERVICE_ACCOUNT` and `EE_PRIVATE_KEY_FILE` empty.

**Service account (servers).** Create a service account in the same project, grant it
*Earth Engine Resource Viewer* and *Service Usage Consumer*, create a JSON key, store it outside
the repository (`chmod 600`), and set `EE_PRIVATE_KEY_FILE` to its absolute path.
`EE_SERVICE_ACCOUNT` is optional with a JSON key. If either variable is set, the engine does not
fall back to personal credentials.

The engine connects on first use, not at startup, so it runs without credentials. `/health` shows
`earth_engine.status`: `not_configured`, `not_initialized`, `ready` or `error`. `/health` never
contacts Google, so `not_initialized` is normal until something uses Earth Engine. The check
command runs in its own process and does not change the server's status.
After editing `.env`, restart the server.

| check_ee error | Fix |
|---|---|
| PROJECT_MISSING | set `EE_PROJECT` |
| CREDENTIALS_MISSING | run `earthengine authenticate` |
| KEY_FILE_MISSING / NOT_FOUND / INVALID | check the key path and file |
| AUTH_FAILED | re-authenticate or issue a new key; check the system clock |
| API_DISABLED / NOT_REGISTERED | steps 2 and 3 |
| PERMISSION_DENIED | check the account's roles on the project |
| NETWORK | check connectivity, proxy and firewall |

## Sentinel-1 metadata
    GET /api/v1/satellite/metadata?latitude=24.8333&longitude=92.7789&radius_km=10&start_date=2022-06-01&end_date=2022-06-30

Live Silchar check (needs Earth Engine access): `python -m app.satellite.check_silchar`.
It saves results to `data/processed/silchar_sentinel1.json`.

Notes for the 2022 demo:
- Silchar flooded in mid-May and again from about 19 June, so May is not a dry baseline.
  The script also searches February-March 2022.
- Sentinel-1B had failed and 1C/1D were not yet launched, so expect only Sentinel-1A.
- Compare images from the same orbit pass and relative orbit.

## Sentinel-2 and Landsat metadata
    GET /api/v1/satellite/metadata?source=sentinel2&latitude=24.8333&longitude=92.7789&radius_km=10&start_date=2022-02-01&end_date=2022-03-31&max_cloud_percent=30
    GET /api/v1/satellite/metadata?source=landsat&...same area and dates

- Sentinel-2: `COPERNICUS/S2_SR_HARMONIZED`. Surface reflectance coverage for older dates is limited.
- Landsat: Collection 2 Level 2 Tier 1 for Landsat 4, 5, 7, 8, 9. Landsat 7 images after May 2003 have stripe gaps.
- Cloud percentages describe the whole tile or scene, not your area. The `/flood/analyze` workflow applies per-pixel SCL masking to Sentinel-2 and QA_PIXEL masking to Landsat; the metadata endpoint itself only reports scene metadata.
- A zero count can be caused by `max_cloud_percent`; retry without it before concluding there is no imagery.
- Pixel size is the delivered grid. Landsat thermal bands are resampled from a coarser native resolution.

## Terrain summary
    GET /api/v1/terrain/summary?latitude=24.8333&longitude=92.7789&radius_km=10

Elevation and slope (min, max, mean) from `USGS/SRTMGL1_003` at its native ~30 m grid.
SRTM records February 2000 surface height, including buildings and canopy, and covers 56°S to 60°N.
It cannot resolve small features such as embankments reliably, and does not show later changes.
Only tested with mocked server responses.

## Rainfall history
    GET /api/v1/rainfall/history?latitude=24.8333&longitude=92.7789&radius_km=10&start_date=2022-06-01&end_date=2022-06-30

Live Silchar check (May-July 2022, both products): `python -m app.satellite.check_silchar_rainfall`.

- CHIRPS v3, because v2 production ends after December 2026. `product=rnl` (default) or `sat`.
- Daily values are 5-day totals split into days, so trust multi-day totals over single days.
- `total_mm` is null unless every requested day has data.
- Silchar floods also depend on rain upstream in the Barak catchment, which a local radius does not cover.
- Only tested with mocked server responses.

## Datasets (verify licence terms on each provider page before publishing results)
| Data | Earth Engine ID / source | Resolution | Revisit / update | Licence | Main limitation |
|---|---|---|---|---|---|
| Sentinel-1 GRD | COPERNICUS/S1_GRD | 10 m pixels | 6-day repeat with 1C+1D; varies by area | Copernicus free and open | Speckle; shadow/layover in hills; urban and under-canopy water often missed |
| Sentinel-2 SR | COPERNICUS/S2_SR_HARMONIZED | 10-20 m | ~5 days | Copernicus free and open | Cloud, especially in monsoon |
| Landsat 4-9 | LANDSAT/{LT04,LT05,LE07,LC08,LC09}/C02/T1_L2 | 30 m | 8 days (8+9 combined) | USGS public domain | Cloud |
| SRTM | USGS/SRTMGL1_003 | ~30 m | static (2000) | Public domain | Old; surface, not bare earth |
| CHIRPS v3 rainfall | UCSB-CHC/CHIRPS/V3/DAILY_RNL or DAILY_SAT | ~5.5 km | daily values, published weeks late | Public domain | Not real time; not a forecast |
| Permanent water | JRC/GSW1_4/GlobalSurfaceWater | 30 m | static to 2021 | Copernicus, attribution | Misses recent river shifts |
| Roads | OpenStreetMap | vector | continuous | ODbL, attribution | Completeness varies; no live closures |
| Flood labels | Sen1Floods11 (candidate) | 10 m | static | check repository | Limited events |

## Limitations
- This is periodic observation, not real time. A flood that peaks between passes can be missed.
- Flood-risk scores will be a labelled rule-based baseline until validated historical labels exist.
- No accuracy figures are claimed. Nothing has been evaluated.
- Potholes and cracks cannot be detected at these resolutions.
- A road with no detected hazard is not thereby safe.

## Roadmap
1. Foundation (done)
2. Earth Engine auth, Sentinel-1/2/Landsat retrieval and metadata endpoints
3. SAR/optical preprocessing, spectral indices, JRC comparison and `/flood/analyze` prototype (implemented; live validation pending)
4. Calibrate and independently validate risk scoring against labelled historical flood events
5. OSM roads, hazard intersection, road scoring and GeoJSON
6. Landslide susceptibility, FIRMS fire foundation, drought extension point
7. Express integration testing and final schemas
8. Full validation, historical event demo, documentation

The flood-to-road demo is complete after Phases 2, 3 and 5.

## Phase 3: preprocessing and historical flood analysis

Phase 3 adds reusable NumPy processing functions and an Earth Engine-backed historical
flood analysis endpoint. The pure processing helpers can be tested without Earth Engine:

- `app/preprocessing/sar_processing.py`: dB/linear conversion and a local-statistics Lee filter.
- `app/preprocessing/image_processing.py`: Sentinel-2 SCL/QA60 and Landsat QA_PIXEL masks and reflectance scaling.
- `app/preprocessing/indices.py`: NDVI, NDWI and MNDWI with NaN-safe summaries.
- `app/preprocessing/normalization.py`: canonical optical band mappings across Sentinel-2 and Landsat sensors (without implicit resampling).
- `app/flood_detection/change_detection.py`: aligned-raster evidence classification with an explicit unknown class.
- `app/flood_detection/detection.py`: pixel-area and flood-extent summaries.
- `app/flood_prediction/feature_extraction.py` and `risk_scoring.py`: incomplete-aware rainfall/terrain features and a transparent heuristic score.

### Unified historical flood analysis

`POST /api/v1/flood/analyze` accepts a bounding box, pre-event window and event window:

```json
{
  "bbox": {"west": 92.68, "south": 24.743, "east": 92.878, "north": 24.923},
  "pre_event": {"start": "2022-02-01", "end": "2022-03-31"},
  "post_event": {"start": "2022-06-18", "end": "2022-06-30"}
}
```

The current Earth Engine workflow compares Sentinel-1 VV pre/event composites, uses a
local-statistics speckle filter in linear power, masks Sentinel-2 L2A optical observations,
uses Landsat 8/9 Collection 2 Level 2 as additional optical evidence, computes NDVI/NDWI/MNDWI,
and compares water observations against JRC Global Surface Water occurrence/seasonality.
It then combines the estimated extent with CHIRPS rainfall and SRTM terrain summaries for a
rule-based risk score. It returns a temporary Earth Engine map tile URL, scene counts, area
statistics, index summaries and limitations. It does not download a full raster into JSON.

Live Silchar validation (requires Earth Engine authentication):

```powershell
python -m app.satellite.check_silchar_flood
```

The output is saved to `data/processed/silchar_flood_analysis.json`.

**Scientific caveats:** this is a prototype heuristic, not an official flood boundary or a
trained ML model. The simple backscatter-change and index thresholds need local calibration. The Silchar script uses February-March 2022 as its pre-event baseline because May 2022 itself included flooding; its event window is 18-30 June 2022.
JRC occurrence >=50% is treated as established historical water, which can exclude some
seasonal floodplain pixels. Sentinel-2/Landsat are cloud limited; SAR can be affected by
urban geometry, vegetation, wind, terrain shadow and layover. The risk score is not calibrated
against an independent event inventory. CHIRPS rainfall over a local Silchar AOI does not
represent the full upstream Barak catchment. A missing observation is unknown, not dry land.

Automated pure-processing tests (no EE credentials required):

```powershell
pytest -q tests/test_phase3_processing.py
```

The complete project test suite additionally requires dependencies in `requirements-dev.txt`
and a working Earth Engine Python client installation. Live Earth Engine retrieval must be
verified separately with the Silchar check; mocked/unit tests are not live verification.
