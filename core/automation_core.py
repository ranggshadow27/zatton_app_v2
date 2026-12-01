import os
import re
import time
from datetime import datetime
import pandas as pd
from tkinter import messagebox
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchWindowException,
    ElementClickInterceptedException,
    StaleElementReferenceException,
)
from webdriver_manager.chrome import ChromeDriverManager

REPORT_URL = "https://manager.zabbix-bakti.io/report/laporan-bulanan-traffic-modem"

BULAN_INDONESIA = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def set_download_directory(driver, save_folder):
    """Arahkan folder download Chrome langsung ke save_folder via CDP tanpa dialog Save As."""
    abs_folder = os.path.abspath(save_folder)
    os.makedirs(abs_folder, exist_ok=True)
    try:
        driver.execute_cdp_cmd(
            "Page.setDownloadBehavior",
            {
                "behavior": "allow",
                "downloadPath": abs_folder,
            },
        )
    except Exception:
        pass


def initialize_driver(save_folder=None):
    """Inisialisasi Chrome WebDriver dengan konfigurasi auto-download PDF."""
    options = Options()
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-infobars")

    prefs = {
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
        "profile.password_manager_leak_detection": False,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
        "plugins.always_open_pdf_externally": True,
    }
    if save_folder:
        abs_folder = os.path.abspath(save_folder)
        os.makedirs(abs_folder, exist_ok=True)
        prefs["download.default_directory"] = abs_folder

    options.add_experimental_option("prefs", prefs)
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options,
    )
    if save_folder:
        set_download_directory(driver, save_folder)
    return driver


def is_driver_alive(driver):
    """Cek apakah instance WebDriver masih aktif dan jendelanya terbuka."""
    if driver is None:
        return False
    try:
        _ = driver.current_url
        return True
    except Exception:
        return False


def safe_click(driver, element):
    """Klik elemen dengan fallback JavaScript click jika terhalang overlay/ripple Vuetify."""
    try:
        element.click()
    except (ElementClickInterceptedException, Exception):
        driver.execute_script("arguments[0].click();", element)


def save_excel_safe(df, excel_file, add_log):
    """Simpan perubahan status ke file Excel dengan penanganan jika file sedang terkunci."""
    try:
        df.to_excel(excel_file, index=False)
        return True
    except PermissionError:
        add_log("> [ERROR] Gagal menyimpan Excel! Pastikan file Excel tidak sedang dibuka.")
        return False
    except Exception as e:
        add_log(f"> [ERROR] Gagal menyimpan Excel: {e}")
        return False


def handle_login(driver, add_log):
    """Proses login otomatis dengan jeda popup untuk verifikasi captcha manual (anti stale-element)."""
    try:
        add_log("> Halaman login terdeteksi, mengisi kredensial...")
        username_field = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.XPATH, '//*[@id="input-18"]'))
        )
        username_field.clear()
        username_field.send_keys("mahaga_pratama")

        password_field = driver.find_element(By.XPATH, '//*[@id="input-21"]')
        password_field.clear()
        password_field.send_keys("mahaga_pratama_pass")

        messagebox.showinfo(
            "Captcha Verification",
            "Silahkan selesaikan verifikasi captcha terlebih dahulu, lalu klik OK.",
        )

        # Jika browser sudah redirect setelah isi captcha, langsung lanjut tanpa klik tombol login
        if "auth/login" not in driver.current_url:
            add_log("> Login sudah berhasil terdeteksi, melanjutkan proses...")
            return

        login_btn_xpath = (
            '//*[@id="app"]/div/main/div/div/div/div/div/div/div/div/div/div/form/div/button'
        )
        try:
            login_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, login_btn_xpath))
            )
            safe_click(driver, login_button)
            add_log("> Login dikirim, menunggu redirect ke host-finder...")
        except StaleElementReferenceException:
            if "auth/login" not in driver.current_url:
                add_log("> Halaman sudah redirect, login berhasil...")
                return
            raise

        WebDriverWait(driver, 30).until(lambda d: "host-finder" in d.current_url)
        add_log("> Login berhasil! Mengarahkan ke halaman Laporan Bulanan Traffic Modem...")
    except Exception as e:
        if "auth/login" not in driver.current_url:
            add_log("> Login terdeteksi berhasil setelah transisi halaman, melanjutkan...")
            return
        raise Exception(f"Login gagal: {e}")


