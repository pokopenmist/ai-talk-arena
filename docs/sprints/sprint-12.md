---
sprint: 12
status: pass
attempt: 1
max_attempts: 3
---

# Sprint 12: 資料説明中のマイクでの音声質問

## 実装内容 (Attempt 1)
- 既存の単一ファイル `D:\dev\conversation_api\index.html` を拡張（新規ライブラリなし。技術スタックは従来どおり）。Sprint 11 で用意した差し替え箇所 `acquireDocInput()` / `onDocInputDelta()` を実装した。
- マイク取得と接続（機能30）:
  - `acquireDocInput(micOn)` は「マイクで質問する」ON のときだけ既存の `getMicStream()`（`getUserMedia({audio:true})`）を返す。実接続では「`getUserMedia` → オファー作成 → `/v1/live/sessions` POST 1回」の順。取得したトラックは `RTCPeerConnection` に追加する（OFF のときは従来どおり無音の `m=audio` のみ）。
  - `getUserMedia` が `NotAllowedError` 等で reject した場合は POST を送らず、「GPT-Live の音声を停止しました（テキストでの説明は続行します）」＋「マイクの使用が許可されていません。…」を表示し、接続状態は「未接続」、説明はテキストのみで進行（Sprint 11 の縮退経路を再利用）。
  - 「マイクで質問する」ON のとき `session.instructions` に「説明中に聞き手から声で質問されたら、指示を待たずに、現在のスライドと資料の内容に基づいて簡潔に答える」旨を追加（OFF のときは Sprint 11 と同じ文面）。
  - 音声デモモードでは `getUserMedia` を呼ばない。
  - マイクのトラックは、「説明を終了」・モード切替・資料入れ替え・音声エラー（接続失敗・error イベント・切断など）のどれでも `teardownDocLiveMedia()` で停止（`readyState` が `ended`）。
- 「マイクをミュート」ボタン `#explain-live-mute`: 「マイクで質問する」ON の稼働中（デモ含む）だけ表示。押すと `session.input_audio.mute`、もう一度押すと `session.input_audio.unmute`（ラベルは「ミュート解除」に切替、`aria-pressed`）。実マイクのトラックも `enabled` を切り替える。一時停止中の自動ミュートとは別フラグで管理し、実効ミュート = 一時停止中 または 手動ミュート。
- 音声質疑（`dlive.vq`）:
  - `session.input_transcript.delta` を受信すると、現在スライド（`explain.current`）に紐付けて「あなた（質問・音声）」ラベル・スライド番号付き・Sprint 9 の質問と同じ見た目の吹き出しを追加し、続く delta は同じ吹き出しに連結（`start_ms`/`end_ms` が連続している間）。履歴エントリ（`kind:'question', input:'voice'`）も追加。
  - その後の `session.output_transcript.delta` は、説明役の名前と「回答」ラベル付きの吹き出し（スライド番号付き）に連結（`kind:'answer', input:'voice'`）。最後の delta から 2000ms で発話完了とみなして質疑を終了。質問前の通常の発話の `output_transcript` はログに表示しない（従来どおり）。
  - 質疑中（質問の受信開始〜回答の発話完了）は次のスライドへの自動進行・commentary 送信を止める（待機中の自動進行タイマーを解除。説明の発話中に質問した場合は、説明の発話完了待ちと回答の発話完了待ちを一体として、質疑完了まで進まない）。質疑完了後は Sprint 9 の `afterAnswer()` の再開規則で再開（「回答後に説明を自動で再開」ON なら続きのスライドから自動再開、OFF なら「説明を続ける」表示で停止、全スライド後は再開しない、一時停止中は一時停止を維持）。説明の生成中に質疑が終わった場合は、その説明の完了後に同じ規則で再開。
  - 質問のあとに回答の delta が 60 秒来なければ回答なしとして再開（保険）。「再開」・「次へ」等の進行操作・「説明を終了」は質疑の保留を解除する。一時停止中に注入された質問もログに表示されるが、一時停止は解除しない。音声エラーで縮退した場合は質疑を打ち切り、テキストのみで説明を続行。
  - 音声デモモード: `input_transcript.delta` の最後から約 2 秒後に、`demoAnswer()` の決定的な擬似回答（「[デモ]」・説明役の名前・質問文・スライド番号を含む）を 5 分割・400ms 間隔の `output_transcript.delta` として流す。`setDemoOptions("doc", {silent:true})` の間は流さない。注入された回答 delta が先に来た場合は擬似回答を流さない。
  - 音声質疑の質問・回答は `s.history` に入るため、以後のテキスト質問（回答生成リクエスト）と次のスライドの説明リクエストの質疑履歴に含まれる（音声の質問は「（音声で）質問」と表記）。
