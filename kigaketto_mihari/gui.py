# 📌 GUIランチャー
"""きがけっと みはり（Kigaketto Mihari）のtkinter GUI。

きがけっと KIGAKETTO — 気が利く道具を、ポケットに。
非WindowsではWindows専用ボタンを押すと日本語案内を表示して安全に止まる。
"""

import json
import queue
import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from . import __version__, windows_ops
from .logic import clipboard_guard, overlays, profiles, volume
from .logic.autostart import is_safe_to_disable
from .logic.platform_guard import WindowsOnlyError, is_windows

# 📌 アプリ表示名
APP_TITLE = f"きがけっと みはり（Kigaketto Mihari）v{__version__}"


# 📌 メインウィンドウ
class MihariApp(tk.Tk):
    # 💡 ウィンドウとタブを組み立てる
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("760x560")
        self._clipboard_watch_id: str | None = None
        self._clipboard_fingerprint = ""
        self._windows_cache: list = []
        self._autostart_cache: list = []
        self._profiles: list[profiles.AppProfile] = profiles.sample_profiles()
        self._caps_overlay: CapsOverlay | None = None
        self._cursor_overlay: CursorOverlay | None = None
        self._key_overlay: KeyOverlay | None = None

        header = ttk.Label(
            self,
            text="きがけっと KIGAKETTO — 気が利く道具を、ポケットに。",
            font=("", 11, "bold"),
        )
        header.pack(anchor="w", padx=10, pady=(8, 0))
        if not is_windows():
            ttk.Label(
                self,
                text="※ 現在はWindows以外で起動しています。Windows専用機能は案内表示のみで実行しません。",
                foreground="#b06000",
            ).pack(anchor="w", padx=10)

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self._build_safe_mode_tab(notebook)
        self._build_clipboard_tab(notebook)
        self._build_detective_tab(notebook)
        self._build_window_tab(notebook)
        self._build_volume_tab(notebook)
        self._build_autostart_tab(notebook)
        self._build_profile_tab(notebook)
        self._build_overlay_tab(notebook)

    # 💡 Windows専用処理を安全に実行し、結果をテキスト欄へ出す
    def _run_safe(self, func: Callable[[], str], output: tk.Text) -> None:
        try:
            result = func()
        except (WindowsOnlyError, OSError, ValueError) as error:
            result = str(error)
        output.delete("1.0", "end")
        output.insert("1.0", result)

    # 💡 結果表示用テキスト欄を作る
    def _make_output(self, parent: ttk.Frame, height: int = 10) -> tk.Text:
        output = tk.Text(parent, height=height, wrap="word")
        output.pack(fill="both", expand=True, padx=8, pady=8)
        return output

    # 📌 画面共有セーフモードのタブ
    def _build_safe_mode_tab(self, notebook: ttk.Notebook) -> None:
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="画面共有")
        ttk.Label(
            frame,
            text="デスクトップアイコンを隠して画面共有に備えます。開始前の状態を保存し、解除時に確実に戻します。",
            wraplength=700,
        ).pack(anchor="w", padx=8, pady=8)
        output = self._make_output(frame)
        buttons = ttk.Frame(frame)
        buttons.pack(padx=8, pady=4)
        ttk.Button(
            buttons,
            text="セーフモード開始",
            command=lambda: self._run_safe(windows_ops.safe_mode_enable, output),
        ).pack(side="left", padx=4)
        ttk.Button(
            buttons,
            text="セーフモード解除（復元）",
            command=lambda: self._run_safe(windows_ops.safe_mode_disable, output),
        ).pack(side="left", padx=4)

    # 📌 コピペ事故番人のタブ
    def _build_clipboard_tab(self, notebook: ttk.Notebook) -> None:
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="コピペ番人")
        ttk.Label(
            frame,
            text="クリップボードを監視し、トークン・パスワード・メール・IPらしき文字列を検出したら警告します。値はマスク表示し、記録しません。",
            wraplength=700,
        ).pack(anchor="w", padx=8, pady=8)
        self._clipboard_status = ttk.Label(frame, text="監視: 停止中")
        self._clipboard_status.pack(anchor="w", padx=8)
        buttons = ttk.Frame(frame)
        buttons.pack(padx=8, pady=4)
        ttk.Button(buttons, text="監視開始", command=self._start_clipboard_watch).pack(
            side="left", padx=4
        )
        ttk.Button(buttons, text="監視停止", command=self._stop_clipboard_watch).pack(
            side="left", padx=4
        )
        ttk.Label(frame, text="試し検査（貼り付けて検査。値は保存しません）:").pack(
            anchor="w", padx=8, pady=(10, 0)
        )
        self._clipboard_test = tk.Text(frame, height=4, wrap="word")
        self._clipboard_test.pack(fill="x", padx=8, pady=4)
        output = self._make_output(frame, height=6)
        ttk.Button(
            frame,
            text="試し検査を実行",
            command=lambda: self._run_safe(self._scan_test_text, output),
        ).pack(padx=8, pady=4)

    # 💡 試し検査テキストを走査する
    def _scan_test_text(self) -> str:
        findings = clipboard_guard.scan_text(self._clipboard_test.get("1.0", "end"))
        if not findings:
            return "秘密情報らしきものは見つかりませんでした。"
        return clipboard_guard.warning_message(findings)

    # 💡 クリップボード監視を開始する
    def _start_clipboard_watch(self) -> None:
        if self._clipboard_watch_id is not None:
            return
        self._clipboard_status.config(text="監視: 実行中")
        self._poll_clipboard()

    # 💡 クリップボード監視を停止する
    def _stop_clipboard_watch(self) -> None:
        if self._clipboard_watch_id is not None:
            self.after_cancel(self._clipboard_watch_id)
            self._clipboard_watch_id = None
        self._clipboard_status.config(text="監視: 停止中")

    # 💡 クリップボードを定期確認する（値はハッシュ比較のみ）
    def _poll_clipboard(self) -> None:
        try:
            text = self.clipboard_get()
        except tk.TclError:
            text = ""
        fingerprint = clipboard_guard.content_fingerprint(text)
        if text and fingerprint != self._clipboard_fingerprint:
            self._clipboard_fingerprint = fingerprint
            findings = clipboard_guard.scan_text(text)
            if findings:
                messagebox.showwarning(
                    "コピペ事故番人",
                    clipboard_guard.warning_message(findings),
                    parent=self,
                )
        self._clipboard_watch_id = self.after(800, self._poll_clipboard)

    # 📌 PC犯人探しのタブ
    def _build_detective_tab(self, notebook: ttk.Notebook) -> None:
        from .logic.pc_detective import USB_GUIDANCE

        frame = ttk.Frame(notebook)
        notebook.add(frame, text="PC犯人探し")
        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=8)
        ttk.Label(row, text="ポート番号:").pack(side="left")
        port_entry = ttk.Entry(row, width=10)
        port_entry.insert(0, "8080")
        port_entry.pack(side="left", padx=4)
        output = self._make_output(frame)
        ttk.Button(
            row,
            text="ポート使用者を調べる",
            command=lambda: self._run_safe(
                lambda: windows_ops.investigate_port(int(port_entry.get())), output
            ),
        ).pack(side="left", padx=4)
        ttk.Button(
            row,
            text="スリープ妨害を調べる",
            command=lambda: self._run_safe(windows_ops.investigate_sleep_blockers, output),
        ).pack(side="left", padx=4)
        row2 = ttk.Frame(frame)
        row2.pack(fill="x", padx=8, pady=4)
        ttk.Label(row2, text="ファイルパス:").pack(side="left")
        file_entry = ttk.Entry(row2)
        file_entry.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(
            row2,
            text="ロック確認",
            command=lambda: self._run_safe(
                lambda: windows_ops.check_file_locked(file_entry.get()), output
            ),
        ).pack(side="left", padx=4)
        ttk.Label(frame, text=USB_GUIDANCE, wraplength=700, justify="left").pack(
            anchor="w", padx=8, pady=8
        )

    # 📌 ウィンドウ最前面ピンのタブ
    def _build_window_tab(self, notebook: ttk.Notebook) -> None:
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="ウィンドウ")
        self._window_list = tk.Listbox(frame, height=12)
        self._window_list.pack(fill="both", expand=True, padx=8, pady=8)
        row = ttk.Frame(frame)
        row.pack(padx=8, pady=4)
        ttk.Button(row, text="一覧更新", command=self._refresh_windows).pack(
            side="left", padx=4
        )
        ttk.Button(
            row, text="最前面化", command=lambda: self._apply_topmost(True)
        ).pack(side="left", padx=4)
        ttk.Button(
            row, text="最前面解除", command=lambda: self._apply_topmost(False)
        ).pack(side="left", padx=4)
        ttk.Label(row, text="不透明度%:").pack(side="left", padx=(12, 0))
        self._opacity = tk.IntVar(value=100)
        ttk.Scale(row, from_=10, to=100, variable=self._opacity, length=140).pack(
            side="left", padx=4
        )
        ttk.Button(row, text="透明度適用", command=self._apply_opacity).pack(
            side="left", padx=4
        )

    # 💡 ウィンドウ一覧を更新する
    def _refresh_windows(self) -> None:
        try:
            self._windows_cache = windows_ops.list_windows(own_title=APP_TITLE)
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("ウィンドウ最前面ピン", str(error), parent=self)
            return
        self._window_list.delete(0, "end")
        for window in self._windows_cache:
            self._window_list.insert("end", window.title)

    # 💡 選択中ウィンドウを返す
    def _selected_window(self):
        selection = self._window_list.curselection()
        if not selection:
            messagebox.showinfo("ウィンドウ最前面ピン", "ウィンドウを選んでください。", parent=self)
            return None
        return self._windows_cache[selection[0]]

    # 💡 最前面化／解除を適用する
    def _apply_topmost(self, enabled: bool) -> None:
        window = self._selected_window()
        if window is None:
            return
        try:
            windows_ops.set_topmost(window.handle, enabled)
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("ウィンドウ最前面ピン", str(error), parent=self)

    # 💡 透明度を適用する
    def _apply_opacity(self) -> None:
        window = self._selected_window()
        if window is None:
            return
        try:
            windows_ops.set_opacity(window.handle, self._opacity.get())
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("ウィンドウ最前面ピン", str(error), parent=self)

    # 📌 アプリ別音量のタブ
    def _build_volume_tab(self, notebook: ttk.Notebook) -> None:
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="音量")
        if volume.pycaw_available():
            note = "pycawが見つかりました。アプリ別音量を操作できます。"
        else:
            note = volume.PYCAW_MISSING_NOTE
        ttk.Label(frame, text=note, wraplength=700, justify="left").pack(
            anchor="w", padx=8, pady=8
        )
        self._volume_list = tk.Listbox(frame, height=8)
        self._volume_list.pack(fill="both", expand=True, padx=8, pady=4)
        row = ttk.Frame(frame)
        row.pack(padx=8, pady=4)
        ttk.Button(row, text="アプリ一覧更新", command=self._refresh_volume_apps).pack(
            side="left", padx=4
        )
        ttk.Label(row, text="音量%:").pack(side="left", padx=(12, 0))
        self._app_volume = tk.IntVar(value=50)
        ttk.Scale(row, from_=0, to=100, variable=self._app_volume, length=140).pack(
            side="left", padx=4
        )
        ttk.Button(row, text="アプリ音量適用", command=self._apply_app_volume).pack(
            side="left", padx=4
        )
        row2 = ttk.Frame(frame)
        row2.pack(padx=8, pady=8)
        ttk.Label(row2, text="全体音量（代替）:").pack(side="left")
        for label, action in (("下げる", "down"), ("上げる", "up"), ("ミュート切替", "mute")):
            ttk.Button(
                row2,
                text=label,
                command=lambda a=action: self._send_volume(a),
            ).pack(side="left", padx=4)

    # 💡 音量キー代替を送る
    def _send_volume(self, action: str) -> None:
        try:
            windows_ops.send_volume_key(volume.volume_key_for(action))
        except (WindowsOnlyError, OSError, ValueError) as error:
            messagebox.showinfo("アプリ別音量", str(error), parent=self)

    # 💡 pycawでアプリ一覧を取得する
    def _refresh_volume_apps(self) -> None:
        try:
            names = windows_ops.list_app_volumes()
        except (WindowsOnlyError, OSError, RuntimeError) as error:
            messagebox.showinfo("アプリ別音量", str(error), parent=self)
            return
        self._volume_list.delete(0, "end")
        for name in names:
            self._volume_list.insert("end", name)

    # 💡 選択アプリへ音量を適用する
    def _apply_app_volume(self) -> None:
        selection = self._volume_list.curselection()
        if not selection:
            messagebox.showinfo("アプリ別音量", "アプリを選んでください。", parent=self)
            return
        name = self._volume_list.get(selection[0])
        try:
            windows_ops.set_app_volume(
                name, volume.clamp_volume_percent(self._app_volume.get())
            )
        except (WindowsOnlyError, OSError, RuntimeError) as error:
            messagebox.showinfo("アプリ別音量", str(error), parent=self)

    # 📌 自動起動棚卸しのタブ
    def _build_autostart_tab(self, notebook: ttk.Notebook) -> None:
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="自動起動")
        ttk.Label(
            frame,
            text="Runキーとスタートアップフォルダの一覧です。無効化前にバックアップへ保存するので復元できます。",
            wraplength=700,
        ).pack(anchor="w", padx=8, pady=8)
        self._autostart_list = tk.Listbox(frame, height=14)
        self._autostart_list.pack(fill="both", expand=True, padx=8, pady=4)
        row = ttk.Frame(frame)
        row.pack(padx=8, pady=4)
        ttk.Button(row, text="一覧更新", command=self._refresh_autostart).pack(
            side="left", padx=4
        )
        ttk.Button(row, text="選択項目を無効化", command=self._disable_autostart).pack(
            side="left", padx=4
        )
        ttk.Button(row, text="バックアップから復元", command=self._restore_autostart).pack(
            side="left", padx=4
        )

    # 💡 自動起動一覧を更新する
    def _refresh_autostart(self) -> None:
        try:
            self._autostart_cache = windows_ops.list_autostart()
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("自動起動棚卸し", str(error), parent=self)
            return
        self._autostart_list.delete(0, "end")
        for entry in self._autostart_cache:
            self._autostart_list.insert(
                "end", f"[{entry.source}] {entry.name} — {entry.command}"
            )

    # 💡 選択した自動起動項目を無効化する
    def _disable_autostart(self) -> None:
        selection = self._autostart_list.curselection()
        if not selection:
            messagebox.showinfo("自動起動棚卸し", "項目を選んでください。", parent=self)
            return
        entry = self._autostart_cache[selection[0]]
        if not is_safe_to_disable(entry):
            messagebox.showwarning(
                "自動起動棚卸し", "システム系のため無効化しません。", parent=self
            )
            return
        if not messagebox.askyesno(
            "自動起動棚卸し",
            f"「{entry.name}」を無効化しますか？\nバックアップから復元できます。",
            parent=self,
        ):
            return
        try:
            result = windows_ops.disable_autostart(entry)
        except (WindowsOnlyError, OSError) as error:
            result = str(error)
        messagebox.showinfo("自動起動棚卸し", result, parent=self)
        self._refresh_autostart()

    # 💡 バックアップから復元する
    def _restore_autostart(self) -> None:
        try:
            result = windows_ops.restore_autostart()
        except (WindowsOnlyError, OSError) as error:
            result = str(error)
        messagebox.showinfo("自動起動棚卸し", result, parent=self)
        self._refresh_autostart()

    # 📌 既定アプリプロファイルのタブ
    def _build_profile_tab(self, notebook: ttk.Notebook) -> None:
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="プロファイル")
        ttk.Label(frame, text=profiles.DEFAULT_APP_NOTE, wraplength=700, justify="left").pack(
            anchor="w", padx=8, pady=8
        )
        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=4)
        ttk.Label(row, text="プロファイル:").pack(side="left")
        self._profile_name = ttk.Combobox(
            row, values=[p.name for p in self._profiles], state="readonly", width=16
        )
        self._profile_name.current(0)
        self._profile_name.pack(side="left", padx=4)
        ttk.Button(row, text="既定アプリ設定を開く", command=self._open_default_apps).pack(
            side="left", padx=4
        )
        row2 = ttk.Frame(frame)
        row2.pack(fill="x", padx=8, pady=4)
        ttk.Label(row2, text="ブラウザ実行ファイル:").pack(side="left")
        self._profile_browser = ttk.Entry(row2)
        self._profile_browser.pack(side="left", fill="x", expand=True, padx=4)
        row3 = ttk.Frame(frame)
        row3.pack(fill="x", padx=8, pady=4)
        ttk.Label(row3, text="拡張子:").pack(side="left")
        self._profile_ext = ttk.Entry(row3, width=10)
        self._profile_ext.insert(0, ".pdf")
        self._profile_ext.pack(side="left", padx=4)
        ttk.Label(row3, text="アプリ実行ファイル:").pack(side="left")
        self._profile_app = ttk.Entry(row3)
        self._profile_app.pack(side="left", fill="x", expand=True, padx=4)
        row4 = ttk.Frame(frame)
        row4.pack(fill="x", padx=8, pady=4)
        ttk.Label(row4, text="開く対象（ファイル/URL）:").pack(side="left")
        self._profile_target = ttk.Entry(row4)
        self._profile_target.pack(side="left", fill="x", expand=True, padx=4)
        row5 = ttk.Frame(frame)
        row5.pack(padx=8, pady=8)
        ttk.Button(row5, text="プロファイル保存", command=self._save_profiles).pack(
            side="left", padx=4
        )
        ttk.Button(row5, text="プロファイル読込", command=self._load_profiles).pack(
            side="left", padx=4
        )
        ttk.Button(row5, text="指定アプリで開く", command=self._open_with_profile).pack(
            side="left", padx=4
        )

    # 💡 現在の入力をプロファイルへ反映する
    def _current_profile(self) -> profiles.AppProfile:
        name = self._profile_name.get()
        for profile in self._profiles:
            if profile.name == name:
                profile.browser = self._profile_browser.get().strip()
                ext = profiles.normalize_extension(self._profile_ext.get().strip())
                app = self._profile_app.get().strip()
                if ext and app:
                    profile.associations[ext] = app
                return profile
        profile = profiles.AppProfile(name=name or "既定")
        self._profiles.append(profile)
        return profile

    # 💡 プロファイルを保存する
    def _save_profiles(self) -> None:
        self._current_profile()
        path = windows_ops.app_data_dir() / "profiles.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(profiles.profiles_to_json(self._profiles), encoding="utf-8")
        messagebox.showinfo("プロファイル", f"保存しました: {path}", parent=self)

    # 💡 プロファイルを読み込む
    def _load_profiles(self) -> None:
        path = windows_ops.app_data_dir() / "profiles.json"
        if not path.exists():
            messagebox.showinfo("プロファイル", "保存済みプロファイルがありません。", parent=self)
            return
        try:
            self._profiles = profiles.profiles_from_json(
                path.read_text(encoding="utf-8")
            )
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
            messagebox.showwarning("プロファイル", f"読み込めませんでした: {error}", parent=self)
            return
        self._profile_name.config(values=[p.name for p in self._profiles])
        if self._profiles:
            self._profile_name.current(0)
        messagebox.showinfo("プロファイル", "読み込みました。", parent=self)

    # 💡 プロファイルの指定アプリで対象を開く
    def _open_with_profile(self) -> None:
        profile = self._current_profile()
        target = self._profile_target.get().strip()
        command = profiles.build_open_command(profile, target)
        if command is None:
            messagebox.showinfo(
                "プロファイル",
                "この対象に対応するアプリがプロファイルに設定されていません。",
                parent=self,
            )
            return
        try:
            windows_ops.launch_command(command)
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("プロファイル", str(error), parent=self)

    # 💡 既定アプリ設定画面を開く
    def _open_default_apps(self) -> None:
        try:
            windows_ops.open_default_apps_settings()
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("プロファイル", str(error), parent=self)

    # 📌 オーバーレイのタブ
    def _build_overlay_tab(self, notebook: ttk.Notebook) -> None:
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="オーバーレイ")
        ttk.Label(
            frame,
            text="CapsLock/IMEの大表示、プレゼン用カーソル強調（円＋クリック波紋・クリック透過）、キー入力表示を切り替えます。",
            wraplength=700,
        ).pack(anchor="w", padx=8, pady=8)
        self._key_mask = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frame, text="キー入力をマスク表示する", variable=self._key_mask
        ).pack(anchor="w", padx=8, pady=4)
        ttk.Label(
            frame,
            text="キー入力表示はパスワード欄らしい入力欄を検出したら自動で ● に隠します（検出はベストエフォート）。",
            wraplength=700,
        ).pack(anchor="w", padx=8, pady=4)
        row = ttk.Frame(frame)
        row.pack(padx=8, pady=8)
        ttk.Button(row, text="CapsLock/IME表示 切替", command=self._toggle_caps).pack(
            side="left", padx=4
        )
        ttk.Button(row, text="カーソル強調 切替", command=self._toggle_cursor).pack(
            side="left", padx=4
        )
        ttk.Button(row, text="キー入力表示 切替", command=self._toggle_keys).pack(
            side="left", padx=4
        )

    # 💡 CapsLock/IMEオーバーレイを切り替える
    def _toggle_caps(self) -> None:
        if self._caps_overlay is not None:
            self._caps_overlay.destroy()
            self._caps_overlay = None
            return
        try:
            self._caps_overlay = CapsOverlay(self)
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("CapsLock/IME表示", str(error), parent=self)

    # 💡 カーソル強調オーバーレイを切り替える
    def _toggle_cursor(self) -> None:
        if self._cursor_overlay is not None:
            self._cursor_overlay.destroy()
            self._cursor_overlay = None
            return
        self._cursor_overlay = CursorOverlay(self)

    # 💡 キー入力表示オーバーレイを切り替える
    def _toggle_keys(self) -> None:
        if self._key_overlay is not None:
            self._key_overlay.close()
            self._key_overlay = None
            return
        try:
            self._key_overlay = KeyOverlay(self, mask_var=self._key_mask)
        except (WindowsOnlyError, OSError) as error:
            messagebox.showinfo("キー入力表示", str(error), parent=self)