def apply_period_filter(driver, target_period, add_log):
    """Buka drawer Filter dan pilih periode Bulan Laporan sesuai pilihan di UI."""
    filter_btn_xpaths = [
        '//*[@id="semua-site"]/div/div[1]/div/div/div[1]/div[2]/button[3]',
        '//*[@id="semua-site"]//button[.//span[normalize-space()="Filter"]]',
    ]
    filter_btn = None
    for xp in filter_btn_xpaths:
        try:
            filter_btn = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, xp))
            )
            if filter_btn:
                break
        except Exception:
            continue

    if filter_btn is None:
        raise Exception("Tombol 'Filter' tidak ditemukan di halaman.")

    add_log("> Mengklik tombol Filter...")
    safe_click(driver, filter_btn)
    time.sleep(0.5)

    # Pastikan panel drawer 'Filter | Laporan Bulanan Traffic Modem' muncul
    drawer_xpaths = [
        '//*[@id="app"]/div[2]/main/div/div/div[2]/nav/div[1]/div/div[1]',
        '//div[contains(@class, "v-navigation-drawer__content")]//div[contains(@class, "text-h6") and contains(normalize-space(), "Filter | Laporan Bulanan Traffic Modem")]',
    ]
    drawer_visible = False
    for dxp in drawer_xpaths:
        try:
            el = WebDriverWait(driver, 10).until(
                EC.visibility_of_element_located((By.XPATH, dxp))
            )
            if el and "Filter | Laporan Bulanan Traffic Modem" in el.text:
                drawer_visible = True
                break
        except Exception:
            continue

    if not drawer_visible:
        raise Exception("Panel 'Filter | Laporan Bulanan Traffic Modem' tidak muncul setelah tombol Filter diklik.")

    add_log(f"> Panel Filter terbuka. Memilih Bulan Laporan: '{target_period}'...")

    # Klik dropdown 'Bulan Laporan' (Vuetify v-select)
    bulan_select_xpaths = [
        '//*[@id="app"]/div[2]/main/div/div/div[2]/nav/div[1]/div/div[2]/div/div',
        '//div[contains(@class, "v-navigation-drawer__content")]//label[normalize-space()="Bulan Laporan"]/following-sibling::div//div[@role="button"]',
    ]
    bulan_select = None
    for bxp in bulan_select_xpaths:
        try:
            bulan_select = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, bxp))
            )
            if bulan_select:
                break
        except Exception:
            continue

    if bulan_select is None:
        raise Exception("Dropdown 'Bulan Laporan' tidak ditemukan di panel Filter.")

    # Cek jika value yang tampil saat ini sudah sama dengan target_period
    current_selected_text = bulan_select.text.strip()
    if target_period.lower() in current_selected_text.lower():
        add_log(f"> Bulan Laporan sudah terpilih '{target_period}'.")
    else:
        safe_click(driver, bulan_select)
        time.sleep(0.5)

        # Tunggu menu dropdown Vuetify aktif dan pilih item yang sesuai target_period
        option_xpaths = [
            f'//div[contains(@class, "menuable__content__active")]//div[contains(@class, "v-list-item__title") and normalize-space()="{target_period}"]',
            f'//div[contains(@class, "menuable__content__active")]//*[contains(@class, "v-list-item")][normalize-space()="{target_period}"]',
        ]
        target_option = None
        for oxp in option_xpaths:
            try:
                target_option = WebDriverWait(driver, 6).until(
                    EC.element_to_be_clickable((By.XPATH, oxp))
                )
                if target_option:
                    break
            except Exception:
                continue

        if target_option is None:
            available_items = []
            try:
                titles = driver.find_elements(
                    By.XPATH,
                    '//div[contains(@class, "menuable__content__active")]//div[contains(@class, "v-list-item__title")]',
                )
                available_items = [t.text.strip() for t in titles if t.text.strip()]
            except Exception:
                pass
            avail_info = f" (Tersedia: {', '.join(available_items)})" if available_items else ""
            raise Exception(
                f"Periode '{target_period}' tidak ditemukan pada pilihan Bulan Laporan{avail_info}."
            )

        safe_click(driver, target_option)
        time.sleep(0.5)

        # Verifikasi bahwa selection text berubah sesuai target_period
        selection_xpath = (
            '//div[contains(@class, "v-navigation-drawer__content")]//label[normalize-space()="Bulan Laporan"]/following-sibling::div//div[contains(@class, "v-select__selection")]'
        )
        try:
            sel_el = WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.XPATH, selection_xpath))
            )
            if target_period.lower() not in sel_el.text.strip().lower():
                raise Exception(
                    f"Gagal verifikasi perubahan filter: terpilih '{sel_el.text.strip()}', diharapkan '{target_period}'."
                )
        except TimeoutException:
            raise Exception(f"Timeout memverifikasi perubahan filter ke '{target_period}'.")

    # Tutup drawer filter agar tabel utama tidak terhalang
    try:
        overlays = driver.find_elements(By.CSS_SELECTOR, ".v-overlay--active")
        if overlays:
            safe_click(driver, overlays[0])
            time.sleep(0.3)
        else:
            safe_click(driver, filter_btn)
            time.sleep(0.3)
    except Exception:
        pass

    time.sleep(1.5)
    add_log(f"> Filter '{target_period}' berhasil diterapkan ✅")