- 履歴・エクスポート:
  - 履歴レコードの質問・回答エントリに入力手段 `input`（`voice`/`text`）を保存（音声データは保存しない）。全スライド後の音声質疑は同じ履歴項目を更新。履歴から開くと「あなた（質問・音声）」ラベルで元の順序・本文・区別表示を再現。
  - Markdown: 音声の質問・回答の見出しに「（音声）」（例: `### [質問（音声）] スライド 2/3 あなた`）。JSON: `messages[].input`（`voice`/`text`/説明は `null`）と `inputLabel`（音声/テキスト）を追加。
- `README.md` に、マイクでの音声質問・音声質疑の扱い・履歴/エクスポートの表記・マイク停止を追記。

## 自己評価 (Attempt 1)
Playwright（Python、`page.clock` による時間進行、実接続は `window.fetch` 差し替え＋応答側 `RTCPeerConnection` のループバック）で、ローカル静的サーバー（ポート 8921、確認後に停止）上で確認した。Sprint 11 の確認スクリプトも流用し回帰を確認した。
- 基準1「マイクON・実接続: getUserMedia 1回 → POST 1回、instructions に質問対応の指示」: 無音 MediaStream を返すスタブで、呼び出し順が `['gum','post']`、`getUserMedia` 1回、POST 1回、`session.instructions` に「声で質問されたら…簡潔に答える」旨を含む。マイクOFFでは `getUserMedia` 0回で、指示文は Sprint 11 のまま。
- 基準2「NotAllowedError」: POST 0回、「GPT-Live の音声を停止しました…」＋「マイクの使用が許可されていません。…」、接続状態「未接続」、テキストのみで説明が進行（3つの吹き出しまで進行）。
- 基準3「マイクをミュート」: ON の稼働中（実接続・デモとも）のみ表示、OFFでは非表示。押すと `session.input_audio.mute`、再度押すと `session.input_audio.unmute` が `getSentEvents("doc")`（実接続では応答側が受信した内容も一致）に記録される。
- 基準4「input_transcript.delta の連結」: スライド2表示後に連続 `start_ms/end_ms` で2回注入すると、1つの「あなた（質問・音声）」「質問」「スライド 2/3」の吹き出し（`data-slide="2"`、本文は連結）。
- 基準5「output_transcript は回答吹き出し」: 質問後の output delta は説明役名＋「回答」＋スライド 2 の吹き出しに連結。質問前の通常の発話の delta は吹き出しにならない（Sprint 11 のまま）。
- 基準6「質疑中は進行しない／回答後の再開規則」: 質問注入〜回答の最後の delta から2000ms まで（25秒待っても）次のスライドに進まない。完了後、「回答後に説明を自動で再開」ONで約3秒後にスライド3の説明が始まる。OFFでは「説明を続ける」が表示され、10秒待っても進まず、押すとスライド3から再開。
- 基準7「説明の発話中に質問」: 説明の commentary 送信直後（デモの擬似発話中）に注入しても質問として扱われ、擬似発話が回答に混ざらず、回答の発話完了後に再開する。
- 基準8「音声デモ」: `getUserMedia` 0回。質問を注入すると約2秒後から決定的な擬似回答（「[デモ]」・説明役名・質問文・スライド番号を含む）が回答吹き出しに流れ、約4秒で出そろい、その後 約3秒で自動進行する。
- 基準9「テキスト質問への質疑履歴」: Anthropic をモックし、音声質問・音声回答の後にテキスト質問すると、その回答生成リクエストに音声の質問・回答の本文が含まれ、次のスライドの説明リクエストにも含まれる。
- 基準10「一時停止」: 一時停止で `session.input_audio.mute`、再開で `unmute`。一時停止中に注入した質問（と回答）はログに表示されるが、10秒待っても説明は進まず「再開」表示のまま。再開で続きのスライドの説明（commentary 送信）が再開される。回答の無い質問だけを注入して再開した場合も、保留が解除されて再開する。
- 基準11「履歴・エクスポート」: 音声質問・音声回答が説明・テキスト質疑と同じ時系列で localStorage の履歴に入り（`input:'voice'`）、リロード後に履歴から開くと「あなた（質問・音声）」ラベルで再表示される。Markdown は「[質問（音声）]」「[回答（音声）]」、JSON は `input`/`inputLabel` で区別し、APIキー・音声データを含まない。
- 基準12「マイクのトラック停止」: 「説明を終了」・モード切替・音声エラー（`error` イベント）のいずれでも、スタブが返したトラックの `readyState` が `ended`。
- 基準13「回帰」: Sprint 11 の確認スクリプト（設定UI・実接続のPOST・commentary分割・silent の再促し・一時停止・終了・縮退・テキスト質問の音声化・ブラウザ読み上げ・履歴保存）がそのまま成立。375px でマイクON・稼働中・質疑後も横スクロールなし（pageerror 0件）。
- 既知の制約・懸念点:
  - 実 OpenAI サーバーとの通信・実マイク音声・音声品質は未確認（ループバックとスタブでの確認）。GPT-Live の発話の途中停止（バージイン）は保証しない（スコープ外）。
  - 説明の発話中に質問されたとき、その後に届く output_transcript はすべて回答として扱う（仕様の区別規則どおり）。実際には説明の続きが回答として表示される可能性がある。
  - 回答の delta が来ない場合の保留は 60 秒で解除（仕様に無い保険）。
  - 音声質疑中は、説明の生成が完了してもその説明は音声化せず（テキストのみ）、質疑完了後に続きのスライドから説明を再開する。