# 📌 CapsLock/IME状態の大表示オーバーレイ
class CapsOverlay(tk.Toplevel):
    # 💡 右下に大きく表示し、定期更新する
    def __init__(self, master: tk.Misc) -> None:
        # 💡 非Windowsではここで安全に止まる
        windows_ops.caps_lock_on()
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self._label = tk.Label(
            self, text="", font=("", 28, "bold"), bg="#222222", fg="#ffffff", padx=18, pady=12
        )
        self._label.pack()
        self.update_idletasks()
        x = self.winfo_screenwidth() - self.winfo_width() - 24
        y = self.winfo_screenheight() - self.winfo_height() - 80
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self._poll()

    # 💡 状態を更新する
    def _poll(self) -> None:
        try:
            text = overlays.format_lock_state(
                windows_ops.caps_lock_on(), windows_ops.ime_on()
            )
        except (WindowsOnlyError, OSError):
            text = "取得できません"
        self._label.config(text=text)
        self.after(300, self._poll)


# 📌 プレゼン用カーソル強調オーバーレイ
class CursorOverlay(tk.Toplevel):
    # 💡 全画面・透過・クリック透過で円と波紋を描く
    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        width = self.winfo_screenwidth()
        height = self.winfo_screenheight()
        self.geometry(f"{width}x{height}+0+0")
        self.configure(bg="magenta")
        try:
            self.attributes("-transparentcolor", "magenta")
        except tk.TclError:
            pass
        self._canvas = tk.Canvas(self, bg="magenta", highlightthickness=0)
        self._canvas.pack(fill="both", expand=True)
        self._ripples: list[tuple[int, int, float]] = []
        self._was_down = False
        self.update_idletasks()
        if is_windows():
            try:
                windows_ops.make_click_through(self.winfo_id())
            except OSError:
                pass
        self._poll()

    # 💡 カーソル位置とクリックを追って描画する
    def _poll(self) -> None:
        x, y = self.winfo_pointerxy()
        now = time.monotonic()
        if is_windows():
            try:
                down = windows_ops.left_button_down()
            except OSError:
                down = False
            if down and not self._was_down:
                self._ripples.append((x, y, now))
            self._was_down = down
        self._canvas.delete("all")
        radius = 26
        self._canvas.create_oval(
            x - radius, y - radius, x + radius, y + radius, outline="#ffcc00", width=4
        )
        alive: list[tuple[int, int, float]] = []
        for ripple_x, ripple_y, started in self._ripples:
            style = overlays.ripple_style(int((now - started) * 1000))
            if style is None:
                continue
            alive.append((ripple_x, ripple_y, started))
            ripple_radius, _opacity = style
            self._canvas.create_oval(
                ripple_x - ripple_radius,
                ripple_y - ripple_radius,
                ripple_x + ripple_radius,
                ripple_y + ripple_radius,
                outline="#ff6600",
                width=3,
            )
        self._ripples = alive
        self.after(30, self._poll)


