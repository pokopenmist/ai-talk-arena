---
sprint: 5
status: pass
attempt: 1
max_attempts: 3
---

# Sprint 5: 音声対話モード（人 ⇄ AI）

## 実装内容 (Attempt 1)
- 既存の単一ファイル `D:\dev\conversation_api\index.html` を拡張（技術スタック・外部依存なしを踏襲。WebRTC / MediaDevices / fetch のブラウザ標準APIのみ）。
- モード切替: 「会話の設定」パネル先頭に「利用モード」ラジオ（`#app-mode-text` テキスト会話 / `#app-mode-voice` 音声対話）。音声対話では `#voice-controls`（音声デモ/APIバッジ `#voice-badge`、「相手の参加者」`#voice-partner`、「声」`#voice-voice`、接続状態 `#voice-conn`、「音声対話を開始」`#voice-start`・「終了」`#voice-end`・「マイクをミュート」`#voice-mute`、エラー `#voice-error`、状態 `#voice-status`）を表示し、テキスト会話専用の操作（最大ターン数・モード・プリセット・開始/停止等）は非表示にする。テーマ・参加者設定は共有。実行中（テキスト/音声どちらも）はモード切替・参加者/テーマ編集・設定・履歴操作を無効化。
- 声: 既定 `marin`、選択肢は marin / pearl / quartz / ripple / halo / vesper / willow / stone / gleam / meridian / beacon / delta / cinder。選択はその場で設定に保存。
- 設定画面: 「音声設定（GPT-Live）」として「音声用 OpenAI APIキー」（`#voice-api-key`、既定マスク、`#toggle-voice-key` で表示切替）・「音声モデル」（`#voice-model`、既定 `gpt-live-1.1`）・「音声用キーを削除」（`#delete-voice-key`）を追加。キー・モデル・声はテキスト会話のプロバイダ設定とは独立して localStorage（`aiTalkArena.settings.v1` 内の `voiceKey` / `voiceModel` / `voice`）に保存され、リロード後も保持。Anthropic のままでも保存可。
- 音声デモモードの判定: 設定の「デモモード」トグルが明示ON → 音声デモ。明示OFF → 実接続（音声用キー未設定なら「音声用のOpenAI APIキーを設定してください」を表示してリクエストなし）。トグル未操作（既定）→ 音声用キー未設定なら音声デモ、設定済みなら実接続。音声用キー削除時はトグルを未操作状態に戻す。モード表示は音声パネルのバッジとヘッダーのバッジの両方に「音声デモモード（APIもマイクも使いません）」を表示。
- 音声デモ: API・`getUserMedia` を一切使わず、「接続中」（約0.6秒）→「会話中」→ 決定的な擬似 `session.input_transcript.delta` / `session.output_transcript.delta` を実イベントと同じ処理（`handleVoiceEvent`）に流す。ユーザー側「あなた」とAI側（相手の参加者名・参加者の色）の吹き出しが交互に、本文に「[デモ]」・参加者名・（入力時）テーマを含む形で表示される（会話中になってから約2〜4秒で最初のペア）。「終了」で「終了処理中」（約0.4秒）→「未接続」。
- 文字起こしの吹き出し化（`addTranscript`）: 話者（input=あなた / output=AI）が切り替わると新しい吹き出し。同じ話者でも直前の `end_ms` から次の `start_ms` までが 1500ms 以上なら新しい吹き出し、未満なら連結（`start_ms`/`end_ms` が無い場合は連結）。
- 実接続（`startVoiceReal`）: `getUserMedia({audio:true})` → `RTCPeerConnection` に音声トラックを追加し、データチャネル `oai-events` を作成 → オファー作成・ICE収集完了待ち（最大5秒）→ `POST https://api.openai.com/v1/live/sessions`（`Authorization: Bearer <音声用キー>`、`Content-Type: application/json`、ボディ `{session:{model, instructions, audio:{output:{voice}}}, transport:{type:'webrtc', sdp}}`。`/v1/realtime` は不使用）→ 応答の `transport.sdp` をアンサーとして適用 → データチャネルの `session.started` で「会話中」。`session.instructions` は相手参加者の名前・性格/立場・テーマ（入力時）とルール。相手の音声は `Audio` 要素で再生。
- エラー処理（日本語・接続状態は「未接続」に戻り、マイクのトラックを `stop()`、再度開始可能）: 401「APIキーが無効です」/ 429「レート制限に達しました」/ 5xx「サーバーエラー」/ ネットワーク失敗・タイムアウト「接続できません」/ `transport.sdp` 欠落・SDP適用失敗・`session.started` 15秒未達・WebRTC failed「接続に失敗しました」/ マイク拒否（NotAllowedError）「マイクの使用が許可されていません」（`/v1/live/sessions` へは送らない）/ マイク未検出など。音声用キー未設定かつデモOFFは「音声用のOpenAI APIキーを設定してください」（マイク要求・リクエストなし）。
- 終了処理: 「終了」で実接続はデータチャネルへ `session.close` を送り `session.closed` を待って終了（3秒でタイムアウト）。接続確立前ならその場でキャンセル。`session.closed` 受信・`error` イベント受信（「音声セッションでエラーが発生しました: <message>（コード/種別）」を表示）でもセッションを終了して「未接続」へ。いずれも吹き出しは残したまま履歴に保存。
- ミュート: 「マイクをミュート」⇄「ミュート解除」の切替と「マイクはミュート中です」表示。実接続ではデータチャネルへ `session.input_audio.mute` / `session.input_audio.unmute` を送り、マイクトラックの `enabled` も切替。デモでも表示切替が動作。
- 履歴・エクスポート: 音声セッションを `type: 'voice'` の記録として保存（ユーザー側は kind `user`・話者名「あなた」、AI側は kind `speech`・参加者名と色）。履歴一覧に「音声対話」種別バッジ（`.h-type`）と「相手: 参加者名・発言数」を表示、クリックで元と同じ順序・本文で再表示。Markdown（種別・声・音声モデル・各発言を `### #N 話者名`）と JSON（`type: "voice"`、`messages[].speaker` に「あなた」/参加者名）に両者の発言を含め、APIキーは含まない。記録形式は後方互換（既存のテキスト会話履歴はそのまま表示可能）。
- テスト用フック: `window.aiTalkArenaVoice.injectEvent(sessionKey, event)`（Sprint 5 は `"main"` のみ有効、音声セッション稼働中のみ `true` を返し、それ以外は `false`）。注入イベントは実受信と同じ `handleVoiceEvent` を通る。最初の注入時にデモの自動再生を停止し、現在の吹き出しを区切る（デモ再生イベントと注入イベントが混ざらないようにするため）。他に `isActive()` / `getPhase()` も公開。
- README に「5. 音声対話（GPT-Live）」を追記。
- 動作確認（Playwright / Python、`file://`）: 音声デモ（接続中→会話中、あなた/AI-A の吹き出し・色・[デモ]/名前/テーマ、`getUserMedia` 0回・外部リクエスト0件、ミュート切替、注入による連結/区切り/1400ms連結/1500ms区切り、終了→未接続・3秒後も増えない、履歴保存・リロード後保持・再表示一致・MD/JSON）、実接続フロー（`page.route` で 401/429/500/abort の各エラー文言・POST 1回・ヘッダー・ボディ・SDP `v=0`/`m=audio`・トラック `ended`・再開始可、201+不正SDPで「接続に失敗しました」、`getUserMedia` NotAllowedError でリクエスト0件、キー未設定+デモOFFのメッセージ）、`error`/`session.closed` 注入で未接続・履歴保存、設定のリロード保持とキー削除、さらにもう1つのページで RTCPeerConnection のアンサー側を立てた実WebRTCループバックで `session.started`→会話中、データチャネル経由の delta 表示、mute/unmute 送信、`session.close`→`session.closed` 終了まで確認。テキスト会話のデモ4ターン（まとめ付き）・履歴・375px の横スクロールなし（テキスト/音声/設定展開時）も回帰確認。コンソールエラー0件。