- アプリの起動方法: ビルド不要。`D:\dev\conversation_api\index.html` をブラウザで直接開く（`file://`）、または `D:\dev\conversation_api` で `python -m http.server 8000` を実行して `http://localhost:8000/` を開く。「利用モード」で「資料説明」→ `tests/fixtures/sample.pdf` 等を読み込み →「音声エンジン」で「GPT-Live」を選び「マイクで質問する」をON →「説明を開始」。音声用キー未設定なら音声デモモード（マイク不使用、`injectEvent("doc", {type:"session.input_transcript.delta", delta:"…", start_ms:0, end_ms:500})` で質問を注入できる）。実接続は「設定」で音声用 OpenAI APIキーを保存し、デモモードをOFFにする（マイク許可が必要）。

### 評価結果 (Attempt 1) — 2026-12-10
- 総合判定: PASS
- 検証方法: python -m http.server 8830 + Python Playwright、page.clock。getUserMedia はスタブ、実接続はページ内 fetch 差し替え＋応答側 RTCPeerConnection のループバック。
- 基準1（マイクON: getUserMedia 1回→POST 1回、質問対応の指示）: PASS
- 基準2（NotAllowedError で POST 0回、テキストで続行）: PASS
- 基準3（マイクのミュート/解除）: PASS
- 基準4（input_transcript の連結、音声質問の吹き出し）: PASS
- 基準5（output_transcript を回答吹き出しに、通常発話は吹き出しにしない）: PASS
- 基準6（質疑中は進行しない、再開規則）: PASS
- 基準7（説明の発話中の質問）: PASS
- 基準8（音声デモの擬似回答、getUserMedia 0回）: PASS
- 基準9（音声質疑をテキスト質問・次の説明の文脈に）: PASS
- 基準10（一時停止中の質問は一時停止を維持）: PASS
- 基準11（履歴・エクスポートで音声/テキストを区別、キー・画像・音声データなし）: PASS
- 基準12（終了・モード切替・エラーでマイクのトラック停止）: PASS
- 基準13（Sprint 1〜11 回帰、375px）: PASS
- FAILの詳細: なし
- 備考: 実 OpenAI サーバーと実マイク音声は未検証。
