"""Product group classification based on SKU prefixes."""

# Ordered list of (prefix_test_function, group_name) pairs.
# Order matters: more specific patterns are checked first.
PRODUCT_GROUP_RULES = [
    # Boyshort variants (must check before generic boyshort)
    (lambda s: s.startswith("ev-bshort-beige-hf"), "Boyshort Beige HF"),
    (lambda s: s.startswith("ev-bshort-fc-hf"), "Boyshort FC HF"),
    (lambda s: s.startswith("ev-bshort-beige") and "hf" not in s, "Boyshort Beige"),
    (lambda s: s.startswith("ev-bshort-fc") and "hf" not in s, "Boyshort FC"),
    (lambda s: s.startswith("ev-bshort-") and "hf" in s and "beige" not in s and "fc" not in s, "Boyshort HF"),
    (lambda s: s.startswith("ev-bshort-5x") and "beige" not in s and "fc" not in s and "hf" not in s, "Boyshort"),
    # 1-pack variants
    (lambda s: s.startswith("ev-og-1x-beige"), "OG Beige 1-Pack"),
    (lambda s: s.startswith("ev-og-1x-black"), "OG Black 1-Pack"),
    (lambda s: s.startswith("ev-hw-1x-beige"), "HW Beige 1-Pack"),
    (lambda s: s.startswith("ev-hw-1x-black"), "HW Black 1-Pack"),
    (lambda s: s.startswith("ev-9055-1x-pink"), "9055 Pink 1-Pack"),
    (lambda s: s.startswith("ev-9055-1x-brown"), "9055 Brown 1-Pack"),
    # 9055 variants (HF before main)
    (lambda s: s.startswith("ev-9055-hf"), "9055 HF"),
    (lambda s: s.startswith("ev-9055-beige"), "9055 Beige"),
    (lambda s: s.startswith("ev-9055-black"), "9055 Black"),
    (lambda s: s.startswith("ev-new-9055"), "9055 Pastel"),
    (lambda s: s.startswith("ev-bp-9055"), "9055 Blush"),
    (lambda s: s.startswith("ev-9055-5x"), "9055 Main"),
    # OG variants
    (lambda s: s.startswith("ev-og-hf"), "OG HF"),
    (lambda s: s.startswith("ev-pp-og"), "OG Main"),
    # HW variants
    (lambda s: s.startswith("ev-hw-hf"), "HW HF"),
    (lambda s: s.startswith("ev-pp-hw"), "HW Main"),
    # Hipster
    (lambda s: s.startswith("ev-hip-hf"), "Hipster HF"),
    (lambda s: s.startswith("ev-hip-5x") and "hf" not in s, "Hipster"),
    # Bikini
    (lambda s: s.startswith("ev-bik-hf"), "Bikini HF"),
    (lambda s: s.startswith("ev-bik-5x") and "hf" not in s, "Bikini"),
    # French
    (lambda s: s.startswith("ev-french-hf"), "French HF"),
    (lambda s: s.startswith("ev-french-5x") and "hf" not in s, "French"),
    # Other product lines
    (lambda s: s.startswith("ev-mens"), "Mens"),
    (lambda s: s.startswith("ev-suphw"), "Super HW"),
    (lambda s: s.startswith("ev-sw"), "Shapewear"),
]

# Canonical group order for sorting output
GROUP_ORDER = [
    "9055 Main", "OG Main", "HW Main",
    "9055 HF", "OG HF", "HW HF",
    "Boyshort", "Boyshort Beige", "Boyshort FC",
    "Boyshort HF", "Boyshort Beige HF", "Boyshort FC HF",
    "OG Beige 1-Pack", "OG Black 1-Pack",
    "HW Beige 1-Pack", "HW Black 1-Pack",
    "9055 Pink 1-Pack", "9055 Brown 1-Pack",
    "9055 Pastel", "9055 Blush",
    "Hipster", "Hipster HF",
    "Bikini", "Bikini HF",
    "French", "French HF",
    "Mens", "Super HW",
    "9055 Beige", "9055 Black",
    "Shapewear",
]

# Size sort order
SIZE_ORDER = [
    "xxs", "xs", "s", "m", "l", "xl", "xxl", "2xl", "3xl", "4xl", "5xl",
]


def classify_sku(sku: str) -> str:
    """Return the product group name for a given SKU, or 'Unknown'."""
    sku_lower = sku.lower().strip()
    for test_fn, group_name in PRODUCT_GROUP_RULES:
        if test_fn(sku_lower):
            return group_name
    return "Unknown"


def extract_size(sku: str) -> str:
    """Extract the size token from a SKU for sorting purposes."""
    sku_lower = sku.lower().strip()
    parts = sku_lower.split("-")
    # Size is typically the last segment
    for part in reversed(parts):
        if part in SIZE_ORDER:
            return part
    return ""


def size_sort_key(sku: str) -> int:
    """Return numeric sort key for the size portion of a SKU."""
    size = extract_size(sku)
    if size in SIZE_ORDER:
        return SIZE_ORDER.index(size)
    return 999


def group_sort_key(group_name: str) -> int:
    """Return numeric sort key for product group ordering."""
    if group_name in GROUP_ORDER:
        return GROUP_ORDER.index(group_name)
    return 999
