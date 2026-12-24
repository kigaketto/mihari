# 📌 Windows専用処理
"""ctypes / winreg / PowerShell相当コマンドによるWindows操作。

非Windowsでは require_windows が日本語メッセージ付き例外を出し、
GUI側で表示して安全に止まる。Windows実機での動作は未確認。
"""

import ctypes
import os
import shutil
import subprocess
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable

from .logic import pc_detective, safe_mode
from .logic.autostart import AutostartEntry, entries_from_backup_json, write_backup
from .logic.platform_guard import is_windows, require_windows
from .logic.window_logic import WindowInfo, filter_windows, opacity_percent_to_alpha


# 💡 アプリの状態保存フォルダ
def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "kigaketto-mihari"


# 📌 セーフモード状態ファイルの場所
def safe_mode_state_path() -> Path:
    return app_data_dir() / "safe_mode_state.json"


# 💡 デスクトップ表示を更新する
def _refresh_desktop() -> None:
    require_windows("画面共有セーフモード")
    shell32 = ctypes.windll.shell32  # type: ignore[attr-defined]
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    # 💡 SHCNE_ASSOCCHANGED でシェルへ変更を通知する
    shell32.SHChangeNotify(0x08000000, 0, None, None)
    # 💡 WM_SETTINGCHANGE を全ウィンドウへ送る
    user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "TraySettings", 0x0002, 1000, None)


# 📌 HideIcons のレジストリキー
_HIDE_ICONS_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"


# 💡 現在の HideIcons 値を読む（無ければ None）
def _read_hide_icons() -> int | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _HIDE_ICONS_KEY) as key:
            value, _ = winreg.QueryValueEx(key, "HideIcons")
            return int(value)
    except FileNotFoundError:
        return None


# 💡 HideIcons 値を書く（None なら削除）
def _write_hide_icons(value: int | None) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _HIDE_ICONS_KEY) as key:
        if value is None:
            try:
                winreg.DeleteValue(key, "HideIcons")
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(key, "HideIcons", 0, winreg.REG_DWORD, value)


# 💡 セーフモードを有効化する（開始前の状態を先に保存する）
def safe_mode_enable() -> str:
    require_windows("画面共有セーフモード")
    state_path = safe_mode_state_path()
    if safe_mode.load_state(state_path) is not None:
        return "すでにセーフモード中です（状態ファイルが残っています）。"
    state = safe_mode.SafeModeState(
        previous_hide_icons=_read_hide_icons(),
        started_at=datetime.now().isoformat(timespec="seconds"),
    )
    safe_mode.save_state(state_path, state)
    _write_hide_icons(safe_mode.enable_value())
    _refresh_desktop()
    return "デスクトップアイコンを隠しました。\n\n" + safe_mode.NOTIFICATION_GUIDANCE


# 💡 セーフモードを解除し、状態ファイルどおりに復元する
def safe_mode_disable() -> str:
    require_windows("画面共有セーフモード")
    state_path = safe_mode_state_path()
    state = safe_mode.load_state(state_path)
    if state is None:
        return "セーフモードの状態ファイルが無いため、変更しませんでした。"
    _write_hide_icons(safe_mode.restore_value(state))
    _refresh_desktop()
    state_path.unlink(missing_ok=True)
    return "デスクトップアイコン表示を元に戻しました。"


# 💡 外部コマンドを実行して出力を文字列で返す
def run_command(args: list[str]) -> str:
    require_windows("PC犯人探し")
    completed = subprocess.run(args, capture_output=True, timeout=30, check=False)
    for encoding in ("cp932", "utf-8"):
        try:
            return completed.stdout.decode(encoding)
        except UnicodeDecodeError:
            continue
    return completed.stdout.decode("utf-8", errors="replace")


# 💡 ポートを使っているプロセスを調べる
def investigate_port(port: int) -> str:
    entries = pc_detective.find_by_port(
        pc_detective.parse_netstat(run_command(["netstat", "-ano"])), port
    )
    if not entries:
        return f"ポート {port} を使っているプロセスは見つかりませんでした。"
    processes = pc_detective.parse_tasklist_csv(
        run_command(["tasklist", "/fo", "csv", "/nh"])
    )
    lines = [f"ポート {port} の使用者:"]
    for entry in entries:
        name = pc_detective.process_name_for_pid(processes, entry.pid)
        lines.append(
            f"・{entry.protocol} {entry.local_address} 状態={entry.state or '-'} "
            f"PID={entry.pid} プロセス={name}"
        )
    return "\n".join(lines)


