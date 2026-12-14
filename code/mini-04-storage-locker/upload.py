"""
upload.py - put ShopNest's export into the storage account, then show what's there.

Run:  python upload.py
Safe to run again: every upload overwrites the blob with the same name.
"""

from locker import IMAGES, LAKE, clients, folder_tree, get_settings, load_zones, upload_all

settings = get_settings()
blobs, tables = clients(settings)
print(f"Reading ShopNest's export from {settings['source']}")

done = upload_all(blobs, settings["source"])
uploaded = [d for d in done if d["result"] == "uploaded"]
lake_files = [d for d in uploaded if d["container"] == LAKE]
image_files = [d for d in uploaded if d["container"] == IMAGES]
skipped = [d["blob"] for d in done if d["result"] != "uploaded"]
print(f"Uploaded {len(lake_files)} files to '{LAKE}' "
      f"({sum(d['size_kb'] for d in lake_files):,.1f} KB) and {len(image_files)} images to '{IMAGES}'.")
if skipped:
    print(f"Skipped {len(skipped)} blobs already in the Archive tier (they can't be overwritten while offline).")

print(f"\nContainer '{LAKE}':")
print("\n".join(folder_tree(blobs, LAKE)))

print(f"\nLoaded {load_zones(tables)} delivery zones into the table 'deliveryzones'.")