## 自己評価 (Attempt 1)
- 基準1「モード切替・音声UI・既定の声 marin・声の選択肢」: 「利用モード」ラジオで「テキスト会話」「音声対話」を切替。音声対話選択時に「音声対話を開始」「終了」「マイクをミュート」「声」「相手の参加者」と接続状態表示が現れる。声の選択肢は指定13種すべて、既定 `marin`。
- 基準2「設定画面の音声用キー・モデル・保持・削除」: 設定に「音声用 OpenAI APIキー」（既定 password、表示/隠す切替）と「音声モデル」（既定 `gpt-live-1.1`）。Anthropic のまま保存でき、リロード後にキー・モデル・声が保持されること、「音声用キーを削除」でリロード後も空であることを確認。
- 基準3「音声デモモード表示」: 音声用キー未設定（または「デモモード」ON）で「音声デモモード（APIもマイクも使いません）」を音声パネルとヘッダーに表示。
- 基準4「デモ開始」: 外部リクエスト0件・`getUserMedia` 0回、「接続中」→「会話中」、あなた/AI-A（色 `#3b5bdb`）の吹き出しが交互に出現、本文に「[デモ]」・参加者名・テーマを含む。
- 基準5「デモ終了」: 「終了処理中」→「未接続」、終了後3秒待っても吹き出し数不変、会話中は開始ボタンが無効で終了後に再び有効。
- 基準6「履歴保存・再表示・エクスポート」: 「音声対話」バッジ付きで保存・リロード後保持・クリックで同順序/同本文で再表示、MD/JSON に「あなた」と参加者名の発言を含み、APIキーは含まない。
- 基準7・8「delta の連結/区切りと 1500ms 閾値」: `injectEvent("main", ...)` で output×3 → 1吹き出し、input → 新しい「あなた」、output → 新しいAI吹き出し、gap 1400ms は連結、1500ms は新規を確認。
- 基準9「実接続のリクエスト」: `page.route` で傍受し、URL `https://api.openai.com/v1/live/sessions`、POST 1回、`Authorization: Bearer <音声用キー>`・`Content-Type: application/json`、`session.model`・`session.instructions`（名前・性格・テーマ）・`session.audio.output.voice`・`transport.type=webrtc`・SDP（`v=0` 開始、`m=audio` を含む）を確認。`/v1/realtime` は不使用。
- 基準10「HTTP/ネットワークエラー」: 401/429/500/abort で各日本語エラー、「未接続」、スタブのトラック `readyState=ended`、再開始可を確認。
- 基準11「接続確立失敗」: 201 + 不正 `transport.sdp` で「接続に失敗しました」、「未接続」、再開始可。
- 基準12「マイク拒否・キー未設定」: NotAllowedError で「マイクの使用が許可されていません」、`/v1/live/sessions` へのリクエスト0件。キー未設定 + デモ明示OFF（設定のトグルで選べる構成）では「音声用のOpenAI APIキーを設定してください」、リクエスト・マイク要求なし。
- 基準13「error / session.closed の注入」: `error` 注入で「テストエラー」を含む日本語エラー、状態「未接続」、既存の吹き出しは残り履歴に保存。`session.closed` 注入でも「未接続」。
- 基準14「ミュート」: ボタン表示が「ミュート解除」に変わり、「マイクはミュート中です」を表示。実接続（ローカルのWebRTCループバック）で `session.input_audio.mute`/`unmute` がデータチャネルに送られることを確認。
- 基準15「回帰」: テキスト会話（デモ・開始/交互発言/まとめ/履歴/エクスポート/375px レイアウト）が従来どおり動作することを確認。
- 既知の制約・懸念点:
  - 実GPT-Live・実マイクでの動作は未検証（ループバックでデータチャネル/SDPのクライアント側ロジックのみ検証）。応答SDPが不正だが形式上は適用可能なケースでは、`session.started` が来るまで最大15秒待って「接続に失敗しました」を出す。
  - 音声デモモードの判定は「トグル明示ON→デモ」「明示OFF→実接続（キー未設定ならエラー）」「未操作→音声用キーの有無」。設定のトグルはテキスト会話の判定（テキスト用APIキーの有無）に合わせて表示されるため、音声用キーだけ設定した場合もトグルは「ON表示」になりうるが、未操作なら実際の音声は実接続になる（設定画面のヒントに記載）。音声を確実に実接続にしたいときはトグルをOFFにする。
  - `injectEvent` は最初の呼び出しでデモの自動再生（未再生の擬似イベント）を止め、現在の吹き出しを区切る。デモ中に注入すると以降のデモ吹き出しは出なくなる。
  - 設定画面に「APIキー」と「音声用 OpenAI APIキー」の2つのラベルがあるため、`get_by_label("APIキー")` のような部分一致は複数ヒットする。テキスト用は `#api-key`、音声用は `#voice-api-key`。
  - 音声対話の吹き出し番号（`#N`）はユーザー側・AI側を通した連番。履歴の「発言数」はユーザー側＋AI側の吹き出し数。
  - 「AI同士の音声議論」（Sprint 6）モードはスコープ外のため未実装（モード切替は現状2択）。