# 💡 スリープ妨害を調べる（powercfg /requests）
def investigate_sleep_blockers() -> str:
    sections = pc_detective.parse_powercfg_requests(run_command(["powercfg", "/requests"]))
    if not pc_detective.has_sleep_blocker(sections):
        return "スリープを妨害している要求は見つかりませんでした。"
    lines = ["スリープ妨害の可能性がある要求:"]
    for section, items in sections.items():
        for item in items:
            lines.append(f"・[{section}] {item}")
    return "\n".join(lines)


# 💡 ファイルがロックされているか試す（開いてすぐ閉じるだけ）
def check_file_locked(path_text: str) -> str:
    path = Path(path_text)
    if not path.exists():
        return "ファイルが存在しません。"
    if path.is_dir():
        return "フォルダです。中のファイルを指定してください。"
    try:
        with path.open("r+b"):
            pass
    except PermissionError:
        return "開けませんでした。他のアプリが使用中（ロック中）の可能性があります。"
    except OSError as error:
        return f"確認できませんでした: {error}"
    return "開けました。少なくとも書き込みロックはされていないようです。"


# 💡 表示中のウィンドウを列挙する
def list_windows(own_title: str = "") -> list[WindowInfo]:
    require_windows("ウィンドウ最前面ピン")
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    found: list[WindowInfo] = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)  # type: ignore[attr-defined]

    # 💡 EnumWindows のコールバック
    def _callback(handle: int, _lparam: int) -> bool:
        if user32.IsWindowVisible(handle):
            length = user32.GetWindowTextLengthW(handle)
            if length > 0:
                buffer = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(handle, buffer, length + 1)
                found.append(WindowInfo(handle=int(handle), title=buffer.value))
        return True

    user32.EnumWindows(callback_type(_callback), 0)
    return filter_windows(found, own_title=own_title)


# 💡 ウィンドウを最前面化／解除する
def set_topmost(handle: int, enabled: bool) -> None:
    require_windows("ウィンドウ最前面ピン")
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    insert_after = -1 if enabled else -2
    # 💡 SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
    user32.SetWindowPos(handle, insert_after, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)


# 💡 ウィンドウの不透明度パーセントを設定する
def set_opacity(handle: int, percent: int) -> None:
    require_windows("ウィンドウ最前面ピン")
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    gwl_exstyle = -20
    ws_ex_layered = 0x00080000
    style = user32.GetWindowLongW(handle, gwl_exstyle)
    user32.SetWindowLongW(handle, gwl_exstyle, style | ws_ex_layered)
    # 💡 LWA_ALPHA でアルファ値を適用する
    user32.SetLayeredWindowAttributes(handle, 0, opacity_percent_to_alpha(percent), 0x2)


# 📌 自動起動のレジストリ場所
_RUN_KEYS = [
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ("HKLM", r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"),
]


# 💡 自動起動項目を列挙する
def list_autostart() -> list[AutostartEntry]:
    require_windows("自動起動棚卸し")
    import winreg

    entries: list[AutostartEntry] = []
    roots = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
    for root_name, subkey in _RUN_KEYS:
        try:
            with winreg.OpenKey(roots[root_name], subkey) as key:
                index = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, index)
                    except OSError:
                        break
                    entries.append(
                        AutostartEntry(
                            name=name,
                            command=str(value),
                            source="registry",
                            location=f"{root_name}\\{subkey}",
                        )
                    )
                    index += 1
        except FileNotFoundError:
            continue
    for folder in _startup_folders():
        if folder.exists():
            for item in sorted(folder.iterdir()):
                if item.is_file() and item.name.lower() != "desktop.ini":
                    entries.append(
                        AutostartEntry(
                            name=item.name,
                            command=str(item),
                            source="startup_folder",
                            location=str(folder),
                        )
                    )
    return entries


