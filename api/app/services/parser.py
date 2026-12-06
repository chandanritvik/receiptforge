from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from ..config import Settings

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

CURRENCY_SYMBOLS = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
    "¥": "JPY",
    "₩": "KRW",
    "R$": "BRL",
}

CURRENCY_CODES = {
    "USD",
    "EUR",
    "GBP",
    "INR",
    "CAD",
    "AUD",
    "JPY",
    "CHF",
    "SEK",
    "NOK",
    "DKK",
    "SGD",
    "HKD",
    "NZD",
    "CNY",
    "BRL",
    "MXN",
    "ZAR",
    "AED",
}

MONEY_AT_END = re.compile(
    r"(?<![\d.,])(?P<amount>-?(?:[$€£₹¥₩]\s*)?"
    r"(?:\d{1,3}(?:[ .,]\d{3})+(?:[.,]\d{2})?|\d+(?:[.,]\d{2})?))"
    r"(?:\s*(?P<code>USD|EUR|GBP|INR|CAD|AUD|JPY|CHF|SEK|NOK|DKK|SGD|HKD|NZD|CNY|BRL|MXN|ZAR|AED))?"
    r"\s*$",
    re.IGNORECASE,
)

GENERIC_VENDOR_LINES = {
    "invoice",
    "receipt",
    "tax invoice",
    "sales receipt",
    "cash receipt",
    "purchase order",
    "statement",
    "bill",
    "bill to",
    "ship to",
    "receipt copy",
    "duplicate receipt",
}

DATE_CONTEXT = re.compile(r"\b(date|dated|invoice date|receipt date|issued)\b", re.I)


@dataclass
class ParsedLineItem:
    description: str
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    amount: Decimal | None = None
    tax_amount: Decimal | None = None


@dataclass
class ParsedDocument:
    vendor: str | None = None
    doc_date: date | None = None
    currency: str = "USD"
    subtotal: Decimal | None = None
    tax: Decimal | None = None
    total: Decimal | None = None
    invoice_number: str | None = None
    category: str | None = None
    line_items: list[ParsedLineItem] = field(default_factory=list)
    fields_found: dict[str, bool] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    confidence: float = 0.0


def parse_money(raw: str) -> Decimal | None:
    """Parse common US and European money representations."""
    if not raw:
        return None
    value = raw.strip().replace("\u00a0", "").replace(" ", "")
    value = re.sub(r"^[^\d\-]+", "", value)
    value = re.sub(r"[^\d,.\-]+$", "", value)
    negative = value.startswith("-")
    value = value.lstrip("-")
    if not value:
        return None
    if "," in value and "." in value:
        if value.rfind(",") > value.rfind("."):
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif "," in value:
        if re.fullmatch(r"\d{1,3}(,\d{3})+", value):
            value = value.replace(",", "")
        elif re.fullmatch(r"\d+,\d{1,2}", value):
            value = value.replace(",", ".")
        else:
            value = value.replace(",", "")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return None
    if amount.is_nan() or amount.is_infinite():
        return None
    return -amount if negative else amount


def _clean_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if line:
            lines.append(line)
    return lines


