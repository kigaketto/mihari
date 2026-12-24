# 📌 自動起動棚卸しのモデルとバックアップ
"""Runキーとスタートアップフォルダの項目を、復元可能な形で無効化するためのロジック。"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path


# 📌 自動起動項目（source は registry / startup_folder）
@dataclass(frozen=True)
class AutostartEntry:
    name: str
    command: str
    source: str
    location: str


# 💡 バックアップをJSON文字列へ変換する
def entries_to_backup_json(entries: list[AutostartEntry]) -> str:
    return json.dumps([asdict(e) for e in entries], ensure_ascii=False, indent=2)


# 💡 バックアップJSONから項目一覧を復元する
def entries_from_backup_json(text: str) -> list[AutostartEntry]:
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("バックアップ形式が不正です")
    entries: list[AutostartEntry] = []
    for item in data:
        entries.append(
            AutostartEntry(
                name=str(item["name"]),
                command=str(item["command"]),
                source=str(item["source"]),
                location=str(item["location"]),
            )
        )
    return entries


# 💡 バックアップファイルを書き、同じ内容を読み戻して検証する
def write_backup(path: Path, entries: list[AutostartEntry]) -> list[AutostartEntry]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(entries_to_backup_json(entries), encoding="utf-8")
    return entries_from_backup_json(path.read_text(encoding="utf-8"))


# 💡 無効化してよい項目かどうか（システム系は触らない）
def is_safe_to_disable(entry: AutostartEntry) -> bool:
    protected = ("securityhealth", "windowsdefender", "ctfmon")
    return entry.name.strip().lower() not in protected