def find_search_input(driver, timeout=25):
    """Cari textbox pencarian site secara fleksibel tanpa bergantung penuh pada dynamic ID Vuetify."""
    xpaths = [
        '//*[@id="semua-site"]//input[@placeholder="Cari nama site, site_uniq_id, atau IP"]',
        '//*[@id="semua-site"]/div/div[1]/div/div/div[3]/div/div/div[1]/div[2]/div/div/div/div/div[2]//input',
        '//*[@id="input-95"]',
    ]
    end_time = time.time() + timeout
    while time.time() < end_time:
        for xp in xpaths:
            try:
                el = driver.find_element(By.XPATH, xp)
                if el.is_displayed() and el.is_enabled():
                    return el
            except Exception:
                continue
        time.sleep(0.3)
    raise TimeoutException("Textbox pencarian site tidak ditemukan di halaman.")


def get_search_chip_text(driver):
    """Ambil teks pada chip 'Hasil Pencarian : X'."""
    chip_xpath = '//*[@id="semua-site"]/div/div[1]/div/div/div[1]/div[1]/div[2]/div/span[1]/span'
    try:
        chip = driver.find_element(By.XPATH, chip_xpath)
        return chip.text.strip()
    except Exception:
        return ""


def parse_search_count(chip_text):
    """Ekstrak angka jumlah hasil pencarian dari teks chip."""
    match = re.search(r"Hasil Pencarian\s*:\s*(\d+)", chip_text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def clear_search_input(driver, search_input, default_chip_text):
    """Bersihkan textbox pencarian dan tunggu filter tabel kembali ke kondisi awal."""
    safe_click(driver, search_input)
    search_input.send_keys(Keys.CONTROL + "a")
    search_input.send_keys(Keys.BACKSPACE)
    driver.execute_script(
        "arguments[0].value = ''; arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
        search_input,
    )
    time.sleep(0.5)

    wait_end = time.time() + 10
    while time.time() < wait_end:
        current_chip = get_search_chip_text(driver)
        count = parse_search_count(current_chip)
        if default_chip_text and current_chip == default_chip_text:
            return
        if count is not None and count > 1:
            return
        time.sleep(0.25)


def normalize_text(text):
    """Rapikan spasi berlebih dan ubah ke huruf kecil untuk perbandingan string."""
    return " ".join(str(text).split()).strip().lower()


def sanitize_zabbix_site_name(text):
    """Hapus spesial karakter yang tidak didukung Zabbix (hanya izinkan huruf, angka, spasi, '.', dan '-')."""
    raw = str(text)
    removed = normalize_text(re.sub(r"[^a-zA-Z0-9\s.\-]", "", raw))
    spaced = normalize_text(re.sub(r"[^a-zA-Z0-9\s.\-]", " ", raw))
    return removed, spaced


def is_site_name_matched(target_site_name, web_site_name, allow_sanitized=False):
    """Cek kecocokan nama site Excel dengan td[3] di Zabbix (raw maupun sanitized setelah 5 detik)."""
    norm_target = normalize_text(target_site_name)
    norm_web = normalize_text(web_site_name)

    if not norm_target or not norm_web:
        return False

    if norm_target == norm_web or norm_target in norm_web:
        return True

    if allow_sanitized:
        target_removed, target_spaced = sanitize_zabbix_site_name(target_site_name)
        web_removed, web_spaced = sanitize_zabbix_site_name(web_site_name)

        candidates_target = {t for t in (target_removed, target_spaced) if t}
        candidates_web = {w for w in (web_removed, web_spaced) if w}

        for t in candidates_target:
            for w in candidates_web:
                if t == w or t in w:
                    return True

    return False


def is_first_row_selected(driver, first_row_xpath):
    """Cek apakah baris pertama sudah terpilih via class TR (v-data-table__selected) atau icon checkbox."""
    try:
        tr_el = driver.find_element(By.XPATH, first_row_xpath)
        tr_class = tr_el.get_attribute("class") or ""
        if "v-data-table__selected" in tr_class:
            return True

        icon_el = tr_el.find_element(By.XPATH, ".//td[1]//i")
        icon_class = icon_el.get_attribute("class") or ""
        return "mdi-checkbox-marked" in icon_class
    except Exception:
        return False


def check_first_row_checkbox(driver, first_row_xpath, add_log):
    """Klik checkbox v-simple-checkbox pada baris pertama dengan multi-fallback."""
    checkbox_rel_xpath = './/td[1]//div[contains(@class, "v-simple-checkbox")]'

    tr_el = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.XPATH, first_row_xpath))
    )
    checkbox_el = tr_el.find_element(By.XPATH, checkbox_rel_xpath)

    if is_first_row_selected(driver, first_row_xpath):
        return "already_selected"

    # Metode 1: Standard Selenium Click
    try:
        checkbox_el.click()
        time.sleep(0.35)
        if is_first_row_selected(driver, first_row_xpath):
            return "checked"
    except Exception:
        pass

    # Metode 2: ActionChains
    try:
        tr_el = driver.find_element(By.XPATH, first_row_xpath)
        checkbox_el = tr_el.find_element(By.XPATH, checkbox_rel_xpath)
        ActionChains(driver).move_to_element(checkbox_el).pause(0.1).click().perform()
        time.sleep(0.35)
        if is_first_row_selected(driver, first_row_xpath):
            return "checked"
    except Exception:
        pass

    # Metode 3: JavaScript MouseEvent bubbling ke komponen Vue v-simple-checkbox
    try:
        tr_el = driver.find_element(By.XPATH, first_row_xpath)
        checkbox_el = tr_el.find_element(By.XPATH, checkbox_rel_xpath)
        driver.execute_script(
            """
            const el = arguments[0];
            el.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
            el.dispatchEvent(new MouseEvent('mouseup', { bubbles: true, cancelable: true }));
            el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
            """,
            checkbox_el,
        )
        time.sleep(0.35)
        if is_first_row_selected(driver, first_row_xpath):
            return "checked"
    except Exception as e:
        add_log(f"> [WARN] Fallback JS click gagal: {e}")

    raise Exception("Checkbox gagal tercentang setelah 3 metode klik dicoba.")


