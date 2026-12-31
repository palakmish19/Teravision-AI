import ee
from app.satellite.earth_engine import get_ee_service

service = get_ee_service()
service.initialize()

geometry = ee.Geometry.Rectangle([92.68, 24.743, 92.878, 24.923])
jrc = ee.Image("JRC/GSW1_4/GlobalSurfaceWater")

print("Dataset: JRC/GSW1_4/GlobalSurfaceWater")
print("Bands:", jrc.bandNames().getInfo())

for band in ["occurrence", "seasonality"]:
    result = jrc.select(band).reduceRegion(
        reducer=ee.Reducer.minMax().combine(
            reducer2=ee.Reducer.mean(),
            sharedInputs=True
        ),
        geometry=geometry,
        scale=30,
        maxPixels=10000000
    ).getInfo()

    print(f"\n{band}: {result}")

