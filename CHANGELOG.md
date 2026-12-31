# 変更履歴

## [Unreleased]

- ドキュメントを日本語正本へ統一した: `CONTRIBUTING.md` は日本語版を正本ファイル名、英語版を `.en.md` とし、言語切替・参照リンクを更新した（旧 `.ja.md` は廃止）

- READMEを日本語正本へ統一した（日本語: `README.md`、英語: `README.en.md`）。

- 依存関係の安定化として、実行時依存なしのまま任意・ビルド依存を固定（pycaw 20260927・PyInstaller 6.22.3・setuptools 84.2.1）し、推移的依存を含む`requirements.lock.txt`と一致検査（`scripts/check_dependencies.py`）を追加した。CI・Releaseの導入はロック経由へ変え、`pip-audit`によるロック監査を追加した。Dependabotは週次・minor/patchグループ化（majorは個別）へそろえ、更新・戻し手順をCONTRIBUTINGへ明記した。

- イシュー・プルリクエスト運用を全リポジトリ共通の形へ統一した（小さい話題ごとにイシューを一つ作成し、節目ごとにメモコメントを残す。イシューテンプレート3種、PRテンプレート、ラベル体系、CONTRIBUTINGの明記）。

- READMEを英日二本立てにした（README.md / README.ja.md）。

- CIに最小権限・同時実行制御（キャンセルはPRのみ）・タイムアウト、テスト0件素通り防止、秘密情報とブランド表記の混入スキャン（検出値はログへ出さない）、Dependabot（週次）を追加。
- Releaseはタグ形式とタグrefへの限定、チェックアウト先とタグの一致、版表記の追随とCHANGELOG節の事前確認、成果物欠落時の失敗、既存Releaseの上書き禁止、同時実行制御とタイムアウトを追加。
- Python 3.12／3.14とWindows／Ubuntuの組み合わせで検証し、GUI含む全ファイルの構文確認を追加。任意依存（pycaw・PyInstaller）をpyproject.tomlのoptional-dependenciesへ明記し、PyInstallerの版範囲を固定。

## v0.1.0

- きがけっと みはり（Kigaketto Mihari）初版。
- 画面共有セーフモード（状態ファイルによる確実な復元、通知停止の案内）。
- コピペ事故番人（クリップボード監視、マスク警告、値を記録しない設計）。
- PC犯人探し（ポート使用者、スリープ妨害、ファイルロック、USB案内）。
- ウィンドウ最前面ピンと透明度変更。
- アプリ別音量（pycawがあれば対応、無ければ全体音量代替＋案内）。
- 自動起動棚卸し（バックアップ付き無効化と復元）。
- 既定アプリプロファイル（指定アプリで開く方式＋設定画面への導線）。
- CapsLock／IME大表示、カーソル強調、キー入力表示の各オーバーレイ。
- Python 3.12 標準ライブラリのみ。ロジックテスト同梱。
