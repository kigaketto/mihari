# 📌 既定アプリプロファイルのモデル
"""プロファイルごとにファイル/URLを指定アプリで開くためのロジック。

注意: Windowsの既定アプリ自体をプログラムから強制変更することは
OSの仕様上できないため、本機能は「指定アプリで開く」方式を取る。
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse


# 📌 プロファイル（拡張子→アプリ、URL→ブラウザ）
@dataclass
class AppProfile:
    name: str
    browser: str = ""
    associations: dict[str, str] = field(default_factory=dict)


# 📌 既定アプリ変更ができない旨と設定画面への導線
DEFAULT_APP_NOTE = (
    "Windowsの既定アプリは、プログラムから強制変更できません（OSの仕様）。\n"
    "既定そのものを変えたい場合は「既定アプリ設定を開く」から手動で変更してください。\n"
    "このプロファイル機能は、ファイルやURLを毎回指定アプリで開く代替手段です。"
)

# 📌 既定アプリ設定画面のURI
DEFAULT_APPS_SETTINGS_URI = "ms-settings:defaultapps"


# 💡 拡張子を正規化する（小文字・ドット付き。「.pdf」「pdf」「a.PDF」対応）
def normalize_extension(name_or_path: str) -> str:
    text = name_or_path.strip().lower()
    if not text:
        return ""
    if "/" not in text and "\\" not in text:
        if text.startswith(".") and text.count(".") == 1:
            return text
        if "." not in text:
            return f".{text}"
    return Path(text).suffix


# 💡 対象を開くコマンドを組み立てる（アプリ未設定なら None）
def build_open_command(profile: AppProfile, target: str) -> list[str] | None:
    scheme = urlparse(target).scheme.lower()
    if scheme in ("http", "https"):
        return [profile.browser, target] if profile.browser else None
    app = profile.associations.get(normalize_extension(target), "")
    return [app, target] if app else None


# 💡 プロファイル一覧をJSONへ変換する
def profiles_to_json(profiles: list[AppProfile]) -> str:
    data = [
        {"name": p.name, "browser": p.browser, "associations": dict(p.associations)}
        for p in profiles
    ]
    return json.dumps(data, ensure_ascii=False, indent=2)


# 💡 JSONからプロファイル一覧を読み込む
def profiles_from_json(text: str) -> list[AppProfile]:
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("プロファイル形式が不正です")
    profiles: list[AppProfile] = []
    for item in data:
        associations = {
            normalize_extension(str(k)): str(v)
            for k, v in dict(item.get("associations", {})).items()
        }
        profiles.append(
            AppProfile(
                name=str(item["name"]),
                browser=str(item.get("browser", "")),
                associations=associations,
            )
        )
    return profiles


# 💡 サンプルプロファイル（初回起動時の雛形）
def sample_profiles() -> list[AppProfile]:
    return [
        AppProfile(name="仕事", browser="", associations={".pdf": "", ".png": ""}),
        AppProfile(name="創作", browser="", associations={".png": "", ".psd": ""}),
    ]
