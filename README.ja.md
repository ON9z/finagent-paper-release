# FinAgent：中国金融市場のペーパートレーディング研究試作

**English** | [中文](README.zh.md) | [日本語](README.ja.md)

![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue) ![verify](https://img.shields.io/badge/verify.py-passing-brightgreen) ![status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

FinAgent は中国の金融市場を分析し、ペーパートレーディングの実験を行う研究試作です。A 株、投資信託、債券、指数、転換社債を対象にしています。使うのは模擬口座だけで、証券会社には接続せず、実注文の経路もありません。このリポジトリは匿名化済みのアプリケーションコード、テスト、スクリプト、評価コード、文書アーカイブ、集計結果に加えて、28 件の主張を検証した記録を公開しています。

## 概要

| 項目 | このリポジトリの内容 |
|---|---|
| 言語・実行環境 | Python（`pyproject.toml` は >=3.11 を要求。`verify.py` は標準ライブラリのみで 3.10 以上） |
| 入口 | Typer CLI（`finagent ...`）とローカル HTTP ダッシュボード（`python -m src.web_server`、既定 `localhost:8888`） |
| ストレージ | SQLite：市場データ、分足、agent メモリ、replay。**データベースは含みません** |
| LLM 層 | 環境変数で設定する OpenAI 互換クライアント（コードでは DeepSeek が主）。**キーは含みません** |
| 取引モード | ペーパートレーディングのみ。研究用の模擬口座 2 つは読み取り専用ガードで発注を禁止。別にカレンダー駆動の執行台帳（紙面上のワークフロー）があります |
| 証拠 | `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`（C01–C28）、評価コード、集計結果 |
| パッケージ確認 | `python -X utf8 verify.py`（manifest、ファイル種別、認証情報、PII のみ。科学計算の再実行ではありません） |

## アーキテクチャ

```
データ源                     ストレージ                  分析                    意思決定・エージェント
Sina、Baostock、Tencent  ->  SQLite（市場、分足、   ->  regime、テクニカル、  ->  Orchestrator（7 段階）
AKShare、i問財、妙想、       agent メモリ、replay）    セクター、センチメント、   TradingDaemon（日中）
Mootdx など                   |                       追撃フィルター…            SignalEngine、Strategist、
        |                    SQLAlchemy モデル              |                    RiskManager、ファクター群
        v                                                   v                           |
  source_chain フォールバック                                                    模擬売買
                                                                                 PaperBroker / Portfolio
                                                                                 DualPortfolioManager
                                                                                 ExecutionLedger（カレンダー）
                                                                                        |
                                                                                        v
                                                                                 記憶・反省・学習
                                                                                 CLI + ローカル HTTP API
```

## 中身

### データ層 `src/data/`
- `sources/`：Sina、Baostock、Tencent、AKShare、i問財、妙想、Mootdx、iTick、TH Finance、ZZShare のクライアントと、`source_chain.py` のフォールバック。
- `market/`：株式、指数、投資信託、ETF スキャナー、龍虎榜、信用取引、北向資金、ブロック取引、ファンド保有、ストップ高プール、先物の日次・分足補助、開示情報。
- `news/`：スクレイパー、jieba による NLP パイプライン、ルールベースのセンチメント、政策抽出。
- `storage/`：SQLAlchemy エンジン、28 の ORM モデル、13 のリポジトリ。
- データはリポジトリ外にあります。`config/default.yaml` の `system.data_root` でパスを解決します（ここでは `<EXCLUDED_DATA_ROOT>` に伏せています）。想定 DB は `market_data.db`、`minute_bars.db`、`agent_memory.db`、`replay.db`。

### 分析層 `src/analysis/`
市場レジーム、テクニカル指標と ATR ストップ、セクターローテーション、ファンダメンタル、市場の広がり、市場構造、センチメントと短期センチメント、スクリーニング、チャート計算、北向分析、追撃フィルター、ストップ高ルール、パニック極値、リターン帰属。

### エージェントとファクター研究 `src/agent/`
- **意思決定ループ**：`AgentOrchestrator.run_daily_cycle` が `observe → analyze → think → decide → act → reflect → brief` を回します。`TradingDaemon` が日中のスキャンを担当。周囲に `SignalEngine`、`Strategist`、`RiskManager`、`paper_risk`、`risk_budget`、`goal_ledger`。
- **ファクター群**：`factor_library`、`factor_backtester`、`factor_researcher`、`factor_graveyard`、`factor_registry`、`factor_units`、`finance_pit_factors`。ファクター研究は [factor-falsification リポジトリ](https://github.com/ON9z/factor-falsification-release) に別途まとめています。
- **記憶と学習**：`memory.py`（SQLite ベクトル記憶）、`reflector.py`、`learning_officer.py`、`memory_auditor.py`、`attribution.py`、`outcome_attribution.py`、`review_system`、`briefing.py`。

### ペーパートレーディングと執行トラック `src/simulation/`、`src/agent/execution_pipeline.py`
- `PaperBroker`、`PaperPortfolio`、`DualPortfolioManager`、`constraints`、`fee_calculator`、`matching`、`metrics`、`backtester` が A 株の紙上ルール（T+1、値幅制限、印紙税と手数料、スリッページ、ポジション制約）を実装します。
- 研究用の模擬口座は二つ：
  - Hunter（`main_paper`、5 万元）— 日中の高速取引経路；
  - Validator（`portfolio_2`、50 万元）— 引後の分析経路。
- `FAST_TRACK_READ_ONLY = True` が `main_paper`/`portfolio_2` の発注を止めます。`replay_*` はシミュレーション用の再生口座で、実注文の経路ではありません。
- 別に、カレンダー駆動の**執行トラック**があります（`src/agent/execution_pipeline.py`、`src/simulation/execution_ledger.py`）。寄り付き前の新規上場リマインド、引けの余剰現金の逆回购（GC001/R-001）、引後の決済、高配当低ボラのリバランス、パニック逆張り、新規上場の売却処理を行い、執行台帳（`exec_*` テーブル）に記録します。決定的なルールで動き、証券会社には接続しません。実取引の経路ではありません。

### インターフェース
- CLI（Typer）：`data`、`news`、`sim`、`analyze`、`agent`、`db`、`schedule`、`benchmark`。例：`finagent data fetch`、`finagent analyze regime`、`finagent agent briefing`、`finagent sim portfolio`、`finagent db status`、`finagent schedule run-daily`、`finagent benchmark run`。
- ローカルダッシュボード：`python -m src.web_server` が画面と `/api/` の JSON（dashboard、market、portfolio、trading_day、run_daily、memories、briefing、search、quote、scheduler、memory_audit、cashflow、compare、goals、pnl など）を提供します。`docs/ARCHITECTURE.md` にプロセス構成（web server とその中の TradingDaemon、スケジューラ、ヘルス監視）が書かれています。

### 評価・台帳・文書
- `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`：欠陥コード、証拠レベル、状態を持つ 28 件の裁定済み主張（C01–C28）。状態は、範囲付きで保留（一部は探索的と明記）、測定系の交絡（モデルではなく評価の仕組み側の問題）、撤回、未検証です。
- 主な事実：C14 は撤回（158/164 件のプログラム蒸留サンプルが訓練用の銘柄コードを直書き。訓練行が動くことは汎化の証明ではない）。C11 は測定系の交絡・不引用（台帳には「ファクターのハードゲート通過 0/61」とあるが、元のサーベイは事前スクリーニングで、弱い/未決 44、逆方向 6、測定不能 6、ゲート待ち候補 5）。C28 は探索的（6 アームの銘柄選択比較で alpha は検出されず）。
- `evals/` は評価コードと生成器。A 株の価格、開示、銘柄マッピングを含む凍結タスクセットは除外しています。
- `docs/` は 6,000 ファイル超（ほとんど Markdown）の大きな研究アーカイブで、MC4、LLM ライフサイクル監査、ファクター研究、過去の futures-cup ノートを含みます。統一された最新マニュアルではないので、`docs/ARCHITECTURE.md`（2026-09-26 時点のスナップショット）、`docs/mc4-conclusion-ledger-20261214.md`、`docs/mc4-definitions-v2-20261216.md`、`docs/llm-lifecycle-paper-20261029/`、`docs/PRE_RELEASE-SECURITY.md` から読んでください。古いノートには置き換え済みの主張も含まれます。
- `tests/` に 465 のテストモジュール、`scripts/` に研究・運用スクリプト（元のルートスクリプトは `scripts/root_scripts/`）があります。

## クイックスタートと検証

パッケージの整合性確認（このリポジトリだけで実行可能）：

```bash
python -X utf8 verify.py
```

JSON（`ok`、ファイル数、バイト数、errors）を出力し、manifest のハッシュ、禁止されたファイル種別・パス、認証情報・PII パターンを検査します。アプリ、テスト、評価は実行しません。

アプリを動かす場合（Python >=3.11 と、ここには含まれないデータが必要）：

```bash
pip install -e .                  # または：pip install -e ".[dev]"
cp .env.example .env              # 自分の API キーを記入。.env はコミットしない
# config/default.yaml の system.data_root をローカルのデータディレクトリへ
finagent --help
python -m src.web_server          # ローカルダッシュボード http://localhost:8888
```

市場データベース、分足、モデルファイル、judge/LLM の認証情報は含みません。これらがないと、フルパイプライン、Web ダッシュボード、数値評価は再現できません。証券会社への実接続はありません。

## 除外物とセキュリティ

- **市場データ**：A 株・先物のデータベース、分足、生成ファクター、キャッシュ、凍結評価タスク、銘柄別ダンプ、イベントリターン CSV、ファクターの生系列。
- **認証情報と履歴**：`.env*`（プレースホルダの `.env.example` のみ）、beta API キー/招待ファイル、`*.secret`、旧 `.git` 履歴。`docs/PRE_RELEASE-SECURITY.md` に旧 git 履歴が API キーを含んでいた記録があります。ここはその履歴のないクリーンなツリーです。旧認証情報がローテーション済みかはここから確認できず、失効したとも主張しません。
- **個人・実行データ**：ログ、セッション記録、履歴書、ローカルユーザーパス、ホスト名、メール、プラットフォーム ID、GitHub ハンドルは除外または伏せています。`verify.py` が報告するのは manifest・形式・認証情報・PII の検査だけです。
- **第三者コンテンツ**：モデル重みや第三者の論文・リポジトリは再配布しません。

## 範囲と非主張

FinAgent は模擬口座だけを使う研究試作です。投資助言でも、実取引システムでも、alpha の主張でもありません。台帳は、一部を限定範囲で保留、一部を測定系の交絡、一つを撤回、一部を未検証としており、その状態自体が結果の一部です。コードは MIT、文書は CC BY 4.0 です。

関連リポジトリ：[RAG 評価](https://github.com/ON9z/rag-evaluation-release) · [factor-falsification](https://github.com/ON9z/factor-falsification-release) · [PandaAI](https://github.com/ON9z/pandaai-mining-release)。
