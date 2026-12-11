"""Fetch herb and ore item records (their node_spots = where the nodes spawn) into the cache.

    uv run --directory mcp python ../tools/crawl_nodes.py
"""
import sys

from wowguide_mcp import everlook

# item -> (kind, node name as the gathering module knows it)
NODES = {
    2447: ("herb", "Peacebloom"), 765: ("herb", "Silverleaf"), 2449: ("herb", "Earthroot"), 785: ("herb", "Mageroyal"),
    2450: ("herb", "Briarthorn"), 3820: ("herb", "Stranglekelp"), 2453: ("herb", "Bruiseweed"), 3355: ("herb", "Wild Steelbloom"),
    3369: ("herb", "Grave Moss"), 3356: ("herb", "Kingsblood"), 3357: ("herb", "Liferoot"), 3818: ("herb", "Fadeleaf"),
    3821: ("herb", "Goldthorn"), 3358: ("herb", "Khadgar's Whisker"), 3819: ("herb", "Wintersbite"), 4625: ("herb", "Firebloom"),
    8831: ("herb", "Purple Lotus"), 8836: ("herb", "Arthas' Tears"), 8838: ("herb", "Sungrass"), 8839: ("herb", "Blindweed"),
    8845: ("herb", "Ghost Mushroom"), 8846: ("herb", "Gromsblood"), 13464: ("herb", "Golden Sansam"), 13463: ("herb", "Dreamfoil"),
    13465: ("herb", "Mountain Silversage"), 13466: ("herb", "Plaguebloom"), 13467: ("herb", "Icecap"), 13468: ("herb", "Black Lotus"),
    2770: ("mine", "Copper Vein"), 2771: ("mine", "Tin Vein"), 2775: ("mine", "Silver Vein"), 2772: ("mine", "Iron Deposit"),
    2776: ("mine", "Gold Vein"), 3858: ("mine", "Mithril Deposit"), 7911: ("mine", "Truesilver Deposit"),
    11370: ("mine", "Dark Iron Deposit"), 10620: ("mine", "Small Thorium Vein"),
}

if __name__ == "__main__":
    for iid in NODES:
        try:
            everlook.item(iid)
        except Exception as e:  # noqa: BLE001
            print(f"item {iid}: {e}", flush=True)
    everlook.flush()
    print("DONE", flush=True)
    sys.exit(0)
