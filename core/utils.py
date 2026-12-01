import os
import sys
import socket
import ntplib
import requests
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv


def _load_embedded_env():
    """Muat file .env baik saat dijalankan via Python biasa maupun setelah di-bundle PyInstaller/PyArmor."""
    candidates = []

    # 1. Path internal PyInstaller (_MEIPASS)
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, ".env"))
        candidates.append(os.path.join(os.path.dirname(sys.executable), ".env"))

    # 2. Path root project saat development
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    candidates.append(os.path.join(project_root, ".env"))
    candidates.append(os.path.join(os.getcwd(), ".env"))

    for env_path in candidates:
        if os.path.exists(env_path):
            load_dotenv(dotenv_path=env_path, override=True)
            return env_path

    load_dotenv()
    return None


_load_embedded_env()


def get_internet_time():
    """Ambil waktu akurat dari NTP (WIB / Asia/Jakarta) dengan fallback UTC-aware."""
    ntp_servers = [
        "pool.ntp.org",
        "asia.pool.ntp.org",
        "id.pool.ntp.org",
        "time.google.com",
    ]
    client = ntplib.NTPClient()

    for server in ntp_servers:
        try:
            response = client.request(server, version=3, timeout=5)
            utc_time = datetime.fromtimestamp(response.tx_time, tz=timezone.utc)
            jakarta_time = utc_time + timedelta(hours=7)
            return jakarta_time
        except (ntplib.NTPException, socket.timeout, OSError, Exception):
            continue

    print("Warning: NTP gagal, menggunakan system time sebagai fallback")
    return datetime.now(timezone.utc) + timedelta(hours=7)


def check_license():
    """Cek validitas token dan masa aktif lisensi menggunakan konfigurasi dari .env & NTP time."""
    try:
        _load_embedded_env()
        api_url = os.getenv("API_URL", "").strip()
        app_token = os.getenv("APP_TOKEN", "").strip()

        if not api_url or not app_token:
            return False, "❌ Konfigurasi API_URL / APP_TOKEN tidak ditemukan di .env"

        resp = requests.get(api_url, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        api_token = data.get("token")
        expired_str = data.get("expired")

        if api_token != app_token:
            return False, "❌ Token aplikasi tidak sesuai"

        if not expired_str:
            return False, "❌ Data masa aktif tidak ditemukan"

        expired = datetime.fromisoformat(expired_str.replace("Z", "+00:00"))
        current = get_internet_time()

        if current > expired:
            return False, "❌ Masa aktif automation sudah berakhir"

        return True, "✅ License OK"

    except Exception as e:
        return False, f"❌ Gagal cek license: {e}"