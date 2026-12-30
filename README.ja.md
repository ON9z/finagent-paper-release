# FinAgent：ペーパートレーディング試作と主張検証の記録

[English](README.md) | [中文](README.zh.md) | **日本語**

![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue) ![verify](https://img.shields.io/badge/verify.py-passing-brightgreen) ![status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

FinAgent は中国の金融市場を対象にした分析・ペーパートレーディングの研究試作です。使うのは模擬口座だけで、証券会社には接続せず、実注文の経路もありません。このリポジトリは匿名化済みのコード、文書、評価コード、集計結果に加えて、28 件の主張を検証した記録を公開しています。何が残り、何が測定系の交絡・撤回・未検証になったかを残しています。

## 記録の内容
- 模擬口座は二つ：Hunter（5 万元）と Validator（50 万元）。`main_paper`/`portfolio_2` の発注は読み取り専用ガードで止まります。`replay_*` はシミュレーション用の再生口座で、実注文の経路ではありません。
- 28 件の主張には欠陥コード、証拠レベル、状態（範囲付きで保留、一部は探索的と明記／**測定系の交絡**（モデルではなく評価の仕組み側の問題）／撤回／未検証）が付いています。
- 撤回された結果が一つあります（C14）。158/164 件のプログラム蒸留サンプルが訓練用の銘柄コードを直書きしていました。訓練行が動くことは汎化の証明ではありません。
- 台帳には「61 因子のハードゲート通過 0/61」とありますが、測定系の交絡・不引用として扱われています（C11）。元の 61 因子サーベイは事前スクリーニングで、弱い/未決 44、逆方向 6、測定不能 6、10 ゲートとブラインド holdout 待ちの候補 5 です。
- 6 アームの銘柄選択比較では alpha は検出されませんでした（C28、探索的）。論文は実取引、alpha、他システムへの優越性、汎用的な金融能力を主張しません。

## 中身
- `src/`、`tests/`、`scripts/`、`evals/`（評価コード。市場データを含むタスクセットは除外）、`docs/`（研究ノートと台帳）、`config/` テンプレート。
- `docs/PRE_RELEASE-SECURITY.md` に旧 git 履歴の認証情報リスクが書かれています。ここはクリーンなツリーで、旧 `.git` 履歴、市場データ、認証情報、ログ、個人データは含みません。旧認証情報がローテーション済みかはここから確認できず、失効したとも主張しません。
- パッケージ確認：`python -X utf8 verify.py`（Python 3.10 以上、標準ライブラリのみ）は、manifest のハッシュ、禁止されたファイル種別・パス、認証情報・PII パターンを検査し、JSON（`ok: true`、ファイル数、バイト数、errors）を出力します。検索指標や judge スコアの再計算はしません。緑のバッジはパッケージが壊れていないという意味で、科学的な再現を意味しません。

## 使える部分・使えない部分
試作、テスト、評価コード、検証済みの記録を読み、パッケージ確認を実行できます。ここに含まれないライセンス済み市場データや外部モデル/API がなければ数値は再現できません。ペーパートレーディングのみで、投資助言ではなく、実取引もありません。コードは MIT、文書は CC BY 4.0 です。
関連：[RAG 評価](https://github.com/ON9z/rag-evaluation-release) · [factor-falsification](https://github.com/ON9z/factor-falsification-release) · [PandaAI](https://github.com/ON9z/pandaai-mining-release)。
