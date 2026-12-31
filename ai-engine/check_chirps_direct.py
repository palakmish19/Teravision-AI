import ee
from app.satellite.earth_engine import get_ee_service

get_ee_service().initialize()

aoi = ee.Geometry.Point([92.7789, 24.8333]).buffer(10000)

for dataset_id in [
    "UCSB-CHC/CHIRPS/V3/DAILY_RNL",
    "UCSB-CHC/CHIRPS/V3/DAILY_SAT",
]:
    print("\nDATASET:", dataset_id, flush=True)
    collection = ee.ImageCollection(dataset_id)
    print("Total images:", collection.size().getInfo(), flush=True)

    filtered = (
        collection
        .filterBounds(aoi)
        .filterDate("2022-06-01", "2022-07-01")
    )

    count = filtered.size().getInfo()
    print("Silchar June images:", count, flush=True)

    if count:
        first = ee.Image(filtered.first())
        print("Bands:", first.bandNames().getInfo(), flush=True)
        print("First date:", ee.Date(
            first.get("system:time_start")
        ).format("YYYY-MM-dd").getInfo(), flush=True)
        print("Rainfall:", first.select("precipitation").reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=aoi,
            scale=5566,
            maxPixels=1000000
        ).getInfo(), flush=True)
