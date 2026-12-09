---
sprint: 2
status: pass
attempt: 1
max_attempts: 3
---

# Sprint 2: API接続設定と実API連携（Anthropic / OpenAI互換）

## 実装内容 (Attempt 1)
- Sprint 1 の単一ファイル `index.html` を拡張（新規ファイルなし。外部依存なし、ビルド不要のまま）。
- ヘッダーに「設定」ボタン (`#settings-btn`) を追加し、設定パネル (`#settings-panel`) を開閉できるようにした。項目: プロバイダ (`#provider`: Anthropic / OpenAI互換)、APIキー (`#api-key`, 既定 password でマスク)、「表示/隠す」切替 (`#toggle-key`)、モデル名 (`#model`)、ベースURL (`#base-url`, OpenAI互換選択時のみ表示)、デモモードのトグル (`#demo-toggle`)、「保存」(`#save-settings`)、「APIキーを削除」(`#delete-key`)、「閉じる」。注意書き「キーはこのブラウザ内にのみ保存されます…」を表示。
- 既定値: プロバイダ Anthropic、モデル `claude-sonnet-5-5`。OpenAI互換へ切り替えるとベースURL `https://api.openai.com/v1`、モデル `gpt-4o-mini` が入る（Anthropicに戻すと `claude-sonnet-5-5`）。
- 設定は `localStorage`（キー `aiTalkArena.settings.v1`）に保存し、リロード後も保持。localStorage が使えない場合はメモリにフォールバック。ソース内にAPIキーの値は含まれない。
- 「APIキーを削除」でキーを消去しデモ設定を自動(未指定)に戻す。リロード後もキーは空でバッジは「デモモード」。
- デモモード判定: トグルを明示操作していない間（保存値 `demo: null`）はAPIキー有無で自動判定（キー無し=デモ、有り=APIモード）。トグルを操作すると即時に明示値（ON/OFF）として保存され、バッジに反映。デモON時は Sprint 1 と同一のダミー応答（`demoResponse` / `demoDelay` を流用）で外部リクエストなし。
- ヘッダーのバッジは、デモ時「デモモード（APIは呼び出しません）」、APIモード時「APIモード: <プロバイダ> / <モデル>」、キー未設定かつデモOFF時「APIモード（APIキー未設定）」を表示。
- Anthropic 連携: `POST https://api.anthropic.com/v1/messages`。ヘッダー `x-api-key` / `anthropic-version: 2023-06-01` / `anthropic-dangerous-direct-browser-access: true` / `content-type: application/json`。ボディは `model`, `max_tokens`, `system`（話者の名前・性格/立場・テーマ・他参加者・ルール）, `messages`（テーマを含む最初のuserメッセージ）。応答の `content[].text` を結合して発言とする。
- OpenAI互換連携: `POST <ベースURL(末尾スラッシュ除去)>/chat/completions`。ヘッダー `Authorization: Bearer <キー>` / `Content-Type: application/json`。ボディは `model` と `messages`（先頭 system + 履歴）。応答の `choices[0].message.content` を発言とする。
- 会話履歴の渡し方: 発言する話者の視点で、自分の過去発言を `assistant`、他者の発言を `user`（「<話者名>: 本文」形式）として渡す。同ロールが連続する場合は結合し、先頭・末尾は常に `user` になるようにした（Anthropic の制約対応）。
- エラー処理: 401「APIキーが無効です」、403「無効、またはアクセス権がありません」、429「レート制限に達しました」、5xx「サーバーエラー」、fetch失敗/タイムアウト(90秒)「接続できません」、その他HTTPエラーは汎用メッセージ。いずれも日本語で `#error` に表示し、会話を安全に停止（開始ボタン再有効化）。
- 「再試行」ボタン (`#retry-btn`) をエラー時のみ表示。押すと、失敗した話者の発言から再開（それ以前のログ・履歴は保持、最新の接続設定を再読込するのでキー修正後の再試行も可能）。新規「開始」時やクリア時は非表示。
- APIキー未設定かつデモOFFで「開始」: リクエストを送らず「APIキーを設定してください…」を表示。ベースURL不正・モデル名空もメッセージ表示。
- 実行制御: 会話実行は Promise ベースに書き換え。停止時は進行中の fetch を AbortController で中断し、以後発言が追加されない。実行中は設定パネルの入力欄・保存/削除も無効化。実行開始時点で接続設定をスナップショット。
- 動作確認（Playwright / Python, `file://`）: 設定UIと既定値、マスク/表示切替、リロード保持、Anthropic のリクエストヘッダー/ボディ（3ターンで履歴が assistant/user に振り分けられること）、応答の表示、401/429/503/接続不可のエラー表示と再試行（1発言後に失敗→再試行で全3発言、既存ログ保持）、デモON+キーありで外部リクエストなし、OpenAI互換のURL/ヘッダー/ボディ/応答表示、キー削除→リロード後デモ表示、キー無し+デモOFFでAPIリクエストなし＋メッセージ、を確認。コンソールエラーはモックHTTPエラー応答時のブラウザ標準ログのみ。

