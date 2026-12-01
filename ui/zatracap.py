import os
import sys
import time
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk

from core.utils import check_license
from core.automation_core import (
    BULAN_INDONESIA,
    initialize_driver,
    is_driver_alive,
    set_download_directory,
    main,
)

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


def get_resource_path(relative_path):
    """Ambil path resource dari bundle internal PyInstaller (_MEIPASS) saat frozen, atau root project saat dev."""
    if getattr(sys, "frozen", False):
        base_path = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(base_path, relative_path)


class ZabbixAutomationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Zatton App")
        self.root.geometry("380x640")
        self.root.minsize(380, 640)
        self.root.maxsize(380, 640)

        self._apply_window_icon()

        now = datetime.now()
        default_month = BULAN_INDONESIA[now.month - 1]
        default_year = str(now.year)

        self.excel_file = tk.StringVar(value="")
        self.save_folder = tk.StringVar(value="")
        self.selected_month = tk.StringVar(value=default_month)
        self.selected_year = tk.StringVar(value=default_year)

        self.is_running = False
        self.time_running = False
        self.start_time = None
        self.countdown_running = False
        self.countdown_end_time = None
        self.driver = None

        self.create_widgets()

    def _apply_window_icon(self):
        """Pasang icon aplikasi dari bundle internal agar terbaca di window & taskbar tanpa file luar."""
        icon_path = get_resource_path("mhg-zabbix-capture.ico")
        if not os.path.exists(icon_path):
            print(f"Warning: Icon tidak ditemukan di {icon_path}")
            return
        try:
            self.root.iconbitmap(icon_path)
            # CustomTkinter di Windows menimpa icon bawaan ~200ms setelah init, set ulang pada 250ms
            self.root.after(250, lambda: self.root.iconbitmap(icon_path))
        except tk.TclError as e:
            print(f"Error setting icon: {e}. Using default icon.")

    def create_widgets(self):
        title_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        title_frame.pack(pady=(20, 10), padx=20, fill="x")

        title_label = ctk.CTkLabel(
            title_frame, text="•   Zatton App   •", font=("Inter", 14, "bold")
        )
        title_label.pack(pady=0)

        subtitle_label = ctk.CTkLabel(
            title_frame,
            text="⚡ Zabbix Automation | Monthly Traffic Report ⚡",
            font=("Inter", 12),
        )
        subtitle_label.pack(pady=0)
        
        # Watermark
        watermark_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        watermark_frame.pack(pady=0, padx=10, fill="x")
        watermark_label = ctk.CTkLabel(
            watermark_frame,
            text="©2026 ratipray",
            font=("Inter", 10, "bold"),
            text_color="#505050",
        )
        watermark_label.pack(pady=0)

        # Excel File Selection
        excel_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        excel_frame.pack(pady=(6, 2), padx=20, fill="x")
        excel_label = ctk.CTkLabel(
            excel_frame, text="Pick an Excel File:", font=("Inter", 12)
        )
        excel_label.pack(anchor="w")
        self.excel_entry = ctk.CTkEntry(
            excel_frame, textvariable=self.excel_file, width=240, font=("Inter", 12)
        )
        self.excel_entry.pack(side="left", padx=(0, 10), pady=5)
        excel_browse = ctk.CTkButton(
            excel_frame,
            text="Browse",
            command=self.browse_excel,
            font=("Inter", 12),
            fg_color="#535353",
            hover_color="#676767",
        )
        excel_browse.pack(side="right")

        # Save Folder Selection
        folder_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        folder_frame.pack(pady=(2, 6), padx=20, fill="x")
        folder_label = ctk.CTkLabel(
            folder_frame, text="Select Save Folder:", font=("Inter", 12)
        )
        folder_label.pack(anchor="w")
        self.folder_entry = ctk.CTkEntry(
            folder_frame, textvariable=self.save_folder, width=240, font=("Inter", 12)
        )
        self.folder_entry.pack(side="left", padx=(0, 10), pady=5)
        folder_browse = ctk.CTkButton(
            folder_frame,
            text="Browse",
            command=self.browse_folder,
            font=("Inter", 12),
            fg_color="#535353",
            hover_color="#676767",
        )
        folder_browse.pack(side="right")

        # Filter Periode (1 Row, 2 Columns: Bulan Dropdown + Tahun Integer Entry)
        period_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        period_frame.pack(pady=(2, 8), padx=20, fill="x")
        period_frame.grid_columnconfigure(0, weight=1)
        period_frame.grid_columnconfigure(1, weight=1)

        month_col = ctk.CTkFrame(period_frame, fg_color="transparent")
        month_col.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        month_label = ctk.CTkLabel(
            month_col, text="Bulan Laporan:", font=("Inter", 12)
        )
        month_label.pack(anchor="w")
        self.month_dropdown = ctk.CTkOptionMenu(
            month_col,
            values=BULAN_INDONESIA,
            variable=self.selected_month,
            font=("Inter", 12),
            fg_color="#3B3B3B",
            button_color="#535353",
            button_hover_color="#676767",
        )
        self.month_dropdown.pack(fill="x", pady=(4, 0))

        year_col = ctk.CTkFrame(period_frame, fg_color="transparent")
        year_col.grid(row=0, column=1, padx=(6, 0), sticky="ew")
        year_label = ctk.CTkLabel(
            year_col, text="Tahun Laporan:", font=("Inter", 12)
        )
        year_label.pack(anchor="w")
        self.year_entry = ctk.CTkEntry(
            year_col,
            textvariable=self.selected_year,
            font=("Inter", 12),
            placeholder_text="2026",
        )
        self.year_entry.pack(fill="x", pady=(4, 0))

        # Progress, Elapsed Time & Countdown Timeout
        progress_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        progress_frame.pack(pady=5, padx=20, fill="x")

        self.progress_label = ctk.CTkLabel(
            progress_frame, text="Ready to Start", font=("Inter", 12)
        )
        self.progress_label.pack(anchor="w")

        self.time_elapsed_label = ctk.CTkLabel(
            progress_frame, text="Time Elapsed: 0:00:00:00", font=("Inter", 12)
        )
        self.time_elapsed_label.pack(anchor="w")
        self.time_elapsed_label.pack_forget()

        self.countdown_label = ctk.CTkLabel(
            progress_frame,
            text="Report Timeout Remaining: 00:00:00",
            font=("Inter", 12, "bold"),
            text_color="#F59E0B",
        )
        self.countdown_label.pack(anchor="w")
        self.countdown_label.pack_forget()

        self.progress_bar = ctk.CTkProgressBar(progress_frame, width=350)
        self.progress_bar.set(0)
        self.progress_bar.pack(pady=6)

        # Log Textbox
        log_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        log_frame.pack(pady=5, padx=20, fill="both", expand=True)
        self.log_textbox = ctk.CTkTextbox(log_frame, height=170, font=("Inter", 12))
        self.log_textbox.pack(fill="both", expand=True)
        self.log_textbox.configure(state="disabled")

        # Start Button
        start_button_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        start_button_frame.pack(pady=5, padx=20, fill="x")
        self.start_button = ctk.CTkButton(
            start_button_frame,
            text="Start Automation",
            command=self.start_automation_thread,
            font=("Inter", 12),
            height=34,
        )
        self.start_button.pack(pady=(8, 12))

    def browse_excel(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Excel files", "*.xlsx *.xls")]
        )
        if file_path:
            self.excel_file.set(file_path)

    def browse_folder(self):
        folder_path = filedialog.askdirectory()
        if folder_path:
            self.save_folder.set(folder_path)

    def is_excel_locked(self, file_path):
        """Cek apakah file Excel masih terbuka/terkunci oleh aplikasi lain."""
        try:
            with open(file_path, "r+b"):
                return False
        except PermissionError:
            return True
        except FileNotFoundError:
            return False

    def add_log(self, message):
        self.root.after(0, self._add_log, message)

    def _add_log(self, message):
        self.log_textbox.configure(state="normal")
        lines = self.log_textbox.get("1.0", "end").strip().split("\n")
        if len(lines) >= 30:
            self.log_textbox.delete("1.0", "2.0")
        self.log_textbox.insert("end", message + "\n")
        self.log_textbox.see("end")
        self.log_textbox.configure(state="disabled")

    def update_progress(self, current, total, site_id):
        self.root.after(0, self._update_progress, current, total, site_id)

    def _update_progress(self, current, total, site_id):
        progress = current / total if total > 0 else 0
        self.progress_bar.set(progress)
        self.progress_label.configure(
            text=f"Progress: {current}/{total} Checking site {site_id}"
        )

    def update_time_elapsed(self):
        if self.time_running and self.start_time:
            elapsed = datetime.now() - self.start_time
            total_seconds = int(elapsed.total_seconds())
            days = total_seconds // (24 * 3600)
            hours = (total_seconds % (24 * 3600)) // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60
            time_str = f"{days}:{hours:02d}:{minutes:02d}:{seconds:02d}"
            self.time_elapsed_label.configure(text=f"Time Elapsed: {time_str}")
            self.root.after(1000, self.update_time_elapsed)
            return time_str
        return "0:00:00:00"

    def start_countdown(self, total_seconds):
        self.root.after(0, self._start_countdown, total_seconds)

    def _start_countdown(self, total_seconds):
        self.countdown_running = True
        self.countdown_end_time = time.time() + total_seconds
        self.countdown_label.pack(anchor="w", before=self.progress_bar)
        self._tick_countdown()

    def _tick_countdown(self):
        if self.countdown_running and self.countdown_end_time is not None:
            remaining = max(0, int(self.countdown_end_time - time.time()))
            hours = remaining // 3600
            minutes = (remaining % 3600) // 60
            seconds = remaining % 60
            self.countdown_label.configure(
                text=f"Report Timeout Remaining: {hours:02d}:{minutes:02d}:{seconds:02d}"
            )
            if remaining > 0:
                self.root.after(1000, self._tick_countdown)

    def stop_countdown(self):
        self.root.after(0, self._stop_countdown)

    def _stop_countdown(self):
        self.countdown_running = False
        self.countdown_end_time = None
        self.countdown_label.pack_forget()

    def start_automation_thread(self):
        if self.is_running:
            messagebox.showwarning("Warning", "Automation is already running!")
            return

        # 1. Validasi Lisensi
        success, msg = check_license()
        if not success:
            messagebox.showerror("License Error", msg)
            return

        excel_file = self.excel_file.get().strip()
        save_folder = self.save_folder.get().strip()
        selected_month = self.selected_month.get().strip()
        raw_year = self.selected_year.get().strip()

        if not excel_file or not save_folder:
            messagebox.showerror("Error", "Please select Excel file and save folder")
            return

        if not os.path.exists(excel_file):
            messagebox.showerror("Error", "Selected Excel file does not exist")
            return

        if selected_month not in BULAN_INDONESIA:
            messagebox.showerror("Error", "Silahkan pilih Bulan Laporan yang valid.")
            return

        if not raw_year.isdigit() or len(raw_year) != 4:
            messagebox.showerror("Error", "Tahun Laporan harus berupa angka 4 digit (contoh: 2026).")
            return
        selected_year = int(raw_year)

        # 2. Pre-flight check: pastikan file Excel tidak sedang dibuka user
        if self.is_excel_locked(excel_file):
            messagebox.showerror(
                "Excel Terkunci",
                "File Excel masih terbuka! Harap tutup file Excel terlebih dahulu agar status dapat di-update secara otomatis.",
            )
            return

        # 3. Driver reuse & sinkronisasi folder download
        if self.driver is None or not is_driver_alive(self.driver):
            self.driver = initialize_driver(save_folder)
            self.add_log("> WebDriver baru diinisialisasi")
        else:
            set_download_directory(self.driver, save_folder)
            self.add_log("> Menggunakan WebDriver yang sudah terbuka (reuse)")

        self.is_running = True
        self.time_running = True
        self.start_time = datetime.now()
        self.progress_bar.set(0)
        self.time_elapsed_label.pack(anchor="w", before=self.progress_bar)
        self.update_time_elapsed()
        self.start_button.configure(state="disabled")

        threading.Thread(
            target=self.run_automation,
            args=(excel_file, save_folder, selected_month, selected_year),
            daemon=True,
        ).start()

    def run_automation(self, excel_file, save_folder, selected_month, selected_year):
        try:
            self.add_log("> Starting Automation..")
            self.driver = main(
                excel_file=excel_file,
                save_folder=save_folder,
                selected_month=selected_month,
                selected_year=selected_year,
                add_log=self.add_log,
                update_progress=self.update_progress,
                driver=self.driver,
                start_countdown=self.start_countdown,
                stop_countdown=self.stop_countdown,
            )
            self.root.after(
                0, lambda: messagebox.showinfo("Success", "Automation completed!")
            )
            time.sleep(0.25)
            time_str = self.update_time_elapsed()
            self.add_log(f"> Time Elapsed: {time_str}")
        except Exception as e:
            err_msg = str(e)
            self.root.after(
                0, lambda: messagebox.showerror("Error", f"Automation failed: {err_msg}")
            )
            time.sleep(0.25)
            time_str = self.update_time_elapsed()
            self.add_log(f"> Time Elapsed: {time_str}")
        finally:
            self.is_running = False
            self.time_running = False
            self.stop_countdown()
            self.root.after(0, lambda: self.start_button.configure(state="normal"))
            self.root.after(0, lambda: self.time_elapsed_label.pack_forget())


if __name__ == "__main__":
    root = ctk.CTk()
    app = ZabbixAutomationApp(root)
    root.mainloop()