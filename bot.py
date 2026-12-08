"""Telegram bot that generates and sends an end-of-day Vietnam stock Excel report."""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

from excel_exporter import export_stocks_to_excel
from stock_fetcher import StockRecord, fetch_all_hose_records, fetch_stock_records

ALL_HOSE_KEY = "ALL_HOSE"


def _api_url(token: str, method: str) -> str:
    return f"https://api.telegram.org/bot{token}/{method}"


def send_message(token: str, chat_id: str | int, text: str) -> None:
    """Send a plain text message via Telegram Bot API."""
    requests.post(
        _api_url(token, "sendMessage"),
        json={"chat_id": chat_id, "text": text},
        timeout=15,
    ).raise_for_status()


def send_document(token: str, chat_id: str | int, file_path: Path, caption: str) -> None:
    """Send an Excel document via Telegram Bot API."""
    with file_path.open("rb") as f:
        requests.post(
            _api_url(token, "sendDocument"),
            data={"chat_id": chat_id, "caption": caption},
            files={"document": (file_path.name, f)},
            timeout=30,
        ).raise_for_status()


def _build_caption(records: list[StockRecord]) -> str:
    gainers = sum(1 for r in records if r.change_pct > 0.05)
    losers = sum(1 for r in records if r.change_pct < -0.05)
    unchanged = len(records) - gainers - losers
    ceil_cnt = sum(1 for r in records if r.ceiling_price > 0 and r.close_price >= r.ceiling_price)
    floor_cnt = sum(1 for r in records if r.floor_price > 0 and r.close_price <= r.floor_price)
    date_str = datetime.now().strftime("%d/%m/%Y")
    return (
        f"Báo cáo Chứng khoán Việt Nam ({date_str})\n"
        f"- Tổng số mã: {len(records)}\n"
        f"- Tăng: {gainers} (Trần: {ceil_cnt}) | Giảm: {losers} (Sàn: {floor_cnt}) | Đứng giá: {unchanged}"
    )


def generate_and_send_report(token: str, chat_id: str | int, symbols: list[str] | None) -> None:
    """Fetch stock data (full HOSE if symbols is None), export Excel, and send to Telegram."""
    records = fetch_all_hose_records() if symbols is None else fetch_stock_records(symbols)
    if not records:
        send_message(token, chat_id, "Không lấy được dữ liệu cổ phiếu. Vui lòng thử lại sau.")
        return

    out_dir = Path(__file__).parent / "output"
    prefix = "hose_day_du" if symbols is None else "bao_cao_chung_khoan"
    filename = f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    excel_path = export_stocks_to_excel(records, out_dir / filename)
    send_document(token, chat_id, excel_path, _build_caption(records))


def parse_symbols(raw: str) -> list[str]:
    """Parse comma or space separated stock symbols."""
    cleaned = raw.replace(",", " ").split()
    return [s.upper().strip() for s in cleaned if s.strip()]


def run_polling(token: str, default_symbols: list[str] | None, chat_id_for_daily: str = "", daily_time: str = "16:00") -> None:
    """Poll Telegram updates and optionally auto-send daily report at daily_time (Mon-Fri)."""
    print(f"Bot dang chay... (Tu dong gui luc {daily_time} T2-T6 neu co TELEGRAM_CHAT_ID). Nhan Ctrl+C de dung.")
    offset = 0
    last_sent_date: str | None = None
    while True:
        try:
            now = datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            if (
                chat_id_for_daily
                and daily_time
                and now.weekday() < 5
                and now.strftime("%H:%M") == daily_time
                and last_sent_date != today_str
            ):
                generate_and_send_report(token, chat_id_for_daily, None)
                last_sent_date = today_str

            resp = requests.get(
                _api_url(token, "getUpdates"),
                params={"timeout": 20, "offset": offset},
                timeout=25,
            )
            resp.raise_for_status()
            updates = resp.json().get("result", [])
            for upd in updates:
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                text = (msg.get("text") or "").strip()
                chat_id = (msg.get("chat") or {}).get("id")
                if not chat_id or not text:
                    continue

                if text.startswith("/start") or text.startswith("/help"):
                    send_message(
                        token,
                        chat_id,
                        "Chào bạn! Gửi lệnh:\n"
                        "- /baocao (hoặc /hose) : Nhận file Excel toàn bộ cổ phiếu niêm yết sàn HOSE\n"
                        "- /baocao VCB FPT HPG : Nhận file Excel cho các mã tùy chọn\n"
                        f"(Chat ID của bạn là: {chat_id})",
                    )
                elif text.startswith("/hose"):
                    send_message(token, chat_id, "Đang tổng hợp toàn bộ cổ phiếu sàn HOSE và tạo file Excel...")
                    generate_and_send_report(token, chat_id, None)
                elif text.startswith("/baocao") or text.startswith("/excel"):
                    parts = text.split(maxsplit=1)
                    symbols = parse_symbols(parts[1]) if len(parts) > 1 else default_symbols
                    send_message(token, chat_id, "Đang tổng hợp dữ liệu và tạo file Excel...")
                    generate_and_send_report(token, chat_id, symbols)
        except KeyboardInterrupt:
            print("Da dung bot.")
            break
        except Exception as exc:
            print(f"Loi polling: {exc}", file=sys.stderr)
            time.sleep(5)


def main() -> None:
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    env_symbols = os.getenv("STOCK_SYMBOLS", ALL_HOSE_KEY).strip()
    if not env_symbols or env_symbols.upper() == ALL_HOSE_KEY:
        symbols: list[str] | None = None
    else:
        symbols = parse_symbols(env_symbols)

    if not token or token == "your_telegram_bot_token_here":
        print("Thieu TELEGRAM_BOT_TOKEN trong file .env", file=sys.stderr)
        sys.exit(1)

    parser = argparse.ArgumentParser(description="Telegram bot gui bao cao Excel chung khoan Viet Nam.")
    parser.add_argument("--send-now", action="store_true", help="Gui bao cao ngay toi TELEGRAM_CHAT_ID roi thoat.")
    args = parser.parse_args()

    if args.send_now:
        if not chat_id or chat_id == "your_telegram_chat_id_here":
            print("Thieu TELEGRAM_CHAT_ID trong file .env cho che do --send-now", file=sys.stderr)
            sys.exit(1)
        generate_and_send_report(token, chat_id, symbols)
        print("Da gui bao cao Excel thanh cong.")
    else:
        daily_time = os.getenv("DAILY_SEND_TIME", "16:00").strip()
        run_polling(token, symbols, chat_id_for_daily=chat_id, daily_time=daily_time)


if __name__ == "__main__":
    main()
