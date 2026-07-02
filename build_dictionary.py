import json
from pathlib import Path

BASE = Path(__file__).parent
OUT = BASE / "dutch_dictionary.json"

WORDS = {
    "rekening houden met": "take into account",
    "in de gaten houden": "keep an eye on",
    "met name": "especially",
    "op het gebied van": "in the field of",
    "ten opzichte van": "compared with",
    "afhankelijk van": "depending on",
    "aan de hand van": "based on / using",
    "van toepassing": "applicable",
    "in aanmerking komen": "to be eligible",
    "op de hoogte zijn": "to be aware / informed",
    "aanvragen": "to apply for / request",
    "afspraak": "appointment",
    "belasting": "tax",
    "verzekering": "insurance",
    "gemeente": "municipality",
    "overheid": "government",
    "uitkering": "benefit / allowance",
    "inkomen": "income",
    "werkgever": "employer",
    "werknemer": "employee",
    "onderzoek": "research",
    "ontwikkeling": "development",
    "maatregel": "measure",
    "veiligheid": "safety",
    "gezondheid": "health",
    "omgeving": "environment",
    "waarschijnlijk": "probably / likely",
    "gemiddeld": "average",
    "verschil": "difference",
    "voordeel": "advantage",
    "nadeel": "disadvantage",
    "verstandig": "sensible / wise",
    "keuze": "choice",
    "garantie": "warranty",
    "onderhoud": "maintenance",
    "proefrit": "test drive",
    "voertuig": "vehicle",
    "versnelling": "gear"
}

# 按词组长度排序：长词组优先，避免先匹配短词
WORDS = dict(sorted(WORDS.items(), key=lambda x: len(x[0]), reverse=True))

OUT.write_text(
    json.dumps(WORDS, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print(f"完成：已生成 {OUT}")
print(f"词条数：{len(WORDS)}")
