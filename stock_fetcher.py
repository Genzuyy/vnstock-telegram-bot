"""Fetch end-of-day Vietnam stock prices (open, close, ceiling, floor, summary)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import requests

SSI_EXCHANGE_URLS = (
    "https://iboard-query.ssi.com.vn/stock/exchange/hose",
    "https://iboard-query.ssi.com.vn/stock/exchange/hnx",
    "https://iboard-query.ssi.com.vn/stock/exchange/upcom",
)
SSI_VN30_URL = "https://iboard-query.ssi.com.vn/stock/group/VN30"
VNDIRECT_PRICES_URL = "https://finfo-api.vndirect.com.vn/v4/stock_prices"

DEFAULT_VN30_SYMBOLS: frozenset[str] = frozenset({
    "ACB", "BID", "BSR", "CTG", "FPT", "GAS", "GVR", "HDB", "HPG", "LPB",
    "MBB", "MCH", "MSN", "MWG", "SAB", "SHB", "SSB", "SSI", "STB", "TCB",
    "TCX", "VCB", "VHM", "VIB", "VIC", "VJC", "VNM", "VPB", "VPL", "VRE",
})

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
    "Origin": "https://iboard.ssi.com.vn",
    "Referer": "https://iboard.ssi.com.vn/",
}

SECTOR_SYMBOL_OVERRIDES: dict[str, str] = {
    # Ngân hàng
    "VCB": "Ngân hàng", "BID": "Ngân hàng", "CTG": "Ngân hàng", "TCB": "Ngân hàng",
    "MBB": "Ngân hàng", "VPB": "Ngân hàng", "ACB": "Ngân hàng", "STB": "Ngân hàng",
    "HDB": "Ngân hàng", "TPB": "Ngân hàng", "VIB": "Ngân hàng", "LPB": "Ngân hàng",
    "EIB": "Ngân hàng", "MSB": "Ngân hàng", "OCB": "Ngân hàng", "SHB": "Ngân hàng",
    "SSB": "Ngân hàng", "NAB": "Ngân hàng",
    # Chứng khoán
    "SSI": "Chứng khoán", "VND": "Chứng khoán", "HCM": "Chứng khoán", "VCI": "Chứng khoán",
    "FTS": "Chứng khoán", "BSI": "Chứng khoán", "CTS": "Chứng khoán", "AGR": "Chứng khoán",
    "ORS": "Chứng khoán", "VIX": "Chứng khoán", "TVS": "Chứng khoán", "VDS": "Chứng khoán",
    "DSE": "Chứng khoán", "TCX": "Chứng khoán",
    # Bảo hiểm
    "BVH": "Bảo hiểm", "BMI": "Bảo hiểm", "BIC": "Bảo hiểm", "MIG": "Bảo hiểm", "PGI": "Bảo hiểm",
    # Bất động sản & KCN
    "VIC": "Bất động sản", "VHM": "Bất động sản", "VRE": "Bất động sản", "NVL": "Bất động sản",
    "KDH": "Bất động sản", "NLG": "Bất động sản", "DXG": "Bất động sản", "DIG": "Bất động sản",
    "PDR": "Bất động sản", "KBC": "Bất động sản", "SZC": "Bất động sản", "BCM": "Bất động sản",
    "TCH": "Bất động sản", "HDC": "Bất động sản", "HDG": "Bất động sản", "SCR": "Bất động sản",
    "NTL": "Bất động sản", "SIP": "Bất động sản", "PHR": "Bất động sản", "LHG": "Bất động sản",
    # Thép & Kim loại
    "HPG": "Thép & Kim loại", "HSG": "Thép & Kim loại", "NKG": "Thép & Kim loại",
    "SMC": "Thép & Kim loại", "TLH": "Thép & Kim loại", "POM": "Thép & Kim loại",
    # Công nghệ & Viễn thông
    "FPT": "Công nghệ & Viễn thông", "CMG": "Công nghệ & Viễn thông",
    "ELC": "Công nghệ & Viễn thông", "ITD": "Công nghệ & Viễn thông",
    "SAM": "Công nghệ & Viễn thông", "SGT": "Công nghệ & Viễn thông",
    # Bán lẻ & Thương mại
    "MWG": "Bán lẻ & Thương mại", "FRT": "Bán lẻ & Thương mại",
    "DGW": "Bán lẻ & Thương mại", "PNJ": "Bán lẻ & Thương mại", "PET": "Bán lẻ & Thương mại",
    # Thực phẩm & Đồ uống
    "VNM": "Thực phẩm & Đồ uống", "MSN": "Thực phẩm & Đồ uống", "SAB": "Thực phẩm & Đồ uống",
    "BHN": "Thực phẩm & Đồ uống", "KDC": "Thực phẩm & Đồ uống", "SBT": "Thực phẩm & Đồ uống",
    "DBC": "Thực phẩm & Đồ uống", "BAF": "Thực phẩm & Đồ uống", "PAN": "Thực phẩm & Đồ uống",
    "VHC": "Thực phẩm & Đồ uống", "ANV": "Thực phẩm & Đồ uống", "IDI": "Thực phẩm & Đồ uống",
    "FMC": "Thực phẩm & Đồ uống", "CMX": "Thực phẩm & Đồ uống", "MCH": "Thực phẩm & Đồ uống",
    # Dầu khí & Năng lượng
    "GAS": "Dầu khí & Năng lượng", "PLX": "Dầu khí & Năng lượng", "PVD": "Dầu khí & Năng lượng",
    "BSR": "Dầu khí & Năng lượng", "VPL": "Du lịch & Giải trí",
    "PVT": "Dầu khí & Năng lượng", "POW": "Dầu khí & Năng lượng", "NT2": "Dầu khí & Năng lượng",
    "PPC": "Dầu khí & Năng lượng", "GEG": "Dầu khí & Năng lượng", "PC1": "Dầu khí & Năng lượng",
    "REE": "Dầu khí & Năng lượng", "BCG": "Dầu khí & Năng lượng",
    # Vận tải & Logistics
    "GMD": "Vận tải & Logistics", "HAH": "Vận tải & Logistics", "VSC": "Vận tải & Logistics",
    "VJC": "Vận tải & Logistics", "HVN": "Vận tải & Logistics", "ACV": "Vận tải & Logistics",
    "SCS": "Vận tải & Logistics", "GSP": "Vận tải & Logistics", "VIP": "Vận tải & Logistics",
    # Hóa chất, Phân bón & Nhựa
    "DGC": "Hóa chất, Phân bón & Nhựa", "DPM": "Hóa chất, Phân bón & Nhựa",
    "DCM": "Hóa chất, Phân bón & Nhựa", "CSV": "Hóa chất, Phân bón & Nhựa",
    "BFC": "Hóa chất, Phân bón & Nhựa", "AAA": "Hóa chất, Phân bón & Nhựa",
    "BMP": "Hóa chất, Phân bón & Nhựa", "NTP": "Hóa chất, Phân bón & Nhựa",
    "DPR": "Hóa chất, Phân bón & Nhựa", "TRC": "Hóa chất, Phân bón & Nhựa",
    "GVR": "Hóa chất, Phân bón & Nhựa",
    # Xây dựng & Vật liệu
    "CTD": "Xây dựng & Vật liệu", "VCG": "Xây dựng & Vật liệu", "HHV": "Xây dựng & Vật liệu",
    "CII": "Xây dựng & Vật liệu", "LCG": "Xây dựng & Vật liệu", "FCN": "Xây dựng & Vật liệu",
    "HT1": "Xây dựng & Vật liệu", "VGC": "Xây dựng & Vật liệu", "KSB": "Xây dựng & Vật liệu",
    "DHA": "Xây dựng & Vật liệu", "CTR": "Xây dựng & Vật liệu", "GEX": "Xây dựng & Vật liệu",
    # Hàng tiêu dùng & Dệt may
    "TCM": "Dệt may & Tiêu dùng", "MSH": "Dệt may & Tiêu dùng", "GIL": "Dệt may & Tiêu dùng",
    "STK": "Dệt may & Tiêu dùng", "TLG": "Dệt may & Tiêu dùng", "PTB": "Dệt may & Tiêu dùng",
    "RAL": "Dệt may & Tiêu dùng",
}

SECTOR_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Ngân hàng", ("ngân hàng",)),
    ("Chứng khoán", ("chứng khoán",)),
    ("Bảo hiểm", ("bảo hiểm",)),
    ("Bất động sản", ("bất động sản", "địa ốc", "phát triển nhà", "nhà ở", "khu công nghiệp", "phát triển đô thị")),
    ("Thép & Kim loại", ("thép", "kim khí", "gang", "nhôm", "khoáng sản", "luyện kim")),
    ("Công nghệ & Viễn thông", ("công nghệ", "viễn thông", "phần mềm", "tin học", "điện tử", "kỹ thuật số")),
    ("Dầu khí & Năng lượng", ("dầu khí", "xăng dầu", "khí đốt", "năng lượng", "thủy điện", "nhiệt điện", "điện lực", "phong điện")),
    ("Xây dựng & Vật liệu", ("xây dựng", "xây lắp", "xi măng", "vật liệu", "công trình", "hạ tầng", "cầu đường", "bê tông", "gạch", "đá ")),
    ("Vận tải & Logistics", ("vận tải", "hàng hải", "cảng", "logistics", "kho vận", "hàng không", "đường sắt", "xe khách")),
    ("Thực phẩm & Đồ uống", ("thực phẩm", "thủy sản", "sữa", "đường", "bia", "rượu", "nước giải khát", "cà phê", "chế biến", "nông nghiệp", "lương thực", "chăn nuôi", "giống cây")),
    ("Y tế & Dược phẩm", ("dược", "y tế", "bệnh viện", "trang thiết bị y tế", "hóa dược")),
    ("Hóa chất, Phân bón & Nhựa", ("hóa chất", "phân bón", "phân đạm", "cao su", "nhựa", "săm lốp", "thuốc bảo vệ")),
    ("Dệt may & Tiêu dùng", ("dệt", "may ", "sợi", "da giày", "gỗ", "giấy", "bao bì", "đồ dùng", "bút", "bóng đèn")),
    ("Bán lẻ & Thương mại", ("bán lẻ", "thương mại", "xuất nhập khẩu", "siêu thị", "dịch vụ tổng hợp", "vàng bạc")),
    ("Du lịch & Giải trí", ("du lịch", "khách sạn", "giải trí", "dịch vụ sân bay", "văn hóa", "sách")),
)


def classify_sector(symbol: str, company_name: str) -> str:
    """Classify a stock into a Vietnamese industry/sector group."""
    sym = symbol.upper().strip()
    if sym in SECTOR_SYMBOL_OVERRIDES:
        return SECTOR_SYMBOL_OVERRIDES[sym]
    name_lower = f" {company_name.lower()} "
    for sector, keywords in SECTOR_KEYWORDS:
        if any(kw in name_lower for kw in keywords):
            return sector
    return "Ngành khác"


@dataclass(frozen=True)
class StockRecord:
    """Normalized end-of-day stock record (prices in VND)."""

    symbol: str
    company_name: str
    exchange: str
    sector: str
    open_price: float
    close_price: float
    ceiling_price: float
    floor_price: float
    ref_price: float
    volume: int
    is_vn30: bool = False

    @property
    def change_pct(self) -> float:
        """Percentage change compared to reference price (or open price if missing)."""
        base = self.ref_price if self.ref_price > 0 else self.open_price
        if base <= 0:
            return 0.0
        return ((self.close_price - base) / base) * 100.0

    @property
    def status_note(self) -> str:
        """Basic end-of-day status summary."""
        if self.ceiling_price > 0 and self.close_price >= self.ceiling_price:
            return "Tăng trần"
        if self.floor_price > 0 and self.close_price <= self.floor_price:
            return "Giảm sàn"
        pct = self.change_pct
        if pct > 0.05:
            return f"Tăng (+{pct:.2f}%)"
        if pct < -0.05:
            return f"Giảm ({pct:.2f}%)"
        return "Đứng giá"


def _to_vnd(value: object) -> float:
    """Convert raw price (VND or thousand-VND) to VND."""
    if value is None or value == "":
        return 0.0
    num = float(value)
    # SSI/VNDIRECT sometimes return prices in thousand-VND (e.g. 92.5 -> 92,500 VND)
    if 0 < num < 1000:
        return round(num * 1000.0, 2)
    return round(num, 2)


def fetch_vn30_symbols(timeout: int = 10) -> frozenset[str]:
    """Fetch current VN30 constituent symbols from SSI iBoard, with fallback."""
    try:
        resp = requests.get(SSI_VN30_URL, headers=DEFAULT_HEADERS, timeout=timeout)
        resp.raise_for_status()
        rows = resp.json().get("data") or []
        syms = frozenset(
            str(item.get("stockSymbol") or "").upper().strip()
            for item in rows
            if item.get("stockSymbol")
        )
        if syms:
            return syms
    except requests.RequestException:
        pass
    return DEFAULT_VN30_SYMBOLS


def _record_from_ssi_item(item: dict, vn30_symbols: frozenset[str] = DEFAULT_VN30_SYMBOLS) -> StockRecord:
    """Build a StockRecord from a raw SSI iBoard JSON item."""
    sym = str(item.get("stockSymbol") or "").upper().strip()
    company_name = str(item.get("companyNameVi") or item.get("companyNameEn") or sym)
    close_raw = item.get("matchedPrice") or item.get("closePrice") or item.get("refPrice")
    open_raw = item.get("openPrice") or close_raw
    return StockRecord(
        symbol=sym,
        company_name=company_name,
        exchange=str(item.get("exchange") or "").upper(),
        sector=classify_sector(sym, company_name),
        open_price=_to_vnd(open_raw),
        close_price=_to_vnd(close_raw),
        ceiling_price=_to_vnd(item.get("ceiling")),
        floor_price=_to_vnd(item.get("floor")),
        ref_price=_to_vnd(item.get("refPrice")),
        volume=int(item.get("nmTotalTradedQty") or item.get("stockVol") or 0),
        is_vn30=sym in vn30_symbols,
    )


def _fetch_from_ssi(
    symbols: set[str],
    vn30_symbols: frozenset[str],
    timeout: int = 15,
) -> dict[str, StockRecord]:
    """Fetch stock records from SSI iBoard public exchange endpoints."""
    found: dict[str, StockRecord] = {}
    for url in SSI_EXCHANGE_URLS:
        if len(found) == len(symbols):
            break
        resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
        rows = payload.get("data") or []
        for item in rows:
            sym = str(item.get("stockSymbol") or "").upper().strip()
            if sym not in symbols or sym in found:
                continue
            found[sym] = _record_from_ssi_item(item, vn30_symbols)
    return found


def fetch_all_hose_records(timeout: int = 20) -> list[StockRecord]:
    """Fetch all listed companies (stockType == 's') on HOSE sorted by symbol."""
    vn30_symbols = fetch_vn30_symbols()
    resp = requests.get(SSI_EXCHANGE_URLS[0], headers=DEFAULT_HEADERS, timeout=timeout)
    resp.raise_for_status()
    rows = resp.json().get("data") or []
    records = [
        _record_from_ssi_item(item, vn30_symbols)
        for item in rows
        if item.get("stockType") == "s" and item.get("stockSymbol")
    ]
    records.sort(key=lambda r: r.symbol)
    return records


def _fetch_from_vndirect(symbols: Iterable[str], timeout: int = 15) -> dict[str, StockRecord]:
    """Fallback fetcher using VNDIRECT v4 stock_prices endpoint."""
    found: dict[str, StockRecord] = {}
    symbol_list = [s.upper().strip() for s in symbols if s.strip()]
    if not symbol_list:
        return found

    params = {
        "q": f"code:{','.join(symbol_list)}",
        "sort": "date",
        "size": len(symbol_list) * 2,
    }
    resp = requests.get(VNDIRECT_PRICES_URL, params=params, headers=DEFAULT_HEADERS, timeout=timeout)
    resp.raise_for_status()
    rows = resp.json().get("data") or []
    for item in rows:
        sym = str(item.get("code") or "").upper().strip()
        if not sym or sym in found:
            continue
        found[sym] = StockRecord(
            symbol=sym,
            company_name=sym,
            exchange=str(item.get("floor") or "").upper(),
            sector=classify_sector(sym, sym),
            open_price=_to_vnd(item.get("open")),
            close_price=_to_vnd(item.get("close")),
            ceiling_price=_to_vnd(item.get("ceiling")),
            floor_price=_to_vnd(item.get("floorPrice")),
            ref_price=_to_vnd(item.get("basicPrice")),
            volume=int(item.get("nmVolume") or 0),
        )
    return found


def fetch_stock_records(symbols: Iterable[str]) -> list[StockRecord]:
    """Fetch end-of-day stock records preserving requested symbol order."""
    ordered_symbols = [s.upper().strip() for s in symbols if s.strip()]
    target_set = set(ordered_symbols)
    if not target_set:
        return []

    vn30_symbols = fetch_vn30_symbols()
    records_by_symbol: dict[str, StockRecord] = {}
    try:
        records_by_symbol = _fetch_from_ssi(target_set, vn30_symbols)
    except requests.RequestException:
        records_by_symbol = {}

    missing = [s for s in ordered_symbols if s not in records_by_symbol]
    if missing:
        try:
            fallback = _fetch_from_vndirect(missing)
            records_by_symbol.update(fallback)
        except requests.RequestException:
            pass

    return [records_by_symbol[s] for s in ordered_symbols if s in records_by_symbol]
