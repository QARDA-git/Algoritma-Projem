"""BütçeTakip masaüstü ve tarayıcı başlatıcısı.

Kullanım:
  - baslat.bat / py -3 launcher.py             -> Masaüstü penceresinde (pywebview) açar;
                                                  pywebview kurulu değilse tarayıcıya düşer.
  - tarayicida_baslat.bat / py -3 launcher.py --web -> Varsayılan tarayıcıda açar.
"""

from __future__ import annotations

import argparse
import ctypes
import importlib
import sys
import time
import traceback
import webbrowser
from pathlib import Path

try:
    import webview
except ImportError:
    webview = None  # type: ignore[assignment]


def get_app_dir() -> Path:
    return Path(__file__).resolve().parent


def show_error_dialog(title: str, message: str) -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
            return
        except Exception:
            pass
    print(f"{title}: {message}", file=sys.stderr)


def set_windows_app_id() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ButceTakip.Desktop.App.1")
        except Exception:
            pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="launcher.py",
        description="BütçeTakip uygulamasını masaüstü penceresinde veya tarayıcıda başlatır.",
    )
    parser.add_argument(
        "--web",
        "--browser",
        action="store_true",
        help="Masaüstü penceresi yerine varsayılan tarayıcıda açar.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Yerel sunucunun dinleyeceği adres (varsayılan: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Sunucu portu (varsayılan: --web için 8765, masaüstü için otomatik boş port).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="--web modunda tarayıcıyı otomatik açmadan yalnızca yerel sunucuyu çalıştırır.",
    )
    return parser.parse_args(argv)


def _start_server_with_fallback(server_mod, host: str, port: int):
    try:
        return server_mod.start_server(host=host, port=port)
    except OSError:
        if port != 0:
            return server_mod.start_server(host=host, port=0)
        raise


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    set_windows_app_id()
    app_dir = get_app_dir()

    backend_dir = app_dir / "backend"
    frontend_dir = app_dir / "frontend"
    assets_dir = app_dir / "assets"

    if not backend_dir.is_dir() or not frontend_dir.is_dir():
        show_error_dialog(
            "BütçeTakip — Eksik Klasör",
            (
                "Uygulama başlatılamadı.\n\n"
                f"Beklenen klasörler bulunamadı:\n- {backend_dir}\n- {frontend_dir}\n\n"
                "launcher.py dosyasını backend/ ve frontend/ klasörleriyle aynı dizinde tutun."
            ),
        )
        sys.exit(1)

    app_dir_str = str(app_dir)
    if app_dir_str not in sys.path:
        sys.path.insert(0, app_dir_str)

    try:
        server_mod = importlib.import_module("backend.server")
    except Exception:
        show_error_dialog(
            "BütçeTakip — Başlatma Hatası",
            f"Backend yüklenirken hata oluştu:\n\n{traceback.format_exc()}",
        )
        sys.exit(1)

    use_web = bool(args.web or webview is None)
    desired_port = args.port if args.port is not None else (8765 if use_web else 0)
    http_server, url = _start_server_with_fallback(server_mod, host=args.host, port=desired_port)

    if use_web:
        if not args.web and webview is None:
            print("[Bilgi] pywebview kurulu değil; uygulama varsayılan tarayıcıda açılıyor.")
        print(f"BütçeTakip çalışıyor: {url}")
        print("Kapatmak için bu terminal penceresinde Ctrl+C tuşlarına basın.")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("\nSunucu kapatılıyor...")
        finally:
            try:
                http_server.shutdown()
                http_server.server_close()
            except Exception:
                pass
        return

    logo_ico = assets_dir / "logo.ico"
    logo_png = assets_dir / "logo.png"
    icon_path: str | None = None
    if logo_ico.is_file():
        icon_path = str(logo_ico)
    elif logo_png.is_file():
        icon_path = str(logo_png)

    try:
        print(f"BütçeTakip masaüstü penceresi açılıyor ({url})...")
        webview.create_window(
            title="Bütçe Takip Uygulaması Prototip",
            url=url,
            width=1360,
            height=860,
            min_size=(960, 640),
            resizable=True,
            background_color="#0B0F14",
            text_select=True,
        )
        webview.start(icon=icon_path, private_mode=False)
    except Exception:
        show_error_dialog(
            "BütçeTakip — Pencere Hatası",
            f"Masaüstü penceresi açılırken hata oluştu:\n\n{traceback.format_exc()}",
        )
        sys.exit(1)
    finally:
        try:
            http_server.shutdown()
            http_server.server_close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
