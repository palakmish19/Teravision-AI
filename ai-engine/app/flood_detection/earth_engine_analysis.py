
"""Earth Engine-backed historical flood analysis for the prototype.

The service returns summaries and temporary Earth Engine map tile URLs.
It does not download full rasters into the API process.
All raster operations run on Earth Engine.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

import ee

from app.satellite.earth_engine import EarthEngineService
from app.config.settings import Settings, get_settings
from app.satellite.common import SatelliteDataError


MAX_PIXELS = 1e8

S1_COLLECTION = "COPERNICUS/S1_GRD"
S2_COLLECTION = "COPERNICUS/S2_SR_HARMONIZED"

LANDSAT_COLLECTIONS = (
    "LANDSAT/LC08/C02/T1_L2",
    "LANDSAT/LC09/C02/T1_L2",
)

JRC_IMAGE = "JRC/GSW1_4/GlobalSurfaceWater"


class FloodAnalysisService:

    def __init__(
        self,
        earth_engine: EarthEngineService,
        settings: Settings | None = None
    ) -> None:

        self.ee_service = earth_engine
        self.settings = settings or get_settings()

    def analyze(
        self,
        bbox: dict,
        pre_start: date,
        pre_end: date,
        event_start: date,
        event_end: date
    ) -> dict[str, Any]:

        self.ee_service.initialize()

        try:

            # --------------------------------------------------
            # 1. Define area of interest
            # --------------------------------------------------

            geometry = ee.Geometry.Rectangle(
                [
                    bbox["west"],
                    bbox["south"],
                    bbox["east"],
                    bbox["north"]
                ],
                None,
                False
            )

            # --------------------------------------------------
            # 2. Sentinel-1 SAR processing
            # --------------------------------------------------

            pre_collection = self._s1_collection(
                geometry, pre_start, pre_end
            )

            event_collection = self._s1_collection(
                geometry, event_start, event_end
            )

            pre_count = pre_collection.size().getInfo()
            event_count = event_collection.size().getInfo()

            if pre_count:
                pre = self._lee_filter_db(
                    self._s1_composite(
                        geometry, pre_start, pre_end
                    ),
                    geometry
                )
            else:
                pre = (
                    ee.Image.constant(0)
                    .rename("VV")
                    .updateMask(ee.Image.constant(0))
                )

            if event_count:
                event = self._lee_filter_db(
                    self._s1_composite(
                        geometry, event_start, event_end
                    ),
                    geometry
                )
            else:
                event = (
                    ee.Image.constant(0)
                    .rename("VV")
                    .updateMask(ee.Image.constant(0))
                )

            sar_valid = (
                pre.mask()
                .reduce(ee.Reducer.min())
                .And(
                    event.mask().reduce(ee.Reducer.min())
                )
            )

            sar_drop = (
                event.subtract(pre)
                .lte(self.settings.flood_sar_drop_db)
                .And(sar_valid)
            )

            # --------------------------------------------------
            # 3. Sentinel-2 optical processing
            # --------------------------------------------------

            s2 = (
                ee.ImageCollection(S2_COLLECTION)
                .filterBounds(geometry)
                .filterDate(
                    event_start.isoformat(),
                    (event_end + timedelta(days=1)).isoformat()
                )
                .filter(
                    ee.Filter.lte(
                        "CLOUDY_PIXEL_PERCENTAGE", 80
                    )
                )
            )

            s2_count = s2.size().getInfo()

            if s2_count:
                optical = s2.map(self._mask_s2).median()
            else:
                optical = (
                    ee.Image.constant([0, 0, 0, 0])
                    .rename(["B3", "B4", "B8", "B11"])
                    .updateMask(ee.Image.constant(0))
                )

            green = optical.select("B3").multiply(0.0001)
            nir = optical.select("B8").multiply(0.0001)
            swir = optical.select("B11").multiply(0.0001)

            mndwi = (
                green.subtract(swir)
                .divide(green.add(swir))
                .rename("mndwi")
            )

            ndwi = (
                green.subtract(nir)
                .divide(green.add(nir))
                .rename("ndwi")
            )

            optical_valid = (
                mndwi.mask()
                .And(ndwi.mask())
                .unmask(0)
            )

            optical_water = (
                mndwi.gt(
                    self.settings.flood_water_index_threshold
                )
                .Or(
                    ndwi.gt(
                        self.settings.flood_water_index_threshold
                    )
                )
                .And(optical_valid)
            )

            red = optical.select("B4").multiply(0.0001)

            ndvi = (
                nir.subtract(red)
                .divide(nir.add(red))
                .rename("ndvi")
            )

            # --------------------------------------------------
            # 4. Landsat 8 and 9 processing
            # --------------------------------------------------

            landsat = (
                ee.ImageCollection(LANDSAT_COLLECTIONS[0])
                .merge(
                    ee.ImageCollection(LANDSAT_COLLECTIONS[1])
                )
                .filterBounds(geometry)
                .filterDate(
                    event_start.isoformat(),
                    (event_end + timedelta(days=1)).isoformat()
                )
            )

            landsat_count = landsat.size().getInfo()

            def mask_landsat(image):

                qa = image.select("QA_PIXEL")

                bad = (
                    qa.bitwiseAnd(1 << 0).neq(0)
                    .Or(qa.bitwiseAnd(1 << 1).neq(0))
                    .Or(qa.bitwiseAnd(1 << 2).neq(0))
                    .Or(qa.bitwiseAnd(1 << 3).neq(0))
                    .Or(qa.bitwiseAnd(1 << 4).neq(0))
                    .Or(qa.bitwiseAnd(1 << 5).neq(0))
                )

                return image.updateMask(bad.Not())

            if landsat_count:
                ls = landsat.map(mask_landsat).median()
            else:
                ls = (
                    ee.Image.constant([0, 0, 0])
                    .rename(["SR_B3", "SR_B5", "SR_B6"])
                    .updateMask(ee.Image.constant(0))
                )

            # Landsat Collection 2 Level 2 scaling.
            ls_green = (
                ls.select("SR_B3")
                .multiply(0.0000275)
                .add(-0.2)
            )

            ls_nir = (
                ls.select("SR_B5")
                .multiply(0.0000275)
                .add(-0.2)
            )

            ls_swir = (
                ls.select("SR_B6")
                .multiply(0.0000275)
                .add(-0.2)
            )

            ls_mndwi = (
                ls_green.subtract(ls_swir)
                .divide(ls_green.add(ls_swir))
            )

            ls_ndwi = (
                ls_green.subtract(ls_nir)
                .divide(ls_green.add(ls_nir))
            )

            ls_water = (
                ls_mndwi.gt(
                    self.settings.flood_water_index_threshold
                )
                .Or(
                    ls_ndwi.gt(
                        self.settings.flood_water_index_threshold
                    )
                )
            )

            ls_valid = (
                ls_mndwi.mask()
                .And(ls_ndwi.mask())
            )

            optical_valid = (
                optical_valid.unmask(0)
                .Or(ls_valid.unmask(0))
            )

            optical_water = (
                optical_water.unmask(0)
                .Or(
                    ls_water.And(ls_valid).unmask(0)
                )
            )

            # --------------------------------------------------
            # 5. Historical water baseline using JRC
            # --------------------------------------------------

            jrc_all = ee.Image(JRC_IMAGE)

            jrc = jrc_all.select("occurrence")
            jrc_seasonality = jrc_all.select("seasonality")

            jrc_valid = jrc.mask()

            historical = (
                jrc.gte(
                    self.settings.flood_jrc_occurrence_threshold
                )
                .And(jrc_valid)
            )

            # --------------------------------------------------
            # 6. Combine satellite evidence
            # --------------------------------------------------

            current_valid = (
                sar_valid.unmask(0)
                .Or(optical_valid.unmask(0))
            )

            current_water = (
                sar_drop.unmask(0)
                .Or(optical_water.unmask(0))
            )

            known = current_valid.And(jrc_valid)

            # --------------------------------------------------
            # 7. Terrain slope filtering
            # --------------------------------------------------

            terrain_slope = ee.Terrain.slope(
                ee.Image("USGS/SRTMGL1_003").select("elevation")
            )

            low_slope = terrain_slope.lt(
                self.settings.flood_max_slope_degrees
            )

            # --------------------------------------------------
            # 8. Flood classification
            # --------------------------------------------------

            potential_flood = (
                current_water
                .And(
                    jrc.lt(
                        self.settings.flood_jrc_occurrence_threshold
                    )
                )
                .And(known)
                .And(low_slope)
                .rename("potential_flood")
            )

            historical_water = (
                historical.And(known)
                .rename("historical_water")
            )

            non_water = (
                current_water.Not()
                .And(
                    jrc.lt(
                        self.settings.flood_jrc_occurrence_threshold
                    )
                )
                .And(known)
                .rename("non_water")
            )

            classified = (
                potential_flood.multiply(3)
                .add(historical_water.multiply(2))
                .add(non_water)
                .rename("class")
            )

            # --------------------------------------------------
            # 9. Calculate flood area and coverage
            # --------------------------------------------------

            pixel_area = ee.Image.pixelArea()

            flood_area = (
                pixel_area.updateMask(potential_flood)
                .reduceRegion(
                    reducer=ee.Reducer.sum(),
                    geometry=geometry,
                    scale=30,
                    maxPixels=MAX_PIXELS
                )
            )

            known_area = (
                pixel_area.updateMask(known)
                .reduceRegion(
                    reducer=ee.Reducer.sum(),
                    geometry=geometry,
                    scale=30,
                    maxPixels=MAX_PIXELS
                )
            )

            total_area = pixel_area.reduceRegion(
                reducer=ee.Reducer.sum(),
                geometry=geometry,
                scale=30,
                maxPixels=MAX_PIXELS
            )

            # --------------------------------------------------
            # 10. Collect statistics
            # --------------------------------------------------

            stats = ee.Dictionary({

                "flood_area_m2": flood_area.get("area"),
                "known_area_m2": known_area.get("area"),
                "total_area_m2": total_area.get("area"),

                "s1_pre_count": pre_count,
                "s1_event_count": event_count,
                "s2_event_count": s2_count,
                "landsat_event_count": landsat_count,

                "s1_pre_dates": pre_collection.aggregate_array(
                    "system:time_start"
                ),

                "s1_event_dates": event_collection.aggregate_array(
                    "system:time_start"
                ),

                "s2_dates": s2.aggregate_array(
                    "system:time_start"
                ),

                "landsat_dates": landsat.aggregate_array(
                    "system:time_start"
                ),

                "mean_mndwi": mndwi.reduceRegion(
                    ee.Reducer.mean(),
                    geometry,
                    20,
                    maxPixels=MAX_PIXELS
                ).get("mndwi"),

                "mean_ndwi": ndwi.reduceRegion(
                    ee.Reducer.mean(),
                    geometry,
                    20,
                    maxPixels=MAX_PIXELS
                ).get("ndwi"),

                "mean_ndvi": ndvi.reduceRegion(
                    ee.Reducer.mean(),
                    geometry,
                    20,
                    maxPixels=MAX_PIXELS
                ).get("ndvi"),

                "mean_jrc_seasonality": jrc_seasonality.reduceRegion(
                    ee.Reducer.mean(),
                    geometry,
                    30,
                    maxPixels=MAX_PIXELS
                ).get("seasonality"),

                "jrc_valid_fraction": jrc.mask().reduceRegion(
                    reducer=ee.Reducer.mean(),
                    geometry=geometry,
                    scale=30,
                    maxPixels=MAX_PIXELS
                ).get("occurrence"),

            }).getInfo()

            # --------------------------------------------------
            # 11. Generate map tiles
            # --------------------------------------------------

            map_info = potential_flood.selfMask().getMapId({
                "min": 0,
                "max": 1,
                "palette": ["ff4d4f"]
            })

            class_map_info = classified.getMapId({
                "min": 0,
                "max": 3,
                "palette": [
                    "9e9e9e",
                    "d9e8fb",
                    "2878b5",
                    "e53935"
                ]
            })

            # --------------------------------------------------
            # 12. Prepare final statistics
            # --------------------------------------------------

            flood_m2 = stats.get("flood_area_m2")
            known_m2 = stats.get("known_area_m2")
            total_m2 = stats.get("total_area_m2")

            if total_m2 is None:
                raise SatelliteDataError("UNKNOWN")

            return {

                "method": "rule_based_sar_optical_jrc_v1",

                "classification": {
                    "potential_floodwater": 3,
                    "non_water": 1,
                    "historical_water": 2,
                    "unknown": 0
                },

                "flood_extent": {

                    "estimated_area_km2": (
                        round(flood_m2 / 1_000_000, 4)
                        if flood_m2 is not None and known_m2
                        else None
                    ),

                    "analysed_area_km2": (
                        round(known_m2 / 1_000_000, 4)
                        if known_m2 is not None
                        else None
                    ),

                    "aoi_area_km2": round(
                        total_m2 / 1_000_000, 4
                    ),

                    "affected_percent_of_known_area": (
                        round(
                            100 * flood_m2 / known_m2, 2
                        )
                        if flood_m2 is not None and known_m2
                        else None
                    ),

                    "valid_coverage_percent": (
                        round(
                            100 * known_m2 / total_m2, 2
                        )
                        if known_m2 is not None and total_m2
                        else None
                    ),
                },

                "observations": {

                    "sentinel1_pre_event_scenes": stats.get(
                        "s1_pre_count", 0
                    ),

                    "sentinel1_event_scenes": stats.get(
                        "s1_event_count", 0
                    ),

                    "sentinel2_event_scenes": stats.get(
                        "s2_event_count", 0
                    ),

                    "landsat_8_9_event_scenes": stats.get(
                        "landsat_event_count", 0
                    ),

                    "acquisition_dates_utc": {

                        "sentinel1_pre_event": self._format_dates(
                            stats.get("s1_pre_dates")
                        ),

                        "sentinel1_event": self._format_dates(
                            stats.get("s1_event_dates")
                        ),

                        "sentinel2_event": self._format_dates(
                            stats.get("s2_dates")
                        ),

                        "landsat_8_9_event": self._format_dates(
                            stats.get("landsat_dates")
                        ),
                    }
                },

                "spectral_indices_mean": {
                    "ndvi": stats.get("mean_ndvi"),
                    "ndwi": stats.get("mean_ndwi"),
                    "mndwi": stats.get("mean_mndwi")
                },

                "historical_water_seasonality_mean_months": (
                    stats.get("mean_jrc_seasonality")
                ),

                "thresholds": {

                    "sentinel1_backscatter_drop_db": (
                        self.settings.flood_sar_drop_db
                    ),

                    "water_index": (
                        self.settings.flood_water_index_threshold
                    ),

                    "jrc_historical_occurrence_percent": (
                        self.settings.flood_jrc_occurrence_threshold
                    ),

                    "maximum_slope_degrees": (
                        self.settings.flood_max_slope_degrees
                    ),

                    "sar_filter_radius_pixels": (
                        self.settings.flood_sar_filter_radius_pixels
                    ),
                },

                "map_layer": {

                    "potential_flood_tile_url": (
                        map_info.get("tile_fetcher").url_format
                        if map_info.get("tile_fetcher")
                        else None
                    ),

                    "classification_tile_url": (
                        class_map_info.get("tile_fetcher").url_format
                        if class_map_info.get("tile_fetcher")
                        else None
                    ),

                    "class_legend": {
                        "0": "unknown",
                        "1": "non_water",
                        "2": "historical_water",
                        "3": "potential_floodwater"
                    },

                    "expires": (
                        "Temporary Earth Engine map URLs; "
                        "request a new analysis to refresh"
                    ),
                },

                "warnings": [

                    "Rule-based prototype estimate, not an official flood boundary.",

                    "Sentinel-1 threshold can be affected by urban geometry, vegetation, wind and terrain.",

                    "Optical evidence is limited by clouds and valid-pixel coverage.",

                    (
                        f"JRC occurrence >= "
                        f"{self.settings.flood_jrc_occurrence_threshold}% "
                        "is treated as established historical water; "
                        "some seasonal floodplain water may be excluded."
                    ),

                    (
                        f"Pixels on slopes >= "
                        f"{self.settings.flood_max_slope_degrees} degrees "
                        "are excluded from the potential floodwater class."
                    ),

                    "Unknown pixels are excluded from the analysed-area denominator.",
                ],
            }

        except SatelliteDataError:
            raise

        except Exception as exc:
            from app.satellite.earth_engine import classify

            raise SatelliteDataError(classify(exc)) from exc

    # ------------------------------------------------------
    # Helper methods
    # ------------------------------------------------------

    @staticmethod
    def _format_dates(
        values: list[int] | None
    ) -> list[str]:

        if not values:
            return []

        return [
            datetime.fromtimestamp(
                value / 1000,
                timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
            for value in sorted(values)
        ]

    @staticmethod
    def _s1_collection(
        geometry: Any,
        start: date,
        end: date
    ) -> Any:

        return (
            ee.ImageCollection(S1_COLLECTION)
            .filterBounds(geometry)
            .filterDate(
                start.isoformat(),
                (end + timedelta(days=1)).isoformat()
            )
            .filter(
                ee.Filter.eq("instrumentMode", "IW")
            )
            .filter(
                ee.Filter.listContains(
                    "transmitterReceiverPolarisation", "VV"
                )
            )
            .select("VV")
        )

    @classmethod
    def _s1_composite(
        cls,
        geometry: Any,
        start: date,
        end: date
    ) -> Any:

        return (
            cls._s1_collection(
                geometry, start, end
            )
            .median()
            .rename("VV")
        )

    def _lee_filter_db(
        self,
        image: Any,
        geometry: Any
    ) -> Any:
        """Approximate Lee filter operating in linear power."""

        # Convert Sentinel-1 backscatter from dB to linear power.
        linear = (
            ee.Image.constant(10)
            .pow(image.divide(10.0))
            .rename("VV")
        )

        kernel = ee.Kernel.square(
            radius=self.settings.flood_sar_filter_radius_pixels,
            units="pixels",
            normalize=False
        )

        local_mean = (
            linear.reduceNeighborhood(
                ee.Reducer.mean(), kernel
            )
            .rename("VV")
        )

        local_variance = (
            linear.reduceNeighborhood(
                ee.Reducer.variance(), kernel
            )
            .rename("VV")
        )

        # Approximate local noise variance.
        noise_variance = (
            local_variance.reduceNeighborhood(
                ee.Reducer.mean(), kernel
            )
            .rename("VV")
        )

        weight = (
            local_variance.subtract(noise_variance)
            .max(0)
            .divide(local_variance.max(1e-8))
            .clamp(0, 1)
        )

        filtered = local_mean.add(
            weight.multiply(
                linear.subtract(local_mean)
            )
        )

        # Convert filtered linear power back to dB.
        return (
            filtered.log()
            .multiply(10.0 / 2.302585092994046)
            .rename("VV")
        )

    @staticmethod
    def _mask_s2(image: Any) -> Any:
        """Mask invalid and cloudy Sentinel-2 pixels using SCL."""

        scl = image.select("SCL")

        # Exclude no-data, saturated pixels, cloud shadow,
        # unclassified pixels, clouds, cirrus and snow.
        mask = (
            scl.neq(0)
            .And(scl.neq(1))
            .And(scl.neq(3))
            .And(scl.neq(7))
            .And(scl.neq(8))
            .And(scl.neq(9))
            .And(scl.neq(10))
            .And(scl.neq(11))
        )

        return image.updateMask(mask).select(
            ["B3", "B4", "B8", "B11"]
        )
