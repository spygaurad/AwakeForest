import os
import requests
from io import BytesIO
from PIL import Image

API_BASE = "http://localhost:8011"
COG_URL = "s3://geotiffs/orthomosaic/CANANDE3_cog.tif"
PATCH_SIZE_PX = 800 

def get_zoom_patch(zoom_factor=0.0005):
    """
    zoom_factor: The smaller this number, the more 'zoomed in' the image.
    0.002 = Overview
    0.0005 = High detail
    0.0001 = Extreme detail (individual trees/objects)
    """
    # 1. Get info for center point
    info = requests.get(f"{API_BASE}/cog/info", params={"url": COG_URL}).json()
    bounds = info["bounds"]
    center_lon = (bounds[0] + bounds[2]) / 2
    center_lat = (bounds[1] + bounds[3]) / 2

    # 2. Apply the Zoom Factor
    # A smaller degree range means we are looking at a smaller piece of land
    min_lon = center_lon - zoom_factor
    min_lat = center_lat - zoom_factor
    max_lon = center_lon + zoom_factor
    max_lat = center_lat + zoom_factor

    # 3. Request from TiTiler
    bbox_url = f"{API_BASE}/cog/bbox/{min_lon},{min_lat},{max_lon},{max_lat}.png"
    
    # We force the output to 800x800. 
    # Because the BBox is tiny, TiTiler will pull the highest resolution pixels.
    params = {
        "url": COG_URL,
        "width": PATCH_SIZE_PX,
        "height": PATCH_SIZE_PX
    }
    
    print(f"🔍 Zooming in with factor {zoom_factor}...")
    res = requests.get(bbox_url, params=params)

    if res.status_code == 200:
        filename = f"test_patches/zoomed_patch_{zoom_factor}.png"
        with open(filename, "wb") as f:
            f.write(res.content)
        print(f"✅ Saved {filename}")
    else:
        print(f"❌ Failed: {res.text}")

if __name__ == "__main__":
    # Test different zoom levels
    get_zoom_patch(zoom_factor=0.001)  # Normal
    get_zoom_patch(zoom_factor=0.0002) # Very Zoomed In