- アプリの起動方法: ビルド不要。`D:\dev\conversation_api\index.html` をブラウザで直接開く（`file://`）、または `D:\dev\conversation_api` で `python -m http.server 8000` を実行して `http://localhost:8000/` を開く。音声デモは、音声用キー未設定のまま「利用モード」で「音声対話」を選び「音声対話を開始」を押す。実接続の検証は、設定で音声用キーを保存し、デモモードのチェックを外す（`page.route` での傍受と `getUserMedia` のスタブで検証可能）。実マイクを使う場合は HTTPS または localhost で開く。

### 評価結果 (Attempt 1) — 2026-12-10
- 総合判定: PASS
- 検証方法: python -m http.server で配信し Playwright で操作。実APIは page.route でモック、getUserMedia はスタブ、擬似イベントは injectEvent("main", …)。
- 基準1（モード切替・音声UI・既定の声 marin・13種）: PASS
- 基準2（音声用キー・モデルの保存/保持/削除）: PASS
- 基準3（音声デモ/APIモード表示）: PASS
- 基準4（デモ開始: 接続中→会話中、交互の吹き出し、外部リクエスト・getUserMedia 0）: PASS
- 基準5（デモ終了: 終了処理中→未接続、以後増えない）: PASS
- 基準6（履歴保存・再表示・エクスポート、キー非含有）: PASS
- 基準7（delta 連結・話者切替で新吹き出し）: PASS
- 基準8（1500ms 閾値）: PASS — 1499ms 連結 / 1500ms 新規
- 基準9（実接続リクエスト: URL・ヘッダー・model/instructions/voice/transport/SDP）: PASS
- 基準10（401/429/5xx/ネットワークエラー）: PASS
- 基準11（不正SDP・transport.sdp 欠落）: PASS
- 基準12（マイク拒否・キー未設定でリクエストなし）: PASS
- 基準13（error / session.closed 注入）: PASS
- 基準14（ミュート表示切替）: PASS — 実データチャネル送信は generator のループバック検証に依拠
- 基準15（Sprint 1〜4 回帰・375px）: PASS
- FAILの詳細: なし
- 所見（不合格要因ではない）: テキスト用キー未設定時、設定のデモトグルが見た目ONでも音声用キーだけ設定すると実接続になり、見た目と挙動が食い違う。