# 💡 スタートアップフォルダの場所
def _startup_folders() -> list[Path]:
    appdata = os.environ.get("APPDATA", "")
    programdata = os.environ.get("ProgramData", "")
    folders = []
    if appdata:
        folders.append(
            Path(appdata) / "Microsoft/Windows/Start Menu/Programs/Startup"
        )
    if programdata:
        folders.append(
            Path(programdata) / "Microsoft/Windows/Start Menu/Programs/StartUp"
        )
    return folders


# 📌 自動起動バックアップファイルの場所
def autostart_backup_path() -> Path:
    return app_data_dir() / "autostart_backup.json"


# 💡 自動起動項目を無効化する（先にバックアップへ追記してから消す）
def disable_autostart(entry: AutostartEntry) -> str:
    require_windows("自動起動棚卸し")
    backup_path = autostart_backup_path()
    existing: list[AutostartEntry] = []
    if backup_path.exists():
        existing = entries_from_backup_json(backup_path.read_text(encoding="utf-8"))
    write_backup(backup_path, existing + [entry])
    if entry.source == "registry":
        import winreg

        root_name, _, subkey = entry.location.partition("\\")
        roots = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
        with winreg.OpenKey(roots[root_name], subkey, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, entry.name)
    else:
        disabled_dir = app_data_dir() / "disabled_startup"
        disabled_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(entry.command, disabled_dir / Path(entry.command).name)
    return f"「{entry.name}」を無効化しました。バックアップから復元できます。"


# 💡 バックアップから自動起動項目をすべて復元する
def restore_autostart() -> str:
    require_windows("自動起動棚卸し")
    backup_path = autostart_backup_path()
    if not backup_path.exists():
        return "バックアップがありません。"
    entries = entries_from_backup_json(backup_path.read_text(encoding="utf-8"))
    restored = 0
    for entry in entries:
        if entry.source == "registry":
            import winreg

            root_name, _, subkey = entry.location.partition("\\")
            roots = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
            with winreg.CreateKey(roots[root_name], subkey) as key:
                winreg.SetValueEx(key, entry.name, 0, winreg.REG_SZ, entry.command)
            restored += 1
        else:
            moved = app_data_dir() / "disabled_startup" / Path(entry.command).name
            if moved.exists():
                shutil.move(str(moved), entry.command)
                restored += 1
    backup_path.unlink(missing_ok=True)
    return f"{restored} 件を復元しました。"


# 💡 既定アプリ設定画面を開く
def open_default_apps_settings() -> None:
    require_windows("既定アプリプロファイル")
    os.startfile("ms-settings:defaultapps")  # type: ignore[attr-defined]


# 💡 コマンドでファイル/URLを開く
def launch_command(command: list[str]) -> None:
    require_windows("既定アプリプロファイル")
    subprocess.Popen(command)


# 💡 CapsLockがオンかどうか
def caps_lock_on() -> bool:
    require_windows("CapsLock/IME表示")
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    return bool(user32.GetKeyState(0x14) & 0x0001)


# 💡 IMEがオンかどうか（取得できなければ None）
def ime_on() -> bool | None:
    require_windows("CapsLock/IME表示")
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        imm32 = ctypes.windll.imm32  # type: ignore[attr-defined]
        handle = user32.GetForegroundWindow()
        context = imm32.ImmGetContext(handle)
        if not context:
            return None
        try:
            return bool(imm32.ImmGetOpenStatus(context))
        finally:
            imm32.ImmReleaseContext(handle, context)
    except Exception:
        return None


# 💡 全体音量キーを送る
def send_volume_key(vk_code: int) -> None:
    require_windows("アプリ別音量")
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    user32.keybd_event(vk_code, 0, 0, 0)
    user32.keybd_event(vk_code, 0, 0x0002, 0)


# 💡 マウス左ボタンが押されているか
def left_button_down() -> bool:
    require_windows("カーソル強調")
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    return bool(user32.GetAsyncKeyState(0x01) & 0x8000)


# 💡 tkinterウィンドウをクリック透過にする
def make_click_through(tk_handle: int) -> None:
    require_windows("カーソル強調")
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    gwl_exstyle = -20
    style = user32.GetWindowLongW(tk_handle, gwl_exstyle)
    # 💡 WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
    user32.SetWindowLongW(tk_handle, gwl_exstyle, style | 0x00080000 | 0x00000020 | 0x00000080)


