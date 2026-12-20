#!/usr/bin/env python3
"""Fetch PoE2 currency prices from poe.ninja and write data.json.

Prices are converted to Exalted Orbs. poe.ninja exchange overview uses
Divine Orb as primary currency: core.rates.exalted = exalted per divine,
core.rates.chaos = chaos per divine, lines[].primaryValue = price in divine.
Stdlib only.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = "https://poe.ninja/poe2/api/economy"
TYPES = [
    "Currency", "Ritual", "Runes", "Essences", "SoulCores", "Idols",
    "Fragments", "Expedition", "Delirium", "Breach", "Verisium", "Abyss",
    "UncutGems", "LineageSupportGems",
]
CATEGORY_ZH = {
    "Currency": "通货", "Ritual": "祭祀", "Runes": "符文",
    "Essences": "精华", "SoulCores": "灵核", "Idols": "神像",
    "Fragments": "碎片", "Expedition": "探险", "Delirium": "谵妄",
    "Breach": "裂隙", "Verisium": "维里西姆", "Abyss": "深渊",
    "UncutGems": "未切割宝石", "LineageSupportGems": "传承辅助宝石",
}
# Common simplified-Chinese names (best effort; search also matches English).
NAME_ZH = {
    "Divine Orb": "神圣石", "Exalted Orb": "崇高石", "Chaos Orb": "混沌石",
    "Orb of Alchemy": "点金石", "Orb of Transmutation": "蜕变石",
    "Orb of Augmentation": "增幅石", "Regal Orb": "富豪石",
    "Orb of Chance": "机会石", "Vaal Orb": "瓦尔宝珠",
    "Orb of Annulment": "剥离石", "Mirror of Kalandra": "卡兰德的魔镜",
    "Gemcutter's Prism": "宝石匠的棱镜", "Glassblower's Bauble": "玻璃弹珠",
    "Armourer's Scrap": "护甲片", "Blacksmith's Whetstone": "磨刀石",
    "Arcanist's Etcher": "奥术师蚀刻器", "Scroll of Wisdom": "知识卷轴",
    "Lesser Jeweller's Orb": "次级工匠石",
    "Greater Jeweller's Orb": "高级工匠石",
    "Perfect Jeweller's Orb": "完美工匠石",
    "Artificer's Orb": "工匠石", "Orb of Extraction": "萃取石",
}
UA = "Mozilla/5.0 (compatible; poe2-prices-site/1.0; +https://github.com)"


def get_json(url):
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # retry once
            last = e
            time.sleep(2)
    raise last


def main():
    leagues = get_json(f"{BASE}/leagues")
    league = leagues[0]["id"] if leagues else "Standard"
    items, skipped = [], []
    divine_in_exalted = chaos_in_exalted = None
    for t in TYPES:
        url = (f"{BASE}/exchange/current/overview?"
               + urllib.parse.urlencode({"league": league, "type": t}))
        try:
            d = get_json(url)
        except Exception as e:
            print(f"skip {t}: {e}", file=sys.stderr)
            skipped.append(t)
            time.sleep(1)
            continue
        core = d.get("core", {})
        rates = core.get("rates", {})
        ex_per_div = rates.get("exalted")
        chaos_per_div = rates.get("chaos")
        if not ex_per_div:
            print(f"skip {t}: no exalted rate", file=sys.stderr)
            skipped.append(t)
            time.sleep(1)
            continue
        divine_in_exalted = ex_per_div
        if chaos_per_div:
            chaos_in_exalted = ex_per_div / chaos_per_div
        meta = {i["id"]: i for i in d.get("items", [])}
        for line in d.get("lines", []):
            m = meta.get(line["id"], {})
            name = m.get("name", line["id"])
            divine_price = line.get("primaryValue")
            if divine_price is None:
                continue
            spark = line.get("sparkline") or {}
            items.append({
                "id": line["id"],
                "name": name,
                "nameZh": NAME_ZH.get(name, ""),
                "category": t,
                "categoryZh": CATEGORY_ZH.get(t, t),
                "exalted": round(divine_price * ex_per_div, 4),
                "divine": round(divine_price, 6),
                "change7d": spark.get("totalChange"),
                "volume": line.get("volumePrimaryValue"),
                "icon": m.get("image", ""),
            })
        print(f"{t}: {len(d.get('lines', []))} lines")
        time.sleep(1)  # be polite
    items.sort(key=lambda x: -x["exalted"])
    out = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "league": league,
        "divineInExalted": divine_in_exalted,
        "chaosInExalted": round(chaos_in_exalted, 4) if chaos_in_exalted else None,
        "skippedTypes": skipped,
        "count": len(items),
        "items": items,
    }
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "data.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"wrote {path}: {len(items)} items, league={league}, "
          f"1 divine = {divine_in_exalted} exalted, skipped={skipped}")


if __name__ == "__main__":
    main()
