from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path


class YouTubeDownloaderApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("YT Downloader")
        self.root.geometry("680x700")
        self.root.configure(bg="#18181b")
        self.root.resizable(True, True)

        self.is_downloading = False
        self.stop_requested = False
        self.active_procs = set()
        self.procs_lock = threading.Lock()
        self.config_path = Path(__file__).parent / "config.json"
        self.log_path = Path(__file__).parent / "log.txt"
        self.download_dir = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.format_var = tk.StringVar(value="best_mp4")
        self.proxy_var = tk.StringVar()
        self.cookies_var = tk.StringVar(value="Нет")

        self._build_ui()
        self._load_config()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        bg = "#18181b"
        card_bg = "#27272a"
        fg = "#f4f4f5"
        muted = "#a1a1aa"
        accent = "#ef4444"

        main = tk.Frame(self.root, bg=bg, padx=20, pady=16)
        main.pack(fill="both", expand=True)

        # Header
        tk.Label(
            main,
            text="YouTube Batch Downloader",
            font=("Segoe UI", 16, "bold"),
            bg=bg,
            fg=fg,
        ).pack(anchor="w")
        tk.Label(
            main,
            text="Вставь ссылки (по одной на строку), выбери папку и жми скачать",
            font=("Segoe UI", 9),
            bg=bg,
            fg=muted,
        ).pack(anchor="w", pady=(2, 12))

        # URLs input
        tk.Label(main, text="Ссылки на видео:", font=("Segoe UI", 10, "bold"), bg=bg, fg=fg).pack(anchor="w")
        self.urls_text = tk.Text(
            main,
            height=8,
            bg=card_bg,
            fg=fg,
            insertbackground=fg,
            relief="flat",
            font=("Consolas", 10),
            padx=10,
            pady=8,
        )
        self.urls_text.pack(fill="x", pady=(4, 12))
        self._enable_clipboard(self.urls_text)

        # Folder selection
        tk.Label(main, text="Папка сохранения:", font=("Segoe UI", 10, "bold"), bg=bg, fg=fg).pack(anchor="w")
        folder_frame = tk.Frame(main, bg=bg)
        folder_frame.pack(fill="x", pady=(4, 12))

        self.folder_entry = tk.Entry(
            folder_frame,
            textvariable=self.download_dir,
            bg=card_bg,
            fg=fg,
            insertbackground=fg,
            relief="flat",
            font=("Segoe UI", 10),
        )
        self.folder_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self._enable_clipboard(self.folder_entry)

        tk.Button(
            folder_frame,
            text="Выбрать...",
            command=self._browse_folder,
            bg="#3f3f46",
            fg=fg,
            activebackground="#52525b",
            activeforeground=fg,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="right")

        # Proxy input
        tk.Label(
            main,
            text="Прокси (необязательно, например http://127.0.0.1:1080 или socks5://...):",
            font=("Segoe UI", 10, "bold"),
            bg=bg,
            fg=fg,
        ).pack(anchor="w")
        proxy_frame = tk.Frame(main, bg=bg)
        proxy_frame.pack(fill="x", pady=(4, 12))

        self.proxy_entry = tk.Entry(
            proxy_frame,
            textvariable=self.proxy_var,
            bg=card_bg,
            fg=fg,
            insertbackground=fg,
            relief="flat",
            font=("Segoe UI", 10),
        )
        self.proxy_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self._enable_clipboard(self.proxy_entry)

        self.test_proxy_btn = tk.Button(
            proxy_frame,
            text="Проверить",
            command=self._test_proxy,
            bg="#3f3f46",
            fg=fg,
            activebackground="#52525b",
            activeforeground=fg,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=6,
            cursor="hand2",
        )
        self.test_proxy_btn.pack(side="right")

        # Format selection
        fmt_frame = tk.Frame(main, bg=bg)
        fmt_frame.pack(fill="x", pady=(0, 12))
        tk.Label(fmt_frame, text="Формат:", font=("Segoe UI", 10, "bold"), bg=bg, fg=fg).pack(side="left", padx=(0, 12))

        formats = [
            ("Лучшее качество (MP4)", "best_mp4"),
            ("1080p (MP4)", "1080p"),
            ("720p (MP4)", "720p"),
            ("Только звук (MP3)", "mp3"),
        ]
        for label, val in formats:
            tk.Radiobutton(
                fmt_frame,
                text=label,
                variable=self.format_var,
                value=val,
                bg=bg,
                fg=fg,
                selectcolor=card_bg,
                activebackground=bg,
                activeforeground=fg,
                font=("Segoe UI", 9),
            ).pack(side="left", padx=(0, 10))

        # Cookies from browser
        cookies_frame = tk.Frame(main, bg=bg)
        cookies_frame.pack(fill="x", pady=(0, 12))
        tk.Label(
            cookies_frame,
            text="Cookies из браузера (если просит вход / антибот):",
            font=("Segoe UI", 10, "bold"),
            bg=bg,
            fg=fg,
        ).pack(side="left", padx=(0, 12))

        browsers = ["Нет", "zen", "chrome", "edge", "firefox", "opera", "brave", "vivaldi"]
        cookies_menu = ttk.Combobox(
            cookies_frame,
            textvariable=self.cookies_var,
            values=browsers,
            state="readonly",
            width=12,
        )
        cookies_menu.pack(side="left")

        # Download & Stop buttons
        btn_frame = tk.Frame(main, bg=bg)
        btn_frame.pack(fill="x", pady=(0, 10))

        self.dl_btn = tk.Button(
            btn_frame,
            text="Скачать всё",
            command=self._start_download,
            bg=accent,
            fg="#ffffff",
            activebackground="#dc2626",
            activeforeground="#ffffff",
            relief="flat",
            font=("Segoe UI", 11, "bold"),
            pady=8,
            cursor="hand2",
        )
        self.dl_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.stop_btn = tk.Button(
            btn_frame,
            text="Остановить",
            command=self._stop_download,
            bg="#3f3f46",
            fg=fg,
            activebackground="#52525b",
            activeforeground=fg,
            relief="flat",
            font=("Segoe UI", 11, "bold"),
            padx=18,
            pady=8,
            state="disabled",
            cursor="hand2",
        )
        self.stop_btn.pack(side="right")

        # Progress bar + percentage label
        self.progress_label = tk.Label(
            main,
            text="0%",
            font=("Segoe UI", 9, "bold"),
            bg=bg,
            fg=muted,
        )
        self.progress_label.pack(anchor="e", pady=(0, 2))

        self.progress = ttk.Progressbar(main, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(0, 10))

        # Log output
        tk.Label(main, text="Лог:", font=("Segoe UI", 9, "bold"), bg=bg, fg=muted).pack(anchor="w")
        self.log_text = tk.Text(
            main,
            height=9,
            bg="#09090b",
            fg="#d4d4d8",
            relief="flat",
            font=("Consolas", 9),
            padx=8,
            pady=6,
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True, pady=(4, 0))

    def _load_config(self):
        if not self.config_path.exists():
            return
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            if data.get("download_dir"):
                self.download_dir.set(data["download_dir"])
            if data.get("proxy"):
                self.proxy_var.set(data["proxy"])
            if data.get("format"):
                self.format_var.set(data["format"])
            if data.get("cookies"):
                self.cookies_var.set(data["cookies"])
            if data.get("urls"):
                self.urls_text.insert("1.0", data["urls"])
        except Exception:
            pass

    def _save_config(self):
        data = {
            "download_dir": self.download_dir.get().strip(),
            "proxy": self.proxy_var.get().strip(),
            "format": self.format_var.get(),
            "cookies": self.cookies_var.get(),
            "urls": self.urls_text.get("1.0", "end").strip(),
        }
        try:
            self.config_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _on_close(self):
        self._save_config()
        self.root.destroy()

    def _enable_clipboard(self, widget):
        menu = tk.Menu(widget, tearoff=0, bg="#27272a", fg="#f4f4f5", activebackground="#3f3f46")
        menu.add_command(label="Вставить", command=lambda: widget.event_generate("<<Paste>>"))
        menu.add_command(label="Копировать", command=lambda: widget.event_generate("<<Copy>>"))
        menu.add_command(label="Вырезать", command=lambda: widget.event_generate("<<Cut>>"))
        menu.add_separator()
        menu.add_command(label="Выделить всё", command=lambda: self._select_all(widget))

        widget.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        widget.bind("<Control-KeyPress>", lambda e: self._handle_ctrl_key(e, widget))

    def _select_all(self, widget):
        if isinstance(widget, tk.Text):
            widget.tag_add("sel", "1.0", "end")
        else:
            widget.select_range(0, "end")

    def _handle_ctrl_key(self, event, widget):
        # Fix Ctrl+V/C/X/A on Russian keyboard layout in Windows tkinter
        if event.keycode == 86:  # V
            widget.event_generate("<<Paste>>")
            return "break"
        elif event.keycode == 67:  # C
            widget.event_generate("<<Copy>>")
            return "break"
        elif event.keycode == 88:  # X
            widget.event_generate("<<Cut>>")
            return "break"
        elif event.keycode == 65:  # A
            self._select_all(widget)
            return "break"

    def _normalize_proxy(self, raw: str) -> str:
        raw = raw.strip()
        if not raw:
            return ""
        if "://" in raw:
            return raw
        parts = raw.split(":")
        if len(parts) == 4:
            ip, port, user, password = parts
            return f"http://{user}:{password}@{ip}:{port}"
        if len(parts) == 2:
            ip, port = parts
            return f"http://{ip}:{port}"
        return raw

    def _test_proxy(self):
        proxy = self._normalize_proxy(self.proxy_var.get())
        if not proxy:
            messagebox.showwarning("Прокси", "Введи адрес прокси для проверки.")
            return

        self.test_proxy_btn.configure(state="disabled", text="Проверяю...")
        self._log(f"Проверяю прокси: {proxy} ...")
        threading.Thread(target=self._test_proxy_worker, args=(proxy,), daemon=True).start()

    def _test_proxy_worker(self, proxy: str):
        cmd = [
            "curl",
            "-s",
            "-o",
            "nul" if os.name == "nt" else "/dev/null",
            "-w",
            "%{http_code}",
            "--max-time",
            "10",
            "-x",
            proxy,
            "https://www.youtube.com",
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            code = proc.stdout.strip()
            if proc.returncode == 0 and code in ("200", "301", "302", "303"):
                self._log(f"Прокси работает! Ответ YouTube: HTTP {code}")
            else:
                err = proc.stderr.strip() or f"код {proc.returncode}, HTTP {code}"
                self._log(f"Прокси НЕ работает: {err}")
        except subprocess.TimeoutExpired:
            self._log("Прокси НЕ работает: таймаут (слишком долго отвечает)")
        except Exception as e:
            self._log(f"Ошибка проверки прокси: {e}")
        finally:
            self.root.after(0, lambda: self.test_proxy_btn.configure(state="normal", text="Проверить"))

    def _browse_folder(self):
        chosen = filedialog.askdirectory(initialdir=self.download_dir.get())
        if chosen:
            self.download_dir.set(chosen)

    def _log(self, msg: str):
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
        except Exception:
            pass

        def append():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        self.root.after(0, append)

    def _start_download(self):
        if self.is_downloading:
            return

        raw = self.urls_text.get("1.0", "end").strip()
        urls = [line.strip() for line in raw.splitlines() if line.strip()]
        if not urls:
            messagebox.showwarning("Пусто", "Вставь хотя бы одну ссылку на видео.")
            return

        out_dir = self.download_dir.get().strip()
        if not out_dir:
            messagebox.showwarning("Папка", "Укажи папку для сохранения.")
            return

        os.makedirs(out_dir, exist_ok=True)
        self.is_downloading = True
        self.stop_requested = False
        self.dl_btn.configure(state="disabled", text="Качаю...")
        self.stop_btn.configure(state="normal")
        self.progress["maximum"] = 100
        self.progress["value"] = 0
        self.progress_label.configure(text=f"0% (0/{len(urls)})")

        threading.Thread(target=self._download_worker, args=(urls, out_dir), daemon=True).start()

    def _stop_download(self):
        if not self.is_downloading:
            return
        self.stop_requested = True
        self.stop_btn.configure(state="disabled", text="Останавливаю...")
        self._log("Останавливаю скачивание...")
        with self.procs_lock:
            for proc in list(self.active_procs):
                if proc.poll() is None:
                    try:
                        proc.terminate()
                    except Exception:
                        pass

    def _build_ytdlp_cmd(self, url: str, out_dir: str) -> list[str]:
        fmt = self.format_var.get()
        out_tmpl = os.path.join(out_dir, "%(title)s.%(ext)s")
        cmd = [
            "yt-dlp",
            "--no-playlist",
            "-N",
            "8",
            "-o",
            out_tmpl,
        ]

        proxy = self._normalize_proxy(self.proxy_var.get())
        if proxy:
            cmd += ["--proxy", proxy]

        cookies_browser = self.cookies_var.get()
        if cookies_browser and cookies_browser != "Нет":
            if cookies_browser == "zen":
                zen_profiles = Path(os.environ.get("APPDATA", "")) / "zen" / "Profiles"
                if zen_profiles.exists():
                    cmd += ["--cookies-from-browser", f"firefox:{zen_profiles}"]
                else:
                    cmd += ["--cookies-from-browser", "firefox"]
            else:
                cmd += ["--cookies-from-browser", cookies_browser]

        if fmt == "mp3":
            cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
        elif fmt == "1080p":
            cmd += ["-f", "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best", "--merge-output-format", "mp4"]
        elif fmt == "720p":
            cmd += ["-f", "bestvideo[height<=720]+bestaudio/best[height<=720]/best", "--merge-output-format", "mp4"]
        else:  # best_mp4
            cmd += ["-f", "bestvideo+bestaudio/best", "--merge-output-format", "mp4"]

        cmd.append(url)
        return cmd

    def _update_progress(self, overall_pct: float, label_text: str):
        def apply():
            self.progress.configure(value=overall_pct)
            self.progress_label.configure(text=label_text)

        self.root.after(0, apply)

    def _download_worker(self, urls: list[str], out_dir: str):
        total = len(urls)
        ok = 0
        done_count = 0
        pct_re = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")
        progress_map = {i: 0.0 for i in range(1, total + 1)}
        state_lock = threading.Lock()

        def download_one(idx: int, url: str) -> bool:
            nonlocal ok, done_count
            if self.stop_requested:
                return False

            self._log(f"[{idx}/{total}] Качаю: {url}")
            cmd = self._build_ytdlp_cmd(url, out_dir)
            proc = None
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                with self.procs_lock:
                    self.active_procs.add(proc)

                for line in proc.stdout:
                    if self.stop_requested:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    m = pct_re.search(line)
                    if m:
                        vid_pct = float(m.group(1))
                        with state_lock:
                            progress_map[idx] = max(progress_map[idx], vid_pct)
                            overall = sum(progress_map.values()) / total
                            done_snap = done_count
                        self._update_progress(overall, f"{overall:.1f}% ({done_snap}/{total} готово)")
                    if "[download]" in line or "ERROR" in line or "Destination" in line:
                        self._log(f"[{idx}/{total}] {line}")

                proc.wait()
                if self.stop_requested:
                    self._log(f"[{idx}/{total}] Прервано пользователем")
                    return False

                if proc.returncode == 0:
                    with state_lock:
                        ok += 1
                        done_count += 1
                        progress_map[idx] = 100.0
                        overall = sum(progress_map.values()) / total
                        done_snap = done_count
                    self._update_progress(overall, f"{overall:.1f}% ({done_snap}/{total} готово)")
                    self._log(f"[{idx}/{total}] Готово!")
                    return True
                else:
                    self._log(f"[{idx}/{total}] Ошибка (код {proc.returncode})")
                    return False
            except Exception as e:
                self._log(f"[{idx}/{total}] Исключение: {e}")
                return False
            finally:
                if proc is not None:
                    with self.procs_lock:
                        self.active_procs.discard(proc)

        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(download_one, idx, url) for idx, url in enumerate(urls, start=1)]
            for f in as_completed(futures):
                try:
                    f.result()
                except Exception:
                    pass

        if self.stop_requested:
            self._log(f"--- Остановлено: скачано {ok}/{total} ---")
        else:
            self._log(f"--- Завершено: {ok}/{total} успешно ---")
        self.root.after(0, self._finish_download)

    def _finish_download(self):
        self.is_downloading = False
        self.stop_requested = False
        with self.procs_lock:
            self.active_procs.clear()
        self.dl_btn.configure(state="normal", text="Скачать всё")
        self.stop_btn.configure(state="disabled", text="Остановить")


if __name__ == "__main__":
    root = tk.Tk()
    app = YouTubeDownloaderApp(root)
    root.mainloop()
