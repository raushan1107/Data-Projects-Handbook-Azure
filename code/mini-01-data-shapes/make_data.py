"""
make_data.py - create ShopNest's (fictional) data export and convert it.

Run it with:  python make_data.py
It writes data/raw/ (what the client sends) and data/converted/ (what we make),
then prints what it found. Run it again any time: the seed keeps it identical.
"""

import sys

from shapes import column_read_race, convert_orders, list_raw_files, make_dataset

# Some Windows terminals can't print every character; replace instead of crashing
sys.stdout.reconfigure(errors="replace")

counts = make_dataset()
print(f"Created {counts['orders']:,} orders, {counts['products']} products, {counts['reviews']} reviews\n")

print("Files ShopNest sent us:")
for f in list_raw_files():
    if "reviews/" in f["file"] and not f["file"].endswith("01.txt"):
        continue  # show one review file, not twelve
    print(f"  {f['file']:<28} {f['shape']:<16} {f['size_kb']:>8} KB")
print("  (...plus 11 more review_XX.txt files)\n")

print("Same orders, three formats:")
print(convert_orders().to_string(index=False), "\n")

print("Reading only 3 of 10 columns:")
print(column_read_race()[["format", "columns_read", "read_ms"]].to_string(index=False))
