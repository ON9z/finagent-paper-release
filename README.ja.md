# FinAgent：中国金融市場のペーパートレーディング研究用プロトタイプ

[English](README.md) | [中文](README.zh.md) | 日本語

[![License: MIT + CC BY 4.0](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue)](#ライセンス)
[![Verify](https://github.com/ON9z/finagent-paper-release/actions/workflows/verify.yml/badge.svg)](https://github.com/ON9z/finagent-paper-release/actions/workflows/verify.yml)
![Release](https://img.shields.io/badge/release-v0.2.6-blue)
![Status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

ライフサイクル： 研究リリース v0.2.6（2027-01-01、日付は UTC+8）。状態：凍結済み（正誤表のみ）。著者： Jiadong Lin（林嘉栋）、独立研究者。ご指摘は GitHub issues へ。

v0.2.1 の注記： データベース修正（`src/data/storage/database.py` の `init_db` / `drop_db` / `backup_db`、および `get_data_dir()` 経由の既定 DB パス）は v0.2.1 で導入され、以降のパッチでも維持されています。以下に記載する `finagent db init` / `db status` / `db backup` コマンドは v0.2.1 以降で利用可能で、v0.2.0 タグには含まれていません。

> これは何か。 FinAgent は中国金融市場の分析とペーパートレーディング実験のための研究用プロトタイプです。A 株、投資信託、債券、指数、転換社債を対象に、相場データのパイプライン、テクニカル・レジーム分析、ファクター研究ループ、LLM オーケストレーション層、ベクトル記憶、2 口座のペーパートレーディング・シミュレーター、ローカルの Web ダッシュボードを備えています。取引するのは模擬口座だけで、証券会社への接続も自動の実売買発注経路もありません。人が証券会社の端末で入力した約定を記録する手入力の記録帳（`src/agent/live_track.py`）が別にあります。
>
> 何が面白いか。 より持ち出しやすい成果は 28 件の主張台帳（C01–C28）です。何を立証でき、何を立証できなかったか、範囲を限定して残した主張、測定系の交絡 2 件、撤回 1 件、未確認 2 件、を記録しています。記録は負の結果が中心です。

対象読者：ペーパートレーディング研究用プロトタイプの LLM エージェント・オーケストレーションと監査型の主張台帳に関心のある読者。実取引システムではなく、データと API キーを自前で用意しないと動く製品にはなりません。リポジトリサイズは展開後約 149 MB（8,907 ファイル、圧縮時約 57 MB）。

## 要点

- **何か。** FinAgent アプリケーションコードの除染済み公開版：`src/` 配下 351 本の Python ファイル、`tests/` 465 本の Python ファイル + 2 フィクスチャ、`evals/` の評価コード、`scripts/` 1,792 本の Python ファイル、`docs/` 6,104 ファイルの研究アーカイブ、集計結果。
- **何ではないか。** 実売買システムではなく、証券会社との接続もなく、投資助言でもなく、alpha や優越性も主張しません。研究用の模擬口座 2 つは読み取り専用ガードで発注を禁止されています（`FAST_TRACK_READ_ONLY = True`）。`replay_*` 口座はシミュレーション再生専用です。
- **台帳。** 裁定済み 28 件：保持 23 件（明示された範囲内。C28 は探索的と明記）、測定系の交絡 2 件（モデルではなく測定器側が結果を左右する。C01、C11）、撤回 1 件（C14）、未確認 2 件（Markdown 表では C02、C18）。代表例：C14 撤回（プログラム蒸留サンプル 158/164 件が学習銘柄コードを埋め込み）；C11 測定系の交絡（61 ファクター予備調査：弱い/未決 44、逆方向 6、測定不能 6、保留 5。台帳の「ハードゲート通過 0/61」は不引用）；C28 探索的（6 アームの銘柄選択比較で alpha は検出されず）。
- **除外したもの。** 相場データベース、分足、生成ファクター、凍結評価タスク、モデル重み、認証情報、旧 `.git` 履歴。これらがなければ、パイプライン全体・ダッシュボード・数値評価は再現できません。旧認証情報がローテーション済みかは検証できず、済んだとも主張しません。

まずここから： 5 分 → [主張台帳](#28-件の主張台帳c01c28) を読む。動かす → [クイックスタート](#クイックスタートと検証)。パッケージを監査 → `python -X utf8 verify.py`。

![FinAgent 主張台帳の状態概要](assets/overview.svg)

## リポジトリ概要

| 項目 | このリポジトリにあるもの |
|---|---|
| 言語 / 実行環境 | Python（パッケージメタデータは >=3.11 を要求。`verify.py` は標準ライブラリのみで 3.10+ で動作） |
| インターフェース | Typer CLI（`finagent ...`、8 コマンドグループ・28 コマンド）とローカル HTTP ダッシュボード（`python -m src.web_server`、既定ポート 8888） |
| ストレージ | SQLAlchemy（ORM モデル 28、具体的なリポジトリ 12 + `BaseRepository`）；SQLite に相場・分足・agent 記憶・リプレイを保存——DB は同梱しません |
| LLM 層 | 環境変数で設定する OpenAI 互換クライアント（コード上の主プロバイダは DeepSeek）。キーは一切含みません |
| 取引モード | ペーパートレーディングのみ。研究用模擬口座 2 つ（`main_paper`、`portfolio_2`）は読み取り専用ガードで発注禁止。`replay_*` はシミュレーション再生専用。カレンダー駆動の執行台帳はペーパーのワークフロー |
| エビデンス | `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`（C01–C28）、評価コード、集計結果 |
| パッケージ検査 | `python -X utf8 verify.py`（manifest ハッシュ・ファイル種別・認証情報・PII のみ。科学的な再実行はしない） |

## 28 件の主張台帳（C01–C28）

台帳（`docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`、2026-12-14）は各主張に欠陥コード（D1–D18、D24）、証拠レベル（E1–E3）、判定ステータスを付けています。Markdown 台帳は JSONL から `scripts/build_ledger_md.py` で生成し、状態の内訳は `scripts/count_ledger.py` が出力します：

| ステータス | 件数 | ID |
|---|---:|---|
| 保持（明示された範囲内） | 23 | C03–C10、C12、C13（項目ごとに限定）、C15–C17、C19–C27、C28（探索的） |
| 測定系の交絡（問題はモデルではなく測定器側にある） | 2 | C01、C11 |
| 撤回 | 1 | C14 |
| 未確認 | 2 | C02（Markdown 表。下記注記参照）、C18 |

代表的な裁定（台帳の記載どおり）：

- **C14 — 撤回（旧パイプライン）。** プログラム蒸留サンプル 158/164 件が学習銘柄コードを埋め込んでいた（G1 再確認 159/164：code 158、date 72、return_const 61）。欠陥 D11、D16。学習行で実行できることは「その行で正解が計算できる」ことを示すだけで、汎化は示しません。コードを埋め込んだプログラムでもこの検査は通ります。
- **C11 — 測定系の交絡、不引用。** 台帳には「ファクターのハードゲート通過 0/61、LLM 選股 ≈ ランダム」、欠陥 D14（自作ファクターライブラリ、ユーザーが否決）、レベル E2 と記録されています。土台の 61 ファクター調査は予備スクリーニングであって 10 ゲートの判定ではありません：弱い/未決 44、逆方向 6、測定不能 6、10 ゲートとブラインド holdout 待ちの候補 5 を報告しています（T=61、月次判断日 34、2024-01〜2026-11）。
- **C28 — 保持（探索的）。** 6 アームの銘柄選択比較（50 問）では alpha は検出されませんでした：base −0.907（49）、v8r −1.401（50）、p2f1 −0.789（49）、DeepSeek −0.816 CI [−2.71, 1.05]、i問財 +0.474 CI [−1.67, 2.47]、RankIC ≈ 0 で CI は 0 を含みます。数値は台帳の記載どおりで、台帳に単位の記載はありません。括弧内は n。欠陥 D13。台帳は n=10 日付・検出力不足と注記し、C28 を探索的へ格下げしています。
- **C02 — Markdown 表の作成後に再検証。** Markdown 行は「未確認（有意でない）」（v1 0.774 対 0.677）。JSONL の監査ブロックが b=5、c=2、p=0.4531 を補い、「已复测(F1)」（F1 で再検証済み）として F1 0.935 対 0.677、b=8、c=0、p=0.0078、n=31 を記録し、リスクカバレッジの後退（0.839 対 0.968）も注記しています。新しい記録は JSONL です。論文が参照する照合メモ `docs/ledger_reconciliation.md` は本リリースに含まれません。

Markdown 台帳は `scripts/build_ledger_md.py` が JSONL から生成します。`scripts/count_ledger.py` は正規化した件数（28 主張：保持 23、測定系交絡 2、撤回 1、未確認 2。D24 行は欠陥登録で主張に含めない）を出力します。C02 は公開状態表では未確認と数えます（JSONL の監査ブロックには F1 再検証の記録があります）。

## アーキテクチャ

```mermaid
flowchart TD
    DS[データ源:Sina、Baostock、Tencent、AKShare、iWenCai（i問財）、妙想、Mootdx など] --> ST[(SQLite ストレージ:market_data、minute_bars、agent_memory、replay)]
    ST --> AN[分析:レジーム、テクニカル、業種ローテーション、センチメント、追高フィルターなど]
    AN --> AG[エージェントとファクター:Orchestrator 7 段階、TradingDaemon、SignalEngine、Strategist、RiskManager、ファクターライブラリ/バックテスター]
    AG --> SIM[ペーパー模擬:PaperBroker、DualPortfolioManager、ExecutionLedger。FAST_TRACK_READ_ONLY ガード]
    SIM --> MEM[記憶・反省・学習・ブリーフィング]
    MEM --> IF[CLI + ローカル HTTP API / ダッシュボード]
```

判断ループ（`AgentOrchestrator.run_daily_cycle`）は `observe → analyze → think → decide → act → reflect → brief` の順に実行し、取引時間外は `act` を飛ばします。`TradingDaemon` が場中のスキャンを担当します。

## 中身

### データ層 `src/data/`（Python 62 本）
- `sources/`：Sina、Baostock、Tencent、AKShare、iWenCai（i問財）、妙想、Mootdx、iTick、TH Finance、ZZShare のクライアントとフォールバック用の `source_chain.py`。
- `market/`：株式、指数、投資信託、ETF スキャナー、龍虎榜、信用取引、北向資金、大口取引、ファンド保有、ストップ高プール、先物の日次/分足補助、公告など。
- `news/`：スクレイパー、jieba による NLP パイプライン、ルールベースのセンチメント、政策抽出。
- `storage/`：SQLAlchemy エンジン、ORM モデル 28、具体的なリポジトリ 12（+ `BaseRepository`）。
- データはリポジトリ外に置きます。`config/default.yaml` が `system.data_root` からパスを解決し（ここでは `<EXCLUDED_DATA_ROOT>` に伏せ字）、想定する DB は `market_data.db`、`minute_bars.db`、`agent_memory.db` です。リプレイ DB（`replay.db`）は `src/replay/replay_db.py` で別に設定します。

### 分析層 `src/analysis/`（Python 20 本）
市場レジーム検出、テクニカル指標と ATR ストップ、業種ローテーション、ファンダメンタル、市場の広がり、市場構造、センチメントと短期センチメント、スクリーニング、チャート計算、北向分析、追高フィルター、ストップ高ルール、恐慌極値、リターン帰属。

### エージェントとファクター研究 `src/agent/`（Python 141 本）
- **判断ループ**：`AgentOrchestrator.run_daily_cycle` が上記 7 段階を実行。`TradingDaemon` が場中スキャン。周辺に `SignalEngine`、`Strategist`、`RiskManager`、`paper_risk`、`risk_budget`、`goal_ledger`。
- **ファクタースタック**：`factor_library`、`factor_backtester`、`factor_researcher`、`factor_graveyard`、`factor_registry`、`factor_units`、`finance_pit_factors`。ファクター研究ラインは [factor-falsification リポジトリ](https://github.com/ON9z/factor-falsification-release) で別に公開しています。
- **記憶と学習**：`memory.py`（SQLite ベクトル記憶）、`reflector.py`、`learning_officer.py`、`memory_auditor.py`、`attribution.py`、`outcome_attribution.py`、`review_system`、`briefing.py`。
- **リプレイ**：`src/replay/`（Python 8 本）は独立した `replay.db` を使います。`replay_*` 口座はこのリプレイエンジン内だけ約定し、`FAST_TRACK_READ_ONLY` のガード対象外です。

### ペーパートレーディングと執行トラック `src/simulation/`（Python 16 本）、`src/agent/execution_pipeline.py`
- `PaperBroker`、`PaperPortfolio`、`DualPortfolioManager`、`constraints`、`fee_calculator`、`matching`、`metrics`、`backtester` が A 株のペーパールール（T+1、値幅制限、印紙税と手数料、スリッページ、ポジション制約）を実装します。手数料モデル：委託手数料 0.025%（最低 5 人民元）、印紙税は売り 0.05%、名義変更料 0.001%（2022-04-29 以降、上海・深圳両市場の 0/3/6 で始まる株式。ETF/ファンドは対象外）。
- 研究用の模擬口座 2 つ：
  - Hunter（`main_paper`、5 万人民元＝CNY 50,000）——場中の高速取引経路；
  - Validator（`portfolio_2`、50 万人民元＝CNY 500,000）——場後の分析経路。
- `FAST_TRACK_READ_ONLY = True` が `main_paper`/`portfolio_2` の発注を禁止します（発注はステータス `SKIPPED` で返ります）。
- 並行して、カレンダー駆動の執行トラックが `src/agent/execution_pipeline.py` と `src/simulation/execution_ledger.py` にあります。場前の新規公開リマインド、大引けの余剰資金の逆レポ（GC001/R-001）、場後決済、高配当低ボラのリバランス、恐慌時の逆張りリバランス、IPO 当選分の売却処理を行い、執行台帳（`exec_*` テーブル 8 枚）に書き込みます。決定的なルールで動き、証券会社接続でも実売買経路でもありません。
- `src/agent/live_track.py` は手入力の実約定記録帳（「Track B」、口座 `live_track`、約定は `exec_fills` に保存）です。人が証券会社の端末で発注し、実際の約定を記録して、ペーパーのコストモデルが捉えないスリッページや実費用と比べます。証券会社 SDK、自動発注 API、このトラックの実データは本リリースに含まれません。

### インターフェース
- CLI（Typer）：8 グループ・28 コマンド——`data`、`news`、`sim`、`analyze`、`agent`、`db`、`schedule`、`benchmark`。例：`finagent data fetch`、`finagent analyze regime`、`finagent agent briefing`、`finagent sim portfolio`、`finagent db status`、`finagent schedule run-daily`、`finagent benchmark run`。
- ローカルダッシュボード：`python -m src.web_server` が画面と `/api/` の JSON エンドポイント（dashboard、market、portfolio、trading_day、run_daily、memories、briefing、search、quote、scheduler、memory_audit、cashflow、compare、goals、pnl、trades、health など）を提供します。`docs/ARCHITECTURE.md` にプロセス構成（web server + 同一プロセス内の TradingDaemon + スケジューラ + ヘルスモニタ）が書かれています。既定では `127.0.0.1:8888` にのみバインドし認証はありません。`FINAGENT_WEB_HOST=0.0.0.0` を明示したときだけ全インターフェースに公開されます（信頼できるネットワーク内でのみ）。

### 評価・台帳・ドキュメント
- `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`：上述の 28 件の主張台帳。
- `research/` に小さな vibe-coding pilot があります（`research/vibe_coding/`：README、`eval_vibe.py`、`run_api_baseline.py`、`specs.jsonl`、フィクスチャ）。
- `evals/`（63 ファイル）：L0 の決定論的評価セット（`evals/README.md`、`evals/run.py`、`evals/tasks.jsonl`、32 タスク：tool_call 10、extract 8、classify 8、format 6）、MC4 exam v3/v4/v5 のコード、コントラクト・ルーラーとコントラクト形状評価、および生成スクリプト（61 ファクター予備調査スクリプトは `scripts/_mc4_factor_sweep.py`）。凍結リプレイフィクスチャ（`evals/replays/`）と A 株の価格・公告・銘柄対応を含む凍結タスクセットは除外されているため、`evals/README.md` の `--replay evals/replays/known_good.jsonl` の例は公開版では動きません。`--live` には自分の API キーが必要です。
- `docs/` は大きな研究アーカイブ（6,104 ファイル、大半 Markdown、サブディレクトリ 102・トップレベル 46）で、MC4、LLM ライフサイクル監査、ファクター研究、過去の futures-cup メモを含みます。統一された最新マニュアルではないので、`docs/ARCHITECTURE.md`（2026-09-26 時点のスナップショット）、`docs/mc4-conclusion-ledger-20261214.md`、`docs/mc4-definitions-v2-20261216.md`、`docs/llm-lifecycle-paper-20261029/`、`docs/PRE_RELEASE-SECURITY.md` から入ってください。古いメモには置き換え済みの主張が含まれます。
- `tests/` は Python ファイル 465 本（`test_*.py` 458、`conftest.py`、`__init__.py` 6）。`scripts/` は Python ファイル 1,792 本（元のトップレベルスクリプトを置いた `scripts/root_scripts/` を含む）。

## クイックスタートと検証

パッケージ整合性（このリポジトリ単体で動作。Python 3.10+、標準ライブラリのみ。CI は 3.12）：

```bash
python -X utf8 verify.py
```

期待される出力（実測）：

```json
{
  "ok": true,
  "package": "finagent",
  "files": 8907,
  "bytes": 148856855,
  "errors": [],
  "error_count": 0
}
```

検査する内容：manifest ハッシュ、禁止ファイル種別・パス、認証情報・PII パターン。アプリケーション・テスト・評価は実行しません。合格はパッケージが無傷であることを意味するだけで、科学的主張が再現されたことではありません。2027-01-01 の監査マシンでは 8,907 ファイルで約 59 秒かかりました（時間はマシン依存）。補助スクリプト `scripts/check_overview_svg.py` が台帳 JSONL から概要図の件数を再計算し、CI で実行されます。`docs/` のアーカイブノートには `C:/Users/<USER>` のようなプレースホルダのマシンパスが残る場合がありますが、実ユーザー名は含まれません。

アプリケーションを動かすには（Python >=3.11 と、ここに含まれないデータが必要）。目的に合わせてインストール方法を選んでください：

| 読者 | インストール | 得られるもの |
|---|---|---|
| 台帳とドキュメントだけ読む | 何もしない | インストール不要 |
| CLI を実行しスキーマを作る | `pip install -e .` | コア依存（typer、rich、pyyaml、python-dotenv、structlog、sqlalchemy、schedule） |
| 相場データを取得する / ダッシュボードを使う | `pip install -e ".[data]"` | akshare、pandas、numpy、jieba、httpx を追加 |
| LLM 層を使う | `pip install -e ".[llm]"` | openai、httpx、jinja2 を追加 |
| テスト / フル開発 | `pip install -e ".[dev,data,llm]"` | pytest と data・llm 追加依存 |

```bash
pip install -e .                  # 基本；追加依存は上の表を参照
cp .env.example .env              # 自分の API キーを入力。.env はコミットしない
# config/default.yaml の system.data_root を手元のデータディレクトリへ
finagent db init                  # <data_root>/database/market_data.db に空のスキーマ（28 テーブル）を作成
finagent data fetch               # 設定済みデータ源から相場データを取得（ネットワーク利用可の環境で）
finagent db status                # テーブル行数を表示。`finagent db backup` は <data_root>/backup.db を書き出す
finagent --help
python -m src.web_server          # ローカルダッシュボード http://localhost:8888
```

相場 DB、分足、リプレイフィクスチャ、モデルファイル、判定/LLM の認証情報は含まれていません。これらがなければパイプライン全体、Web ダッシュボード、数値評価は再現できません。証券会社への接続はありません。

相場データも API キーもない状態でのスモークテスト：`python scripts/demo_coldstart.py` は `FINAGENT_DATA_DIR`（または `--data-dir`）の下に 28 テーブルの空スキーマと少数の合成行を作成し、ダッシュボード起動コマンドを表示します。期待される出力：`demo database: ... (28 tables, synthetic rows in stock_daily)` に続いて `start the dashboard: python -m src.web_server`。行は合成データで、ストレージ層が起動することの確認用であり、相場データではありません。

`finagent schedule run-daily` は気軽に実行しないでください。自動スケジューリングは廃止済みですが、この手動入口はコードに残っており、パイプライン全体を再実行するため `web_server` のプロセス内スケジューラと重複する可能性があります（コマンドの docstring と台帳 A65 を参照）。

メンテナンス：ファイルを変更したら必ず `MANIFEST.json` を再計算し、上記の `verify.py` の期待出力を更新してください。そうしないと CI の `verify.py` が失敗します（`scripts/` とリリース手順を参照）。

データベースとメモリのベクトルストア。 `finagent db init` が `<system.data_root>/database/market_data.db` に空のスキーマ（28 テーブル）を作り、`finagent data fetch` などがデータ源から埋めます。`agent_memory.db` は `src/agent/memory.py` が初回利用時に作成 — SQLite ベースのベクトル記憶で、埋め込みは `sentence-transformers` の `paraphrase-multilingual-MiniLM-L12-v2`（384 次元）。sentence-transformers が無い場合は決定的な 384 次元ハッシュベクトル（`_simple_embed`）に退避します。ベクトルは `.npy` BLOB として保存されます。`minute_bars.db` と `replay.db` もローカル実行時の DB です（4 つとも同梱されていません）。

### コールドスタートのチェックリスト

`pip install -e .` の直後、データも API キーもない状態でできること：
- 28 件の主張台帳とこの README を読む（インストール不要）；
- `finagent db init` が 28 テーブルの空スキーマを作る。`finagent db status` は空テーブルを表示；
- `finagent --help` が 8 コマンドグループ・28 コマンドを一覧する。

自前で用意が必要なもの（同梱されません）：
- `DEEPSEEK_API_KEY` を書いた `.env`（LLM 機能）；
- 相場データ：`finagent data fetch`、または `config/default.yaml` の `system.data_root` を既存 DB に向ける；
- ダッシュボードは空 DB でも起動しますが、ページはデータ取得まで空です。`evals/` のリプレイは自前のフィクスチャか `--live` が必要です。

## 除外したもの・セキュリティ

- **相場データ**：A 株・先物の DB 全部、分足、生成ファクター、キャッシュ、凍結評価タスク、銘柄別ダンプ、イベントリターン CSV、ファクター生系列。
- **認証情報と履歴**：`.env*`（プレースホルダの `.env.example` のみ）、beta API キー/招待ファイル、`*.secret`、旧 `.git` 履歴。`docs/PRE_RELEASE-SECURITY.md` に旧 git 履歴が API キーを含んでいたと記録されていますが、本リポジトリはその履歴のないクリーンなツリーです。旧認証情報がローテーションされたかはここでは検証できず、失効したとも主張しません。
- **個人・実行時データ**：ログ、セッション記録、履歴書、ローカルパス、ホスト名、メール、プラットフォーム ID、GitHub ハンドルは除外または伏せ字。`verify.py` が報告するのは manifest/形式/認証情報/PII の検査だけです。
- **第三者コンテンツ**：モデル重みや第三者の論文・リポジトリは再配布しません。
- **運用上の注意**：ローカルダッシュボードは既定で `127.0.0.1:8888` にのみバインドし、認証がなく、日次実行を起動できるエンドポイントも含みます。`FINAGENT_WEB_HOST=0.0.0.0` を設定すると全インターフェースに公開されます。信頼できるネットワーク内でのみ使ってください。

## 範囲と限界

- FinAgent は模擬口座だけを使う研究用プロトタイプです。実売買システムでも、証券会社接続でも、自動の実売買発注経路でもなく、ここにあるものは投資助言ではありません。
- **alpha は主張しません。** C28 は探索的（alpha は検出されず、CI は 0 を含む）。C11 は測定系の交絡で不引用。「検出されない」は存在しないことの証明ではありません。
- **教師や製品に対する優越性は主張しません。** C03 は n=40 の記述的比較、C27 は「勝利なし・ライン閉鎖」であり、失敗の証明とは書きません。
- **汎用的な金融能力は主張しません。** 各面のスコアはプロトコル・プロンプト・スキーマに依存し、単一の総合スコアはありません。
- **台帳は完全な監査ではありません。** 正式裁定 28 件に対し、候補カードの監査ユニバースは 4,373 枚です（2026-12-14 監査時点の台帳登録は 26 件、C27/C28 は後から追加）。台帳に入っていない文書は歴史的メモであり、結果ではありません。
- **元のマシン以外では再現できません**。数値の再現には除外したデータと外部のモデル/API アクセスが必要です。
- コードは MIT、文書は CC BY 4.0。

## 用語集

| 用語 | 意味 |
|---|---|
| CI | 台帳に記録された信頼区間。「CI includes 0」は区間が 0 をまたぐことを意味します |
| CLEL | 結論台帳（2026-12-14）：欠陥コード・証拠レベル・ステータス付きの裁定済み 28 件 C01–C28 |
| program-distillation（プログラム蒸留） | 教師モデルの出力から得たプログラム/手順でモデルを訓練すること（C14 は v9 プログラム蒸留コーパス） |
| face scores（四面スコア） | `scripts/_mc4_v8_eval.py` の 4 つの評価セットのスコア：A = 30 問多演算子セット（code 出力スキーマ）、B = dev40、C = OOD200、D = 複合クリーン 2 族 50。プロトコル・プロンプト・スキーマに依存 |
| `D1`–`D18`、`D24` | 台帳の欠陥登録コード（各 ID は 1 つの測定/設計上の欠陥に対応。`docs/mc4-conclusion-ledger-20261214.md` 参照） |
| `E1`–`E3` | 台帳の「証拠レベル」コード（台帳の規則ではレベル ≥ E3 のみ保留可） |
| RankIC | ランク情報係数（ファクタースコアと先渡リターンの順位相関）。C28 の銘柄選択比較で使用 |

## よくある質問

<details>
<summary><b>実売買のボットですか？</b></summary>

いいえ。証券会社 SDK も発注 API もありません。`FAST_TRACK_READ_ONLY = True` により `main_paper` と `portfolio_2` の発注は `SKIPPED` を返します。`src/agent/live_track.py` は人が手入力した約定を記録するだけです。
</details>

<details>
<summary><b>儲かりますか？alpha はありますか？</b></summary>

alpha は主張しません。C28（6 アームの銘柄選択）は alpha が検出されず CI が 0 を含むと報告し、C11（61 ファクター予備調査）は測定系の交絡で不引用です。「検出されない」は能力が存在しないことの証明ではありません。
</details>

<details>
<summary><b>台帳とは何で、なぜ 28 件なのですか？</b></summary>

CLEL（2026-12-14）：正式に裁定された主張だけに ID が付きます。各主張に欠陥コード（D1–D18、D24）、証拠レベル（E1–E3）、ステータス（保持・測定系交絡・撤回・未確認）があります。ルール：ID がなければ台帳に載らない。
</details>

<details>
<summary><b>C14 はなぜ撤回されたのですか？</b></summary>

プログラム蒸留サンプル 158/164 件が学習銘柄コードを埋め込んでいました（G1 再確認 159/164）。学習行で通ることは、その行で正解を計算できることの証明で、汎化の証明ではありません。
</details>

<details>
<summary><b>C11 は何を記録していますか？</b></summary>

「ファクターのハードゲート通過 0/61、LLM 選股 ≈ ランダム」で、測定系の交絡（D14）として不引用です。土台の 61 ファクター調査は予備スクリーニングで、弱い/未決 44、逆方向 6、測定不能 6、10 ゲートとブラインド holdout 待ちの候補 5 です。
</details>

<details>
<summary><b>Markdown 表と JSONL が一部の主張で食い違うのはなぜ？</b></summary>

Markdown 台帳は JSONL から `scripts/build_ledger_md.py` で生成し、`scripts/count_ledger.py` が正規化件数を出力します。C02 は公開状態表では「未確認（有意でない）」のままですが、JSONL の監査ブロックは F1 の再検証（0.935 対 0.677、b=8、c=0、p=0.0078、n=31）とリスクカバレッジ 0.839 対 0.968 の限定を記録しています。
</details>

<details>
<summary><b>数値を再現できますか？</b></summary>

このリポジトリだけではできません。相場データ、凍結タスクセット、リプレイフィクスチャ、モデル重み、認証情報は除外されています。ここにあるのはコードと集計結果で、すぐ動くのは `verify.py` だけです。
</details>

<details>
<summary><b>自分のデータで動かせますか？</b></summary>

はい（Python >=3.11）：`pip install -e ".[dev]"` の後、`.env.example` を `.env` にコピーし、`config/default.yaml` の `system.data_root` を自分のデータディレクトリに向けます。パイプラインとダッシュボードには自分の DB が必要で、ユニットテストには dev 依存が必要です。
</details>

<details>
<summary><b>API キーの件はどうなっていますか？</b></summary>

旧 git 履歴にキーが含まれていました（`docs/PRE_RELEASE-SECURITY.md`）。本リリースはその履歴のないクリーンなツリーで、認証情報も含みません。ローテーションの有無は検証できず、主張もしません。リリース所有者は旧キーをローテーションすべきです。
</details>

<details>
<summary><b>2 つの模擬口座は何ですか？</b></summary>

Hunter（`main_paper`、5 万人民元＝CNY 50,000）が場中の高速取引経路、Validator（`portfolio_2`、50 万人民元＝CNY 500,000）が場後の分析経路です。どちらもペーパー口座で、`FAST_TRACK_READ_ONLY` により発注を禁止されています。別にカレンダー駆動の執行台帳がありますが、ペーパーのワークフローであり証券会社接続ではありません。
</details>

## 引用

```bibtex
@software{lin_finagent_2026,
  author  = {Lin, Jiadong},
  title   = {FinAgent: A Paper-Trading Research Prototype for Chinese Financial Markets},
  year    = {2026},
  version = {0.2.6},
  url     = {https://github.com/ON9z/finagent-paper-release},
  note    = {Paper-trading research prototype; C01-C28 claims ledger; no alpha claim}
}
```

論文タイトルは *FinAgent: A Paper-Trading Prototype for Chinese Financial Markets and What Its Claims Ledger Could Establish*（著者 Jiadong Lin、林嘉栋）。arXiv 投稿は保留中（endorser が必要）で、arXiv 番号はまだありません。機械可読な引用メタデータは `CITATION.cff` にあります。

## ライセンス

コードは MIT License（`LICENSE`）、文書は CC BY 4.0（`LICENSE-CC-BY-4.0`）です。適用範囲・除外物・免責事項は `LICENSING.md` を参照。GitHub はルートの `LICENSE` を MIT として認識します。

## 関連リリース

この 4 つのリポジトリは 1 つの研究プログラムからの独立したリリースです。数値はリポジトリ間で合算しません。

| リポジトリ | 内容 | 領域 |
|---|---|---|
| FinAgent（本リポジトリ） | 中国金融市場のペーパートレーディング研究用プロトタイプ + 28 件の主張台帳 | LLM エージェントと評価ガバナンス |
| [RAG 評価](https://github.com/ON9z/rag-evaluation-release) | 検索カバレッジは回答の正しさではない：小規模 RAG 評価 | LLM 評価と測定 |
| [Factor Falsification](https://github.com/ON9z/factor-falsification-release) | A 株ファクター 42 事前指定セルの 10 ゲート検証：生存 0 | ファクター研究 |
| [PandaAI Mining](https://github.com/ON9z/pandaai-mining-release) | PandaAI ファクター探索：5 ファクターのプール、alpha は主張しない | ファクター研究 |

`-release` はこの研究プログラムの除染済み・バージョン付き公開リリースを表します。Factor Falsification の 2026-09-05 の旧スナップショットは[旧スナップショットリポジトリ](https://github.com/ON9z/factor-falsification-legacy)にアーカイブ済みで、`-release` リポジトリに置き換えられています。同著者の別プロジェクト：[agent-lessons](https://github.com/ON9z/hoh-lun-ong-gow) —— 長期的な AI エージェント協働の失敗モードとエンジニアリングガイドライン（アクティブ）。