# 💡 フォーカス中の入力欄がパスワード欄らしいか（ベストエフォート）
def focused_is_password_field() -> bool:
    if not is_windows():
        return False
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        handle = user32.GetForegroundWindow()
        thread_id = user32.GetWindowThreadProcessId(handle, None)

        # 📌 GUITHREADINFO構造体
        class GuiThreadInfo(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_uint),
                ("flags", ctypes.c_uint),
                ("hwndActive", ctypes.c_void_p),
                ("hwndFocus", ctypes.c_void_p),
                ("hwndCapture", ctypes.c_void_p),
                ("hwndMenuOwner", ctypes.c_void_p),
                ("hwndMoveSize", ctypes.c_void_p),
                ("hwndCaret", ctypes.c_void_p),
                ("rcCaret", ctypes.c_long * 4),
            ]

        info = GuiThreadInfo()
        info.cbSize = ctypes.sizeof(GuiThreadInfo)
        if not user32.GetGUIThreadInfo(thread_id, ctypes.byref(info)) or not info.hwndFocus:
            return False
        class_buffer = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(info.hwndFocus, class_buffer, 64)
        style = user32.GetWindowLongW(info.hwndFocus, -16)
        # 💡 Editクラスかつ ES_PASSWORD スタイルならパスワード欄とみなす
        return class_buffer.value == "Edit" and bool(style & 0x0020)
    except Exception:
        return False


# 📌 低レベルキーボードフック（キー入力表示用）
class KeyboardHook:
    # 💡 コールバックは (仮想キーコード, パスワード欄かどうか) を受け取る
    def __init__(self, callback: Callable[[int, bool], None]) -> None:
        self._callback = callback
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._hook_ref: object | None = None

    # 💡 フックを開始する
    def start(self) -> None:
        require_windows("キー入力表示")
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # 💡 フックを停止する
    def stop(self) -> None:
        if self._thread_id is not None and is_windows():
            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)
        self._thread = None
        self._thread_id = None

    # 💡 メッセージループ本体
    def _run(self) -> None:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        self._thread_id = int(kernel32.GetCurrentThreadId())
        hook_proc_type = ctypes.WINFUNCTYPE(  # type: ignore[attr-defined]
            ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_void_p
        )

        # 💡 キー押下時にコールバックへ渡す（WM_KEYDOWNのみ）
        def _proc(code: int, wparam: int, lparam: int) -> int:
            if code >= 0 and wparam == 0x0100:
                vk_code = ctypes.cast(lparam, ctypes.POINTER(ctypes.c_uint))[0]
                self._callback(int(vk_code), focused_is_password_field())
            return int(user32.CallNextHookEx(None, code, wparam, lparam))

        self._hook_ref = hook_proc_type(_proc)
        hook = user32.SetWindowsHookExW(13, self._hook_ref, None, 0)
        try:
            message = ctypes.create_string_buffer(48)
            while user32.GetMessageW(message, None, 0, 0) > 0:
                user32.TranslateMessage(message)
                user32.DispatchMessageW(message)
        finally:
            if hook:
                user32.UnhookWindowsHookEx(hook)


# 💡 pycawがある場合にアプリ別音量セッション名一覧を返す
def list_app_volumes() -> list[str]:
    require_windows("アプリ別音量")
    try:
        from pycaw.pycaw import AudioUtilities
    except ImportError as error:
        raise RuntimeError(
            "pycawが無いためアプリ別音量は使えません。全体音量の代替操作を使ってください。"
        ) from error
    names: list[str] = []
    for session in AudioUtilities.GetAllSessions():
        process = session.Process
        if process is not None:
            names.append(process.name())
    return sorted(set(names))


# 💡 pycawがある場合に指定アプリの音量パーセントを設定する
def set_app_volume(app_name: str, percent: int) -> None:
    require_windows("アプリ別音量")
    try:
        from pycaw.pycaw import AudioUtilities
    except ImportError as error:
        raise RuntimeError(
            "pycawが無いためアプリ別音量は使えません。全体音量の代替操作を使ってください。"
        ) from error
    for session in AudioUtilities.GetAllSessions():
        process = session.Process
        if process is not None and process.name() == app_name:
            session.SimpleAudioVolume.SetMasterVolume(percent / 100, None)