# 📌 キー入力表示オーバーレイ
class KeyOverlay(tk.Toplevel):
    # 💡 左下に直近のキーを表示する
    def __init__(self, master: tk.Misc, mask_var: tk.BooleanVar) -> None:
        self._queue: queue.Queue[tuple[int, bool]] = queue.Queue()
        self._hook = windows_ops.KeyboardHook(
            lambda vk, is_password: self._queue.put((vk, is_password))
        )
        # 💡 非Windowsではここで安全に止まる
        self._hook.start()
        super().__init__(master)
        self._mask_var = mask_var
        self._history: list[str] = []
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self._label = tk.Label(
            self, text="キー入力待ち…", font=("", 24, "bold"),
            bg="#222222", fg="#ffffff", padx=16, pady=10,
        )
        self._label.pack()
        self.geometry("+24+24")
        self._poll()

    # 💡 フックを止めて閉じる
    def close(self) -> None:
        self._hook.stop()
        self.destroy()

    # 💡 キューからキーを受け取って表示する
    def _poll(self) -> None:
        changed = False
        while True:
            try:
                vk_code, is_password = self._queue.get_nowait()
            except queue.Empty:
                break
            display = overlays.format_key_display(
                vk_code,
                is_password_field=is_password,
                mask_enabled=self._mask_var.get(),
            )
            self._history = overlays.push_key_history(self._history, display)
            changed = True
        if changed:
            self._label.config(text=" ".join(self._history))
        self.after(50, self._poll)


# 💡 GUIを起動する
def main() -> None:
    app = MihariApp()
    app.mainloop()


if __name__ == "__main__":
    main()
