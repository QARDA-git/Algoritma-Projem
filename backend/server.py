"""BütçeTakip yerel HTTP REST API ve statik dosya sunucusu."""

from __future__ import annotations

import json
import mimetypes
import threading
import urllib.parse
import webbrowser
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from backend.config import ASSETS_DIR, FRONTEND_DIR
from backend.markets import MarketService
from backend.storage import BudgetStorage

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("image/x-icon", ".ico")
mimetypes.add_type("image/png", ".png")


class BudgetHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        storage: BudgetStorage,
        markets: MarketService,
    ) -> None:
        self.storage = storage
        self.markets = markets
        super().__init__(server_address, BudgetRequestHandler)


class BudgetRequestHandler(BaseHTTPRequestHandler):
    server: BudgetHTTPServer

    def log_message(self, format: str, *args: Any) -> None:
        # HTTP istek loglarıyla konsol kirliliğini önle
        return

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
        self._send_json({"ok": False, "error": message}, status=status)

    def _send_bytes(
        self,
        data: bytes,
        content_type: str,
        status: int = HTTPStatus.OK,
        filename: str | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Any:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        if not raw.strip():
            return {}
        return json.loads(raw)

    def _serve_file(self, base_dir: Path, rel_path: str) -> None:
        cleaned = urllib.parse.unquote(rel_path).lstrip("/")
        if not cleaned:
            cleaned = "index.html"
        target = (base_dir / cleaned).resolve()
        try:
            target.relative_to(base_dir.resolve())
        except ValueError:
            self._send_error_json("Erişim reddedildi.", HTTPStatus.FORBIDDEN)
            return

        if not target.exists() or not target.is_file():
            self._send_error_json("Dosya bulunamadı.", HTTPStatus.NOT_FOUND)
            return

        mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "image/svg+xml"):
            content_type = f"{content_type}; charset=utf-8"

        self._send_bytes(target.read_bytes(), content_type)

    # --- HTTP Metodları ---

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        try:
            if path.startswith("/api/"):
                self._handle_api_get(path, qs)
                return

            if path.startswith("/assets/"):
                self._serve_file(ASSETS_DIR, path[len("/assets/"):])
                return

            self._serve_file(FRONTEND_DIR, path)
        except Exception as exc:
            self._send_error_json(str(exc), HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
            self._handle_api_post(path, body)
        except ValueError as exc:
            self._send_error_json(str(exc), HTTPStatus.BAD_REQUEST)
        except KeyError as exc:
            self._send_error_json(str(exc), HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_error_json(str(exc), HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_PUT(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
            self._handle_api_put(path, body)
        except ValueError as exc:
            self._send_error_json(str(exc), HTTPStatus.BAD_REQUEST)
        except KeyError as exc:
            self._send_error_json(str(exc), HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_error_json(str(exc), HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        try:
            self._handle_api_delete(path)
        except ValueError as exc:
            self._send_error_json(str(exc), HTTPStatus.BAD_REQUEST)
        except KeyError as exc:
            self._send_error_json(str(exc), HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_error_json(str(exc), HTTPStatus.INTERNAL_SERVER_ERROR)

    # --- API Rotaları ---

    def _handle_api_get(self, path: str, qs: dict[str, list[str]]) -> None:
        storage = self.server.storage
        markets = self.server.markets

        if path == "/api/state":
            self._send_json({"ok": True, **storage.get_state()})
            return

        if path == "/api/summary":
            month = (qs.get("month") or [date.today().strftime("%Y-%m")])[0]
            self._send_json({"ok": True, "summary": storage.get_monthly_summary(month)})
            return

        if path == "/api/reports/annual":
            raw_year = (qs.get("year") or [str(date.today().year)])[0]
            year = int(raw_year) if raw_year.isdigit() else date.today().year
            self._send_json({"ok": True, "report": storage.get_annual_report(year)})
            return

        if path == "/api/markets":
            force = (qs.get("refresh") or ["0"])[0] in ("1", "true", "yes")
            st_settings = storage.get_state()["data"]["settings"]
            fallback_fx = st_settings.get("lastRatesToTry")
            m_prefs = st_settings.get("markets", {})
            snapshot = markets.get_markets(
                force_refresh=force,
                fallback_fx=fallback_fx,
                custom_forex=m_prefs.get("customForex"),
                custom_crypto=m_prefs.get("customCrypto"),
                custom_stocks=m_prefs.get("customStocks"),
            )
            if snapshot.get("fxIsLive"):
                storage.update_cached_rates(snapshot["fxRatesToTry"])
            self._send_json({"ok": True, "markets": snapshot})
            return

        if path == "/api/markets/search":
            category = (qs.get("category") or [""])[0].strip().lower()
            query = (qs.get("q") or [""])[0]
            if category not in ("forex", "crypto", "stock"):
                self._send_error_json("Geçersiz arama kategorisi.", HTTPStatus.BAD_REQUEST)
                return
            results = markets.search_symbols(category, query)
            self._send_json({"ok": True, "category": category, "query": query, "results": results})
            return

        if path == "/api/backup/json":
            content = storage.export_json().encode("utf-8")
            stamp = date.today().isoformat()
            self._send_bytes(content, "application/json; charset=utf-8", filename=f"butce_yedek_{stamp}.json")
            return

        if path == "/api/backup/csv":
            content = storage.export_csv().encode("utf-8")
            stamp = date.today().isoformat()
            self._send_bytes(content, "text/csv; charset=utf-8", filename=f"butce_islemler_{stamp}.csv")
            return

        self._send_error_json("Bilinmeyen API uç noktası.", HTTPStatus.NOT_FOUND)

    def _handle_api_post(self, path: str, body: Any) -> None:
        storage = self.server.storage
        markets = self.server.markets

        if path == "/api/transactions":
            tx = storage.add_transaction(body)
            self._send_json({"ok": True, "transaction": tx}, HTTPStatus.CREATED)
            return

        if path == "/api/transactions/auto-categorize":
            only_uncat = bool(body.get("onlyUncategorized", True)) if isinstance(body, dict) else True
            result = storage.auto_categorize_transactions(only_uncategorized=only_uncat)
            self._send_json({"ok": True, **result})
            return

        if path == "/api/categories":
            cat = storage.add_category(body)
            self._send_json({"ok": True, "category": cat}, HTTPStatus.CREATED)
            return

        if path == "/api/goals":
            goal = storage.add_goal(body)
            self._send_json({"ok": True, "goal": goal}, HTTPStatus.CREATED)
            return

        if path.startswith("/api/goals/") and path.endswith("/contribute"):
            parts = path.strip("/").split("/")
            goal_id = parts[2]
            goal = storage.contribute_goal(goal_id, body.get("amount", 0))
            self._send_json({"ok": True, "goal": goal})
            return

        if path == "/api/recurring":
            rec = storage.add_recurring(body)
            self._send_json({"ok": True, "recurring": rec}, HTTPStatus.CREATED)
            return

        if path == "/api/recurring/apply":
            month = str(body.get("month") or date.today().strftime("%Y-%m"))
            rec_id = body.get("recurringId")
            result = storage.apply_recurring_to_month(month, recurring_id=rec_id)
            self._send_json({"ok": True, **result})
            return

        if path == "/api/settings/currency":
            new_cur = str(body.get("currency") or "TRY").upper()
            fallback_fx = storage.get_state()["data"]["settings"].get("lastRatesToTry")
            rates, is_live = markets.get_fx_rates(fallback_fx=fallback_fx)
            state = storage.switch_currency(new_cur, rates)
            self._send_json({"ok": True, "rates": rates, "ratesIsLive": is_live, **state})
            return

        if path == "/api/markets/custom":
            category = str(body.get("category") or "").strip().lower()
            code = str(body.get("code") or "").strip().upper()
            info = markets.lookup_symbol(category, code)
            prefs = storage.add_custom_market(category, info["code"], info.get("name"))
            markets.invalidate_cache()
            fallback_fx = storage.get_state()["data"]["settings"].get("lastRatesToTry")
            snapshot = markets.get_markets(
                force_refresh=True,
                fallback_fx=fallback_fx,
                custom_forex=prefs.get("customForex"),
                custom_crypto=prefs.get("customCrypto"),
                custom_stocks=prefs.get("customStocks"),
            )
            self._send_json({"ok": True, "added": info, "preferences": prefs, "markets": snapshot}, HTTPStatus.CREATED)
            return

        if path == "/api/open-url":
            url = str(body.get("url") or "").strip()
            parsed_url = urllib.parse.urlsplit(url)
            if parsed_url.scheme not in ("https", "http") or not parsed_url.netloc:
                raise ValueError("Geçersiz bağlantı adresi.")
            webbrowser.open(url)
            self._send_json({"ok": True, "opened": url})
            return

        if path == "/api/backup/json":
            raw = body.get("data") if isinstance(body, dict) and "data" in body else body
            state = storage.restore_json(raw)
            self._send_json({"ok": True, **state})
            return

        if path == "/api/backup/csv":
            csv_text = body.get("csv", "") if isinstance(body, dict) else ""
            result = storage.import_csv(csv_text)
            self._send_json({"ok": True, **result})
            return

        self._send_error_json("Bilinmeyen API uç noktası.", HTTPStatus.NOT_FOUND)

    def _handle_api_put(self, path: str, body: Any) -> None:
        storage = self.server.storage

        if path.startswith("/api/transactions/"):
            tx_id = path.split("/")[-1]
            tx = storage.update_transaction(tx_id, body)
            self._send_json({"ok": True, "transaction": tx})
            return

        if path.startswith("/api/categories/"):
            cat_id = path.split("/")[-1]
            cat = storage.update_category(cat_id, body)
            self._send_json({"ok": True, "category": cat})
            return

        if path.startswith("/api/goals/"):
            goal_id = path.split("/")[-1]
            goal = storage.update_goal(goal_id, body)
            self._send_json({"ok": True, "goal": goal})
            return

        if path.startswith("/api/recurring/"):
            rec_id = path.split("/")[-1]
            rec = storage.update_recurring(rec_id, body)
            self._send_json({"ok": True, "recurring": rec})
            return

        if path == "/api/settings":
            settings = storage.update_settings(body)
            self._send_json({"ok": True, "settings": settings})
            return

        if path == "/api/markets/preferences":
            prefs = storage.update_market_preferences(body)
            self._send_json({"ok": True, "preferences": prefs})
            return

        self._send_error_json("Bilinmeyen API uç noktası.", HTTPStatus.NOT_FOUND)

    def _handle_api_delete(self, path: str) -> None:
        storage = self.server.storage

        if path.startswith("/api/markets/custom/"):
            parts = path.strip("/").split("/")
            if len(parts) < 5:
                raise ValueError("Eksik parametre.")
            category, code = parts[3], urllib.parse.unquote(parts[4])
            prefs = storage.remove_custom_market(category, code)
            self.server.markets.invalidate_cache()
            fallback_fx = storage.get_state()["data"]["settings"].get("lastRatesToTry")
            snapshot = self.server.markets.get_markets(
                force_refresh=True,
                fallback_fx=fallback_fx,
                custom_forex=prefs.get("customForex"),
                custom_crypto=prefs.get("customCrypto"),
                custom_stocks=prefs.get("customStocks"),
            )
            self._send_json({"ok": True, "preferences": prefs, "markets": snapshot})
            return

        if path.startswith("/api/transactions/"):
            tx_id = path.split("/")[-1]
            deleted = storage.delete_transaction(tx_id)
            if not deleted:
                raise KeyError("İşlem bulunamadı.")
            self._send_json({"ok": True, "deleted": tx_id})
            return

        if path.startswith("/api/categories/"):
            cat_id = path.split("/")[-1]
            deleted = storage.delete_category(cat_id)
            if not deleted:
                raise KeyError("Kategori bulunamadı.")
            self._send_json({"ok": True, "deleted": cat_id})
            return

        if path.startswith("/api/goals/"):
            goal_id = path.split("/")[-1]
            deleted = storage.delete_goal(goal_id)
            if not deleted:
                raise KeyError("Hedef bulunamadı.")
            self._send_json({"ok": True, "deleted": goal_id})
            return

        if path.startswith("/api/recurring/"):
            rec_id = path.split("/")[-1]
            deleted = storage.delete_recurring(rec_id)
            if not deleted:
                raise KeyError("Sabit işlem bulunamadı.")
            self._send_json({"ok": True, "deleted": rec_id})
            return

        self._send_error_json("Bilinmeyen API uç noktası.", HTTPStatus.NOT_FOUND)


def start_server(host: str = "127.0.0.1", port: int = 0) -> tuple[BudgetHTTPServer, str]:
    """Yerel sunucuyu arka plan iş parçacığında başlatır ve (server, url) döndürür."""
    storage = BudgetStorage()
    markets = MarketService()
    server = BudgetHTTPServer((host, port), storage=storage, markets=markets)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, name="ButceTakipHTTP", daemon=True)
    thread.start()
    return server, f"http://{host}:{actual_port}"


if __name__ == "__main__":
    srv, url = start_server(port=8765)
    print(f"BütçeTakip yerel sunucu çalışıyor: {url}")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