def main(
    excel_file,
    save_folder,
    selected_month,
    selected_year,
    add_log,
    update_progress,
    driver,
    start_countdown=None,
    stop_countdown=None,
):
    """Alur utama filter periode (opsional), batch selection, generate report, dan download PDF."""
    try:
        df = pd.read_excel(excel_file, dtype=str)
        if "site_id" not in df.columns:
            raise ValueError("Kolom 'site_id' tidak ditemukan di file Excel.")
    except Exception as e:
        add_log(f"> [ERROR] Gagal membaca file Excel: {e}")
        raise

    has_site_name_col = "site_name" in df.columns
    if has_site_name_col:
        add_log("> Kolom opsional 'site_name' terdeteksi: validasi td[3] aktif untuk baris yang terisi.")
    else:
        add_log("> Kolom 'site_name' tidak ada: menggunakan mode standar (Hasil Pencarian : 1).")

    if "capture_status" not in df.columns:
        df["capture_status"] = ""
    df["capture_status"] = df["capture_status"].fillna("").astype(str)

    skip_statuses = {"Done Capture", "Site ID tidak ditemukan"}
    mask_to_process = ~df["capture_status"].str.strip().isin(skip_statuses)
    df_to_process = df[mask_to_process]

    add_log(f"> Total baris di Excel: {len(df)} | Target diproses: {len(df_to_process)}")

    if df_to_process.empty:
        add_log("> Semua Site ID sudah berstatus 'Done Capture' atau sudah diproses.")
        return driver

    set_download_directory(driver, save_folder)

    # 1. Buka halaman laporan bulanan traffic modem
    try:
        add_log(f"> Membuka halaman: {REPORT_URL}")
        driver.get(REPORT_URL)
    except NoSuchWindowException:
        add_log("> Jendela browser tertutup, menginisialisasi ulang WebDriver...")
        driver = initialize_driver(save_folder)
        driver.get(REPORT_URL)

    time.sleep(1.5)

    # 2. Cek apakah perlu login
    if "auth/login" in driver.current_url:
        handle_login(driver, add_log)
        driver.get(REPORT_URL)
        time.sleep(1.5)

    if "laporan-bulanan-traffic-modem" not in driver.current_url:
        raise Exception(f"Gagal membuka halaman report. URL saat ini: {driver.current_url}")

    # 2b. Terapkan Filter Bulan & Tahun (skip jika sama dengan bulan & tahun saat ini)
    now = datetime.now()
    current_month_name = BULAN_INDONESIA[now.month - 1]
    current_year = now.year
    target_period = f"{selected_month} {selected_year}"

    if selected_month == current_month_name and int(selected_year) == current_year:
        add_log(
            f"> Filter ({target_period}) sama dengan bulan & tahun saat ini, melewati langkah filter."
        )
    else:
        try:
            apply_period_filter(driver, target_period, add_log)
        except Exception as filter_err:
            err_text = str(filter_err)
            add_log(f"> [ERROR FILTER] {err_text}")
            df.loc[df_to_process.index, "capture_status"] = f"Error Filter: {err_text[:60]}"
            save_excel_safe(df, excel_file, add_log)
            raise Exception(f"Gagal menerapkan filter '{target_period}': {err_text}")

    # 3. Tunggu search box dan baca kondisi awal chip total site (setelah filter terpasang)
    search_input = find_search_input(driver, timeout=30)
    time.sleep(1)
    default_chip_text = get_search_chip_text(driver)
    add_log(f"> Halaman siap. Status awal: {default_chip_text or 'Loaded'}")

    total_targets = len(df_to_process)
    unique_checked_count = 0
    selected_indices = []
    duplicate_indices = []

    first_row_xpath = (
        '//*[@id="semua-site"]/div/div[1]/div/div/div[3]/div/div/div[2]/div/div/div/table/tbody/tr[1]'
    )
    first_row_site_name_xpath = (
        '//*[@id="semua-site"]/div/div[1]/div/div/div[3]/div/div/div[2]/div/div/div/table/tbody/tr[1]/td[3]'
    )

    # 4. Loop pencarian dan centang setiap site_id (Timeout total: 60 detik per site)
    for step_idx, (df_idx, row) in enumerate(df_to_process.iterrows(), start=1):
        raw_site_id = row["site_id"]
        site_id = "" if pd.isna(raw_site_id) else str(raw_site_id).strip()

        raw_site_name = row["site_name"] if has_site_name_col else ""
        site_name = (
            ""
            if (not has_site_name_col or pd.isna(raw_site_name) or str(raw_site_name).strip().lower() == "nan")
            else str(raw_site_name).strip()
        )

        update_progress(step_idx, total_targets, site_id or "EMPTY")

        if not site_id or site_id.lower() == "nan":
            add_log(f"> [{step_idx}/{total_targets}] Baris kosong dilewati.")
            df.at[df_idx, "capture_status"] = "Site ID Kosong"
            save_excel_safe(df, excel_file, add_log)
            continue

        if site_name:
            add_log(f"> [{step_idx}/{total_targets}] Mencari Site ID: {site_id} (Target Name: {site_name})")
        else:
            add_log(f"> [{step_idx}/{total_targets}] Mencari Site ID: {site_id}")

        try:
            search_input = find_search_input(driver, timeout=15)
            clear_search_input(driver, search_input, default_chip_text)

            search_input.send_keys(site_id)
            driver.execute_script(
                "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
                search_input,
            )

            search_start_time = time.time()
            wait_search_end = search_start_time + 60

            search_status = "timeout"
            matched_via_sanitized = False
            last_web_site_name = ""
            zero_detected_since = None
            sanitized_log_shown = False

            while time.time() < wait_search_end:
                elapsed_search = time.time() - search_start_time
                allow_sanitized = elapsed_search >= 5.0

                if allow_sanitized and site_name and not sanitized_log_shown:
                    sanitized_log_shown = True
                    sanitized_preview, _ = sanitize_zabbix_site_name(site_name)
                    add_log(
                        f"> [INFO] 5s berlalu, mengaktifkan pencocokan tanpa spesial karakter ('{sanitized_preview}')..."
                    )

                chip_text = get_search_chip_text(driver)
                count = parse_search_count(chip_text)

                if count == 0:
                    if zero_detected_since is None:
                        zero_detected_since = time.time()
                    elif elapsed_search >= 5.0 and (time.time() - zero_detected_since) >= 2.0:
                        search_status = "not_found"
                        break
                else:
                    zero_detected_since = None

                if count == 1:
                    try:
                        tr_el = driver.find_element(By.XPATH, first_row_xpath)
                        if tr_el.is_displayed():
                            if site_name:
                                td3_el = driver.find_element(By.XPATH, first_row_site_name_xpath)
                                last_web_site_name = td3_el.text.strip()

                                if is_site_name_matched(site_name, last_web_site_name, allow_sanitized=False):
                                    search_status = "found_one"
                                    break
                                elif allow_sanitized and is_site_name_matched(
                                    site_name, last_web_site_name, allow_sanitized=True
                                ):
                                    search_status = "found_one"
                                    matched_via_sanitized = True
                                    break
                            else:
                                time.sleep(0.25)
                                search_status = "found_one"
                                break
                    except StaleElementReferenceException:
                        pass

                elif count is not None and count > 1 and chip_text != default_chip_text:
                    if site_name:
                        try:
                            td3_el = driver.find_element(By.XPATH, first_row_site_name_xpath)
                            last_web_site_name = td3_el.text.strip()

                            if is_site_name_matched(site_name, last_web_site_name, allow_sanitized=False):
                                search_status = "found_one"
                                break
                            elif allow_sanitized and is_site_name_matched(
                                site_name, last_web_site_name, allow_sanitized=True
                            ):
                                search_status = "found_one"
                                matched_via_sanitized = True
                                break
                        except Exception:
                            pass

                time.sleep(0.3)

            if search_status == "not_found":
                add_log(f"> [NOT FOUND] {site_id} -> Hasil Pencarian : 0")
                df.at[df_idx, "capture_status"] = "Site ID tidak ditemukan"
                save_excel_safe(df, excel_file, add_log)
                continue

            if search_status != "found_one":
                if site_name and last_web_site_name:
                    add_log(
                        f"> [TIMEOUT/MISMATCH] {site_id} -> Timeout 60s (Excel: '{site_name}', Web: '{last_web_site_name}')"
                    )
                    df.at[df_idx, "capture_status"] = f"Timeout/Mismatch ({last_web_site_name[:30]})"
                else:
                    add_log(f"> [TIMEOUT] {site_id} -> Hasil tidak muncul dalam 60 detik, dilewati.")
                    df.at[df_idx, "capture_status"] = "Timeout Pencarian (>60s)"
                save_excel_safe(df, excel_file, add_log)
                continue

            if matched_via_sanitized:
                add_log(
                    f"> [MATCH] Nama site cocok setelah filter karakter spesial ('{last_web_site_name}')"
                )

            check_result = check_first_row_checkbox(driver, first_row_xpath, add_log)

            if check_result == "already_selected":
                add_log(f"> [DUPLIKAT] {site_id} sudah tercentang sebelumnya, dilewati.")
                duplicate_indices.append(df_idx)
                df.at[df_idx, "capture_status"] = "Selected (Duplicate)"
                save_excel_safe(df, excel_file, add_log)
                continue

            unique_checked_count += 1
            selected_indices.append(df_idx)
            df.at[df_idx, "capture_status"] = "Selected"
            save_excel_safe(df, excel_file, add_log)
            add_log(f"> [OK] {site_id} tercentang ✅ (Total terpilih: {unique_checked_count})")

        except Exception as site_err:
            add_log(f"> [ERROR] Gagal memproses {site_id}: {site_err}")
            df.at[df_idx, "capture_status"] = f"Error: {str(site_err)[:60]}"
            save_excel_safe(df, excel_file, add_log)
            continue

    # 5. Validasi jumlah terpilih sebelum klik Generate
    if unique_checked_count == 0:
        add_log("> Tidak ada site yang berhasil dicentang. Proses Generate dibatalkan.")
        return driver

    try:
        search_input = find_search_input(driver, timeout=10)
        clear_search_input(driver, search_input, default_chip_text)
    except Exception:
        pass

    generate_span_xpath = '//*[@id="semua-site"]/div/div[1]/div/div/div[1]/div[2]/button[2]/span'
    generate_btn_xpath = '//*[@id="semua-site"]/div/div[1]/div/div/div[1]/div[2]/button[2]'

    generate_span = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.XPATH, generate_span_xpath))
    )
    span_text = generate_span.text.strip()
    excel_selected_total = int((df["capture_status"] == "Selected").sum())

    add_log(
        f"> Validasi tombol: '{span_text}' | Tercentang sesi ini: {unique_checked_count} | Status 'Selected' di Excel: {excel_selected_total}"
    )

    if f"({unique_checked_count})" not in span_text:
        raise Exception(
            f"Jumlah pada tombol '{span_text}' tidak cocok dengan jumlah site tercentang ({unique_checked_count})."
        )

    # 6. Klik tombol Generate & Dialog Konfirmasi
    generate_btn = WebDriverWait(driver, 15).until(
        EC.element_to_be_clickable((By.XPATH, generate_btn_xpath))
    )
    add_log("> Mengklik tombol Generate Terpilih...")
    safe_click(driver, generate_btn)
    time.sleep(0.5)

    confirm_xpaths = [
        "//div[contains(@class, 'v-dialog--active')]//button[.//span[normalize-space()='Generate']]",
        '//*[@id="app"]/div[4]/div/div/div[3]/button[2]',
    ]
    confirm_btn = None
    for cxp in confirm_xpaths:
        try:
            confirm_btn = WebDriverWait(driver, 8).until(
                EC.element_to_be_clickable((By.XPATH, cxp))
            )
            if confirm_btn:
                break
        except Exception:
            continue

    if confirm_btn is None:
        raise TimeoutException("Tombol konfirmasi 'Generate' pada dialog tidak ditemukan.")

    add_log("> Mengklik tombol konfirmasi Generate...")
    safe_click(driver, confirm_btn)

    # 7. Pastikan berpindah ke #riwayat-batch-laporan
    try:
        WebDriverWait(driver, 15).until(
            lambda d: "#riwayat-batch-laporan" in d.current_url
        )
        add_log("> Berhasil berpindah ke tab #riwayat-batch-laporan ✅")
    except TimeoutException:
        add_log("> URL belum otomatis berubah ke #riwayat-batch-laporan, mencoba sinkronisasi...")
        if "#riwayat-batch-laporan" not in driver.current_url:
            raise Exception(
                f"Gagal berpindah ke #riwayat-batch-laporan. URL saat ini: {driver.current_url}"
            )

    time.sleep(1.5)

    # 8. Polling status selesai dengan countdown UI (10 detik per site_id)
    total_timeout = 10 * unique_checked_count
    add_log(
        f"> Menunggu proses generate report selesai (Timeout: 10s x {unique_checked_count} site = {total_timeout} detik)..."
    )

    chip_text_xpath = (
        '//*[@id="riwayat-batch-laporan"]/div/div[1]/div/div/div/div[3]/div/div/div[2]/div/div/div/table/tbody/tr[1]/td[13]/span/span'
    )
    chip_wrap_xpath = (
        '//*[@id="riwayat-batch-laporan"]/div/div[1]/div/div/div/div[3]/div/div/div[2]/div/div/div/table/tbody/tr[1]/td[13]/span'
    )

    if start_countdown:
        start_countdown(total_timeout)

    report_ready = False
    try:
        wait_start = time.time()
        while (time.time() - wait_start) < total_timeout:
            if "auth/login" in driver.current_url:
                raise Exception("Sesi login Zabbix berakhir saat menunggu proses batch report.")

            try:
                status_text_el = driver.find_element(By.XPATH, chip_text_xpath)
                status_wrap_el = driver.find_element(By.XPATH, chip_wrap_xpath)

                status_text = status_text_el.text.strip()
                wrap_style = (status_wrap_el.get_attribute("style") or "").lower()
                wrap_class = (status_wrap_el.get_attribute("class") or "").lower()

                has_selesai = "selesai" in status_text.lower()
                is_green = ("green" in wrap_style) or ("green" in wrap_class)

                if has_selesai and is_green:
                    add_log(f"> Report siap didownload! Status: '{status_text}' (Hijau) ✅")
                    report_ready = True
                    break
            except Exception:
                pass

            time.sleep(2)
    finally:
        if stop_countdown:
            stop_countdown()

    if not report_ready:
        for idx in selected_indices + duplicate_indices:
            df.at[idx, "capture_status"] = "Timeout Generate Report"
        save_excel_safe(df, excel_file, add_log)
        raise TimeoutException(
            f"Timeout ({total_timeout} detik): Status batch report belum berubah menjadi 'Selesai' (Hijau)."
        )

    # 9. Klik tombol Download PDF Report & langsung update Excel
    download_btn_xpath = (
        '//*[@id="riwayat-batch-laporan"]/div/div[1]/div/div/div/div[3]/div/div/div[2]/div/div/div/table/tbody/tr[1]/td[14]/div/button[1]'
    )
    download_btn = WebDriverWait(driver, 20).until(
        EC.element_to_be_clickable((By.XPATH, download_btn_xpath))
    )

    add_log("> Mengklik tombol Download PDF Report...")
    safe_click(driver, download_btn)
    time.sleep(2)
    add_log("> Download PDF Report berhasil dipicu ✅")

    # 10. Update massal status Excel menjadi 'Done Capture' dan selesai
    all_completed_indices = selected_indices + duplicate_indices
    for idx in all_completed_indices:
        df.at[idx, "capture_status"] = "Done Capture"

    if save_excel_safe(df, excel_file, add_log):
        add_log(f"> Excel diperbarui: {len(all_completed_indices)} baris ditandai 'Done Capture' ✅")

    return driver