def _make_date(year: int, month: int, day: int) -> date | None:
    if year < 100:
        year = 2000 + year if year < 70 else 1900 + year
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _date_candidates(text: str, date_order: str = "auto") -> list[tuple[int, date, bool]]:
    """Return (position, date, has_date_context)."""
    found: list[tuple[int, date, bool]] = []

    for match in re.finditer(r"\b((?:19|20)\d{2})-(\d{1,2})-(\d{1,2})\b", text):
        parsed = _make_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if parsed:
            context = bool(DATE_CONTEXT.search(text[max(0, match.start() - 40) : match.start()]))
            found.append((match.start(), parsed, context))

    month_names = "|".join(MONTHS)
    for match in re.finditer(
        rf"\b({month_names})[a-z]*\.?\s+(\d{{1,2}}),?\s+((?:19|20)\d{{2}})\b",
        text,
        re.IGNORECASE,
    ):
        month = MONTHS[match.group(1).lower()[:3]]
        parsed = _make_date(int(match.group(3)), month, int(match.group(2)))
        if parsed:
            context = bool(DATE_CONTEXT.search(text[max(0, match.start() - 40) : match.start()]))
            found.append((match.start(), parsed, context))

    for match in re.finditer(
        rf"\b(\d{{1,2}})\s+({month_names})[a-z]*\.?,?\s+((?:19|20)\d{{2}})\b",
        text,
        re.IGNORECASE,
    ):
        month = MONTHS[match.group(2).lower()[:3]]
        parsed = _make_date(int(match.group(3)), month, int(match.group(1)))
        if parsed:
            context = bool(DATE_CONTEXT.search(text[max(0, match.start() - 40) : match.start()]))
            found.append((match.start(), parsed, context))

    for match in re.finditer(r"\b(\d{1,2})[./-](\d{1,2})[./-]((?:19|20)?\d{2})\b", text):
        first, second = int(match.group(1)), int(match.group(2))
        year = int(match.group(3))
        # Ignore things that are obviously not dates (e.g. 12/2024 handled as month/year below)
        if first > 31 or second > 31:
            continue
        order = _guess_date_order(first, second, date_order)
        if order == "dmy":
            parsed = _make_date(year, second, first)
        else:
            parsed = _make_date(year, first, second)
        if parsed:
            context = bool(DATE_CONTEXT.search(text[max(0, match.start() - 40) : match.start()]))
            found.append((match.start(), parsed, context))

    return found


def _guess_date_order(first: int, second: int, date_order: str = "auto") -> str:
    if date_order in {"mdy", "dmy"}:
        return date_order
    if first > 12 and second <= 12:
        return "dmy"
    return "mdy"


def extract_date(text: str, date_order: str = "auto") -> date | None:
    candidates = _date_candidates(text, date_order)
    if not candidates:
        return None
    contextual = [item for item in candidates if item[2]]
    pool = contextual or candidates
    return min(pool, key=lambda item: item[0])[1]


def extract_vendor(lines: list[str]) -> str | None:
    def clean(candidate: str) -> str | None:
        candidate = re.sub(
            r"^(from|vendor|merchant|seller|supplier|sold by)\s*[:\-]\s*",
            "",
            candidate,
            flags=re.I,
        )
        candidate = candidate.strip(" -|*#:;,")
        if not (2 <= len(candidate) <= 120):
            return None
        lower = candidate.lower()
        if lower in GENERIC_VENDOR_LINES:
            return None
        if any(token in lower for token in ("invoice", "receipt", "www.", "http://", "https://")):
            return None
        if "@" in candidate or re.fullmatch(r"[\d\s()+\-./]+", candidate):
            return None
        if not re.search(r"[A-Za-z]{2}", candidate):
            return None
        if len(re.findall(r"\d", candidate)) > len(candidate) / 2:
            return None
        if MONEY_AT_END.search(candidate):
            return None
        return candidate

    for line in lines[:10]:
        direct = re.match(
            r"^(?:from|vendor|merchant|seller|supplier|sold by)\s*[:\-]\s*(.+)$",
            line,
            re.I,
        )
        if direct:
            cleaned = clean(direct.group(1))
            if cleaned:
                return cleaned

    for line in lines[:6]:
        cleaned = clean(line)
        if cleaned:
            return cleaned
    return None


def _amount_on_line(line: str) -> Decimal | None:
    match = MONEY_AT_END.search(line.strip())
    if not match:
        return None
    return parse_money(match.group("amount"))


def _find_labeled_amount(
    lines: list[str], include: tuple[str, ...], exclude: tuple[str, ...] = ()
) -> Decimal | None:
    for line in reversed(lines):
        lower = line.lower()
        if any(bad in lower for bad in exclude):
            continue
        if any(token in lower for token in include):
            amount = _amount_on_line(line)
            if amount is not None:
                return amount
    return None