## 自己評価 (Attempt 1)
- 基準1「設定パネルにプロバイダ/APIキー/モデル名/ベースURL/保存、ベースURLはOpenAI互換時のみ表示」: 「設定」ボタンでパネルが開き、上記IDの項目と「保存」がある。ベースURL行は `hidden` 属性でOpenAI互換選択時のみ表示（確認済み）。
- 基準2「既定値 Anthropic / claude-sonnet-5-5、OpenAI互換選択で既定ベースURL・モデルが入る」: 確認済み（`https://api.openai.com/v1` / `gpt-4o-mini`）。
- 基準3「APIキー欄は既定でマスク、表示切替」: `type=password` ⇄ `text`（「表示」/「隠す」ボタン）。確認済み。
- 基準4「保存してリロードしても保持」: localStorage に保存。リロード後に各項目が復元されることを確認（キー・バッジ）。
- 基準5「APIキーを削除でキーが消え、リロード後も空、デモ表示に戻る」: 「APIキーを削除」ボタン（確認ダイアログなし）。確認済み。
- 基準6「ソースにキー値なし、注意書きあり」: ソースにキーは存在しない。設定パネルに「キーはこのブラウザ内にのみ保存されます…」の注意書き。
- 基準7「デモモードトグルでキー設定済みでも Sprint 1 と同じダミー応答、外部リクエストなし」: `#demo-toggle`（変更時に即保存）。ON時にキーがあってもAPIリクエスト0件を確認。
- 基準8「Anthropic: URL/ヘッダー/ボディ」: `page.route` で傍受して確認。ヘッダー4種、`model`、`system`（話者名・性格/立場）、テーマを含むuserメッセージを含む。
- 基準9「応答本文が発言としてログに表示」: モック応答の `content[0].text` が吹き出しに表示されることを確認。
- 基準10「2ターン目以降に履歴が含まれ、自分/相手が区別できる」: 2ターン目は相手の発言が `user`（「AI-A: …」）、3ターン目は自分の過去発言が `assistant`、相手が `user` として渡されることを確認。
- 基準11「OpenAI互換: `<ベースURL>/chat/completions`、Bearer、model、messages、`choices[0].message.content` 表示」: 確認済み（末尾スラッシュ付きベースURLも正規化）。
- 基準12「401で停止し『APIキーが無効です』」: 確認済み。
- 基準13「429/5xx/ネットワーク不達の各メッセージで停止」: 「レート制限に達しました」「サーバーエラー」「接続できません」を確認。
- 基準14「再試行ボタンで失敗した話者から再開、以前の発言は残る」: 確認済み。
- 基準15「キー未設定かつデモOFFで開始→リクエストなし、『APIキーを設定してください』」: 確認済み。
- 既知の制約・懸念点: デモトグルは保存ボタン無しで即時保存される（他の項目は「保存」ボタンで保存）。ブラウザCORSの都合上、OpenAI互換エンドポイントはCORS許可が必要（api.openai.com は許可）。OpenAI互換では `max_tokens` を送らない（新モデルとの互換性のため）。ストリーミング表示は未実装（スコープ外）。実行中は設定パネルが編集不可（閉じる/開くは可能）。「再試行」は最新の設定を使い、参加者・テーマは開始時のスナップショットを使う。
- アプリの起動方法: ビルド不要。`D:\dev\conversation_api\index.html` をブラウザで直接開く（`file:///D:/dev/conversation_api/index.html`）。または `cd D:\dev\conversation_api` して `python -m http.server 8000` を実行し `http://localhost:8000/` を開く。右上「設定」からAPIキー等を設定する。

### 評価結果 (Attempt 1) — 2026-12-10
- 総合判定: PASS
- 検証方法: Playwright で file:// を開き、実APIは page.route でモック。各テスト前に localStorage を初期化。
- 基準1（設定パネル・各項目・ベースURLはOpenAI互換時のみ）: PASS
- 基準2（既定 Anthropic / claude-sonnet-5-5、OpenAI互換で既定値入力）: PASS — https://api.openai.com/v1 / gpt-4o-mini
- 基準3（APIキーのマスク／表示切替）: PASS
- 基準4（保存してリロードしても保持）: PASS — localStorage `aiTalkArena.settings.v1`
- 基準5（APIキー削除でリロード後も空・デモ表示）: PASS
- 基準6（ソースにキー値なし・注意書きあり）: PASS
- 基準7（デモトグルでキーありでもダミー応答・外部リクエスト0件）: PASS — Sprint 1 の回帰なし
- 基準8（Anthropic へ POST、必要ヘッダー・model/system/messages）: PASS
- 基準9（Anthropic 応答本文を発言として表示）: PASS
- 基準10（2ターン目以降に会話履歴、自他の区別）: PASS — 自分=assistant、相手=user「名前: 本文」
- 基準11（OpenAI互換 chat/completions、Bearer、choices[0].message.content）: PASS — 末尾スラッシュも正規化
- 基準12（401で停止「APIキーが無効です」）: PASS
- 基準13（429/5xx/接続不可のエラー表示と停止）: PASS
- 基準14（再試行で失敗話者から再開、以前の発言は残る）: PASS
- 基準15（キー未設定・デモOFFでリクエストなし、設定を促すメッセージ）: PASS
- FAILの詳細: なし
- 補足: コンソールエラーはモックHTTPエラー時のブラウザ標準ログのみ。デモトグルは変更時に即保存（基準上問題なし）。
