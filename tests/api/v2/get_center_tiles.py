import os
import requests
from PIL import Image
from io import BytesIO

API_BASE = "http://localhost:8011"
COG_URL = "s3://geotiffs/orthomosaic/CANANDE3_cog.tif"

def get_center_patch_bbox():
    # 1. Get info (to get the geographic bounds)
    print("📡 Fetching metadata...")
    info_res = requests.get(f"{API_BASE}/cog/info", params={"url": COG_URL})
    if info_res.status_code != 200:
        print(f"❌ Error: {info_res.json()}")
        return

    meta = info_res.json()
    bounds = meta["bounds"] # [min_lon, min_lat, max_lon, max_lat]
    
    # 2. Calculate geographic center
    center_lon = (bounds[0] + bounds[2]) / 2
    center_lat = (bounds[1] + bounds[3]) / 2
    
    # Define a small buffer (approx ~0.001 degrees for a patch)
    # We will let 'width' and 'height' parameters force the 800x800 size
    buffer = 0.002 
    min_lon = center_lon - buffer
    min_lat = center_lat - buffer
    max_lon = center_lon + buffer
    max_lat = center_lat + buffer

    # 3. Use the bbox endpoint
    # Format: /cog/bbox/{min_lon},{min_lat},{max_lon},{max_lat}.png
    bbox_url = f"{API_BASE}/cog/bbox/{min_lon},{min_lat},{max_lon},{max_lat}.png"
    
    print(f"📡 Requesting BBox: {bbox_url}")
    
    params = {
        "url": COG_URL,
        "width": 800,  # Forces output to 800px
        "height": 800  # Forces output to 800px
    }
    
    response = requests.get(bbox_url, params=params)

    if response.status_code == 200:
        img = Image.open(BytesIO(response.content))
        img.save("test_patches/center_patch_bbox.png")
        print(f"✅ Success! Saved 800x800 patch to center_patch_bbox.png")
        # img.show()
    else:
        print(f"❌ Failed with status {response.status_code}")
        print(f"Response: {response.text}")
        print("\n💡 TIP: Check http://localhost:8011/docs to see the exact endpoint names.")

if __name__ == "__main__":
    get_center_patch_bbox()