def extract_currency(text: str, default: str = "USD") -> tuple[str, bool]:
    upper = text.upper()
    for code in sorted(CURRENCY_CODES, key=len, reverse=True):
        if re.search(rf"(?<![A-Z]){re.escape(code)}(?![A-Z])", upper):
            return code, True
    for symbol, code in CURRENCY_SYMBOLS.items():
        if symbol in text:
            return code, True
    return default, False


def extract_invoice_number(text: str) -> str | None:
    patterns = [
        r"(?:invoice|inv|receipt|bill)\s*(?:no\.?|number|num|#|id)\s*[:#\-]?\s*([A-Za-z0-9][A-Za-z0-9._/\-]{1,40})",
        r"(?:invoice|receipt|bill)\s*[:#\-]\s*([A-Za-z0-9][A-Za-z0-9._/\-]{1,40})",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            value = match.group(1).strip(" .:-")
            lower = value.lower()
            if lower in {"no", "number", "num", "date", "total", "amount", "receipt"}:
                continue
            if re.fullmatch(r"(?:19|20)\d{2}", value):
                continue
            if re.fullmatch(r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}", value):
                continue
            return value
    return None


CATEGORY_RULES: list[tuple[tuple[str, ...], str]] = [
    (("supermarket", "grocery", "groceries", "market", "produce"), "Groceries"),
    (("restaurant", "cafe", "coffee", "pizza", "bakery", "bar ", "pub "), "Meals"),
    (("hotel", "inn", "airbnb", "lodging", "resort"), "Lodging"),
    (("airline", "airways", "flight", "airport", "train", "railway"), "Travel"),
    (("uber", "lyft", "taxi", "parking", "toll", "metro", "transit"), "Transport"),
    (("fuel", "gas station", "petrol", "shell", "chevron", "exxon"), "Fuel"),
    (
        (
            "staples",
            "office depot",
            "officeworks",
            "office supply",
            "stationery",
            "furniture",
            "desk",
        ),
        "Office Supplies",
    ),
    (("software", "saas", "subscription", "license", "licence"), "Software"),
    (("aws", "amazon web services", "google cloud", "azure", "digitalocean"), "Cloud"),
    (("electric", "water bill", "utility", "internet", "telecom", "mobile"), "Utilities"),
    (("pharmacy", "hospital", "clinic", "medical"), "Healthcare"),
    (("hotel", "conference", "event", "ticket"), "Events"),
]


def extract_category(text: str) -> str | None:
    lower = text.lower()
    for keywords, category in CATEGORY_RULES:
        if any(keyword in lower for keyword in keywords):
            return category
    return None


def _parse_unit_and_quantity(description: str) -> tuple[str, Decimal | None, Decimal | None]:
    # "2 x 4.50", "2 @ $4.50", or two trailing numbers "2 4.50"
    match = re.search(
        r"(?:^|\s)(\d+(?:\.\d+)?)\s*(?:x|@)\s*(?:[$€£₹¥]\s*)?(\d+(?:[.,]\d{2}))\s*$",
        description,
        re.IGNORECASE,
    )
    if not match:
        match = re.search(
            r"\s(\d+(?:\.\d+)?)\s+(?:[$€£₹¥]\s*)?(\d+(?:[.,]\d{2}))\s*$",
            description,
        )
    if match:
        quantity = parse_money(match.group(1))
        unit_price = parse_money(match.group(2))
        return description[: match.start()].strip(" -|*@"), quantity, unit_price
    return description, None, None


def extract_line_items(lines: list[str]) -> list[ParsedLineItem]:
    header_index: int | None = None
    for index, line in enumerate(lines[:50]):
        lower = line.lower()
        if "description" in lower and any(
            token in lower for token in ("amount", "price", "total", "qty", "quantity")
        ):
            header_index = index
            break

    start = (header_index + 1) if header_index is not None else 0
    stop = len(lines)
    stop_re = re.compile(
        r"\b(sub[ -]?total|total|tax|vat|gst|amount due|balance due|amount paid|change)\b",
        re.IGNORECASE,
    )
    for index in range(start, len(lines)):
        if stop_re.search(lines[index]):
            stop = index
            break

    metadata_tokens = (
        "description",
        "quantity",
        "unit price",
        "qty",
        "amount",
        "invoice",
        "receipt no",
        "receipt #",
        "date:",
        "dated:",
        "time:",
        "phone",
        "tel:",
        "fax",
        "email",
        "www.",
        "http",
        "cashier",
        "customer",
        "order no",
        "order #",
    )

    items: list[ParsedLineItem] = []
    for line in lines[start:stop]:
        if len(items) >= 100:
            break
        lower = line.lower()
        if any(token in lower for token in metadata_tokens):
            continue
        if not re.search(r"[A-Za-z]{2}", line):
            continue
        match = MONEY_AT_END.search(line)
        if not match:
            continue
        amount = parse_money(match.group("amount"))
        if amount is None:
            continue
        description = line[: match.start()].strip(" -|*@")
        description = re.sub(r"^\d{1,3}[.)]\s*", "", description)
        description, quantity, unit_price = _parse_unit_and_quantity(description)
        if not description:
            continue
        items.append(
            ParsedLineItem(
                description=description[:500],
                quantity=quantity,
                unit_price=unit_price,
                amount=amount,
            )
        )
    return items


def parse_document_text(text: str, settings: Settings) -> ParsedDocument:
    result = ParsedDocument(currency=settings.default_currency)
    lines = _clean_lines(text or "")
    if not lines:
        result.warnings.append("No text could be extracted from this document.")
        result.fields_found = {
            "vendor": False,
            "date": False,
            "total": False,
            "tax": False,
            "invoice_number": False,
            "currency": False,
            "line_items": False,
        }
        return result

    combined = "\n".join(lines)
    result.vendor = extract_vendor(lines)
    result.doc_date = extract_date(combined, settings.date_order)
    result.currency, currency_explicit = extract_currency(
        combined, settings.default_currency
    )
    result.invoice_number = extract_invoice_number(combined)

    result.total = _find_labeled_amount(
        lines,
        include=("grand total", "amount due", "balance due", "total due", "total"),
        exclude=("subtotal", "sub total", "tax", "vat", "gst", "items"),
    )
    result.tax = _find_labeled_amount(
        lines,
        include=("sales tax", "total tax", "tax amount", "vat", "gst", "tax"),
        exclude=(
            "tax id",
            "tax no",
            "tax reg",
            "tax invoice",
            "tax rate",
            "taxable",
            "subtotal",
        ),
    )
    result.subtotal = _find_labeled_amount(
        lines,
        include=("subtotal", "sub total", "sub-total", "net amount"),
        exclude=("tax", "total"),
    )

    if result.total is None and result.subtotal is not None:
        result.total = result.subtotal + (result.tax or Decimal("0"))
    if result.subtotal is None and result.total is not None and result.tax is not None:
        candidate = result.total - result.tax
        if candidate >= 0:
            result.subtotal = candidate

    result.line_items = extract_line_items(lines)
    # Classify from the vendor first; addresses often contain misleading words
    # such as "Market Street".
    result.category = extract_category(result.vendor or combined)

    result.fields_found = {
        "vendor": result.vendor is not None,
        "date": result.doc_date is not None,
        "total": result.total is not None,
        "tax": result.tax is not None,
        "invoice_number": result.invoice_number is not None,
        "currency": currency_explicit,
        "line_items": bool(result.line_items),
    }

    if not result.vendor:
        result.warnings.append("Vendor was not detected; please review.")
    if not result.doc_date:
        result.warnings.append("Date was not detected; please review.")
    if result.total is None:
        result.warnings.append("Total was not detected; please review.")

    found = sum(
        1
        for key in ("vendor", "date", "total", "tax", "invoice_number", "line_items")
        if result.fields_found.get(key)
    )
    result.confidence = round(min(1.0, 0.1 + found / 6 * 0.85), 3)
    if not currency_explicit:
        result.warnings.append(
            f"No currency marker found; defaulted to {settings.default_currency}."
        )
    return result


def parse_iso_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value.strip())
    if not match:
        return None
    return _make_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
