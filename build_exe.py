import os
import sys
import shutil
import subprocess

APP_NAME = "ZattonApp_v2"
ENTRY_SCRIPT = "main.py"
ICON_FILE = "mhg-zabbix-capture.ico"
ENV_FILE = ".env"
OBF_DIR = "dist_obf"


def run_command(cmd):
    print(f"\n>>> Running: {' '.join(cmd)}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {result.returncode}: {' '.join(cmd)}")


def ensure_package_inits(base_dir="."):
    """Pastikan folder core dan ui memiliki __init__.py agar terbaca sebagai package oleh PyInstaller."""
    for pkg in ("core", "ui"):
        pkg_dir = os.path.join(base_dir, pkg)
        if os.path.isdir(pkg_dir):
            init_file = os.path.join(pkg_dir, "__init__.py")
            if not os.path.exists(init_file):
                with open(init_file, "w", encoding="utf-8") as f:
                    f.write("")


def clean_previous_builds():
    for folder in [OBF_DIR, "build", "dist", "__pycache__"]:
        if os.path.exists(folder):
            shutil.rmtree(folder, ignore_errors=True)
    spec_file = f"{APP_NAME}.spec"
    if os.path.exists(spec_file):
        os.remove(spec_file)


def obfuscate_with_pyarmor():
    ensure_package_inits(".")
    os.makedirs(OBF_DIR, exist_ok=True)
    # Coba PyArmor v8+ terlebih dahulu, fallback ke PyArmor v7 jika terpasang versi lama
    try:
        run_command([
            sys.executable,
            "-m",
            "pyarmor.cli",
            "gen",
            "-O",
            OBF_DIR,
            ENTRY_SCRIPT,
            "core",
            "ui",
        ])
    except Exception:
        print(">>> Mencoba sintaks PyArmor legacy (obfuscate)...")
        run_command([
            "pyarmor",
            "obfuscate",
            "--recursive",
            "--output",
            OBF_DIR,
            ENTRY_SCRIPT,
        ])
    ensure_package_inits(OBF_DIR)


def detect_pyarmor_runtime_packages():
    """Deteksi folder pyarmor_runtime_* atau pytransform hasil obfuscate agar ikut ter-bundle."""
    runtimes = []
    if os.path.exists(OBF_DIR):
        for item in os.listdir(OBF_DIR):
            if item.startswith("pyarmor_runtime") or item == "pytransform":
                runtimes.append(item)
    return runtimes


def build_with_pyinstaller():
    sep = os.pathsep  # ';' pada Windows, ':' pada Linux/macOS
    obf_entry = os.path.join(OBF_DIR, ENTRY_SCRIPT)
    abs_env = os.path.abspath(ENV_FILE)
    abs_icon = os.path.abspath(ICON_FILE)

    if not os.path.exists(obf_entry):
        raise FileNotFoundError(f"Entry script hasil obfuscate tidak ditemukan: {obf_entry}")

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--name",
        APP_NAME,
        "--onefile",
        "--windowed",
        "--paths",
        OBF_DIR,
        "--icon",
        abs_icon,
        "--add-data",
        f"{abs_env}{sep}.",
        "--add-data",
        f"{abs_icon}{sep}.",
        # Modul internal proyek (wajib didaftarkan karena source ter-obfuscate PyArmor)
        "--hidden-import=ui",
        "--hidden-import=ui.zatracap",
        "--hidden-import=core",
        "--hidden-import=core.utils",
        "--hidden-import=core.automation_core",
        # Dependency eksternal
        "--hidden-import=customtkinter",
        "--hidden-import=selenium",
        "--hidden-import=webdriver_manager",
        "--hidden-import=webdriver_manager.chrome",
        "--hidden-import=ntplib",
        "--hidden-import=openpyxl",
        "--hidden-import=pandas",
        "--hidden-import=requests",
        "--hidden-import=dotenv",
        "--collect-all",
        "customtkinter",
        "--collect-submodules",
        "selenium",
        "--collect-submodules",
        "webdriver_manager",
    ]

    for rt_pkg in detect_pyarmor_runtime_packages():
        cmd.extend(["--hidden-import", rt_pkg, "--collect-all", rt_pkg])

    upx_dir = os.path.abspath(os.path.join("..", "upx"))
    if os.path.exists(upx_dir):
        cmd.extend(["--upx-dir", upx_dir])

    cmd.append(obf_entry)
    run_command(cmd)


def main():
    if not os.path.exists(ENV_FILE):
        raise FileNotFoundError(
            f"File '{ENV_FILE}' tidak ditemukan di root project! Buat file .env terlebih dahulu sebelum build."
        )

    if not os.path.exists(ICON_FILE):
        raise FileNotFoundError(
            f"File icon '{ICON_FILE}' tidak ditemukan di root project! Taruh file .ico di folder project sebelum menjalankan build_exe.py."
        )

    print("=== 1. Membersihkan folder build sebelumnya ===")
    clean_previous_builds()

    print("=== 2. Mengamankan source code dengan PyArmor ===")
    obfuscate_with_pyarmor()

    print("=== 3. Membundel aplikasi, .env, & icon menjadi 1 file EXE ===")
    build_with_pyinstaller()

    # Hapus folder sementara agar workspace tetap bersih
    for temp_dir in [OBF_DIR, "build"]:
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
    spec_file = f"{APP_NAME}.spec"
    if os.path.exists(spec_file):
        os.remove(spec_file)

    print(f"\n✅ Build selesai! File standalone siap dijalankan di: dist/{APP_NAME}.exe")
    print("ℹ️  Semua library, modul internal, PyArmor runtime, .env, dan icon sudah tergabung di dalam 1 file EXE tersebut.")


if __name__ == "__main__":
    main()