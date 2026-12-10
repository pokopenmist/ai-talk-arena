---
sprint: 11
status: pass
attempt: 1
max_attempts: 3
---

# Sprint 11: 資料説明の GPT-Live による音声化

## 実装内容 (Attempt 1)
- 既存の単一ファイル `D:\dev\conversation_api\index.html` を拡張（新規ライブラリなし。技術スタックは従来どおり）。Sprint 5〜6 の `createLiveSession`（`POST /v1/live/sessions`）・WebRTC・`waitIceComplete`・`voiceErrorText`・`ApiError` を再利用し、AI同士モードの「`session.instructions.append` による口火の促し」と同じ送信方式（データチャネル `oai-events`、`delegation_id: null`）を資料説明に適用した。
- 音声エンジン選択（機能29）:
  - 資料説明の「説明役」設定内に「音声エンジン」`#explain-engine`（「ブラウザ読み上げ」既定 / 「GPT-Live」）を追加。「ブラウザ読み上げ」では Sprint 10 の「説明を読み上げる」チェックボックス・`speechSynthesis` の挙動をそのまま維持（`speechEnabled()` はエンジンが browser のときだけ真）。「GPT-Live」では読み上げUIを非表示にし、`speechSynthesis.speak` を呼ばない。
  - 「GPT-Live」選択時のみ表示される領域: 音声バッジ（音声デモモード/APIモード）、「声」`#explain-live-voice`（`marin` ほか Sprint 5 と同じ13種）、「マイクで質問する」`#explain-live-mic`（既定OFF。設定の保存のみで、Sprint 11 ではマイクを使わない）、「約$0.05/分」の料金目安、接続状態 `#explain-live-conn`（未接続/接続中/接続済み/終了処理中）、発話状態 `#explain-live-speak`（話しています/待機中）、経過時間・概算料金、音声エラー表示 `#explain-live-error`。
  - 音声エンジン・声・マイク設定は `aiTalkArena.settings.v1`（`docEngine` / `docVoice` / `docMic`）に保存しリロード後も復元。稼働中（GPT-Live セッション稼働中、または説明の進行中）は3項目とも無効化。
- GPT-Live セッション（`dlive` 状態。説明開始時に1つだけ張り、スライド移動では張り直さない）:
  - 実接続: 音声用キー設定済み・音声デモOFFのとき、`getUserMedia` は呼ばず（`acquireDocInput()` が `null` を返す。Sprint 12 でマイク取得に差し替える拡張点）、音声トランシーバー（`m=audio`）付きオファーを作り、`/v1/live/sessions` に POST 1回。ボディは `session.model`（音声モデル）、`session.audio.output.voice`（選択した声）、`session.instructions`（説明役の名前・性格/立場、資料ファイル名、全スライド数、資料全体の概要 `buildOverview`、話し方のルール）、`transport:{type:'webrtc', sdp}`。401/429/5xx/接続不能/不正SDP は Sprint 5 と同じ日本語区分でエラー表示。
  - 音声デモモード（音声用キー未設定、またはデモON。テキスト側のデモ判定とは独立）: API・マイク不使用。接続状態「接続中」→（約0.6秒後）「接続済み」。バッジに「音声デモモード」を表示。
  - 送信イベント: 各スライドの説明がログに表示されたタイミングで、`session.instructions.append`（`content` に「スライド n/N」を含む進行指示）→ `session.commentary.append`（`content` は説明本文。500文字を超える場合は句点・改行を優先して分割し、順に連結すると本文に一致）を送信。回答（テキスト質問）も同様に回答本文を commentary で送る。すべて `delegation_id: null`。
  - 発話完了の判定: `session.output_transcript.delta` を受信するたびに2000msのタイマーを更新し、最後の delta から2000ms 新しい delta が来なければ発話完了 → 従来の待ち時間（約3秒）を経て自動進行（自動進行OFFなら進まない）。commentary 送信から15秒 delta が無ければ同じ本文の commentary を1回だけ再送し、さらに15秒無ければ「発話なし」としてエラー表示なしで次へ進む。output_transcript はログに吹き出しとして表示しない。
  - 音声デモの擬似発話: commentary 送信後、本文を最大8分割して0.5秒間隔で連続した `start_ms`/`end_ms` の `output_transcript.delta` を流す（発話状態が「話しています」になる）。
  - 一時停止で `session.input_audio.mute`、再開で `session.input_audio.unmute`。一時停止中は新たな commentary/instructions を送らない（発話完了待ちと再促しも破棄。一時停止中に完了した説明は読み上げずテキストのみ）。
  - 終了: 「説明を終了」、利用モードの切替、資料の入れ替え、新しい説明の開始で閉じる。「説明を終了」・モード切替は `session.close` を送って「終了処理中」→（`session.closed` 受信、または3秒で）「未接続」。全スライドの説明後もセッションは維持され（「説明を終了」ボタンも有効のまま）、質問への回答も声で話す。GPT-Live 稼働中に限り、説明の進行中でも利用モード切替ができ、切替時に説明を終了してセッションを閉じる（それ以外の挙動は Sprint 8〜10 のまま、進行中は切替不可）。
  - 縮退: 接続失敗・`error` イベント・説明終了操作によらない `session.closed`・切断・音声用キー未設定（デモ明示OFF時。リクエストは送らない）のとき、「GPT-Live の音声を停止しました（テキストでの説明は続行します）」＋詳細（Sprint 5 と同じ区分。`error` イベントでは「テストエラー」等のメッセージを含む）を `#explain-live-error` に表示し、接続状態を「未接続」にして、説明はテキストのみで続行（待っていた発話は待たずに進む）。
  - 経過時間・概算料金（約$0.05/分 × 経過分）は稼働中1秒ごとに更新し、終了後は最終値を保持。
- テスト用フック（`window.aiTalkArenaVoice`）:
  - `injectEvent("doc", event)`: 稼働中（デモ・実接続問わず）に受信イベントを注入し、実受信と同じ `handleDocEvent` を通す。初回注入時に、再生予定の擬似発話（デモ）を止める。
  - `getSentEvents("doc")`: 送信した（デモでは送信したことにした）クライアントイベントを送信順に返す。新しいセッション開始でリセット。
  - `setDemoOptions("doc", {silent: true|false})`: true の間、音声デモは擬似 `output_transcript` を流さない。
- `README.md` に、音声エンジン選択・GPT-Live による説明の音声化・縮退・テスト用フックを追記。

## 自己評価 (Attempt 1)
Playwright（Python、`page.clock` で時間進行）で、ローカルの静的サーバー（ポート 8791、確認後に停止済み）上で確認した。
- 基準1「音声エンジン選択と設定UI・保存」: 既定は「ブラウザ読み上げ」で `#explain-speak` が表示され `#explain-live-box` は非表示。「GPT-Live」にすると読み上げは非表示になり、声（`marin` 既定、13種）・マイクで質問する（既定OFF）・約$0.05/分・接続状態・発話状態・バッジが表示される。localStorage に `docEngine:'live', docVoice:'pearl', docMic:true` を入れてリロードすると復元される。ブラウザ読み上げ選択時は `speechSynthesis.speak` が1回呼ばれ、説明終了後は従来どおり。
- 基準2「実接続の POST（1回、ヘッダー・ボディ、getUserMedia 非呼び出し）」: 音声用キー設定済み・`page.route` でモックして確認。POST は1回（スライドが3枚進んでも追加なし）、`Authorization: Bearer sk-voice`、`Content-Type: application/json`、`session.model: gpt-live-1.1`、`audio.output.voice: pearl`、`transport.type: webrtc`、`sdp` は `v=0` で始まり `m=audio` を含む。`instructions` に `AI-A`・`sample.pdf`・`FIXTURE-PDF-PAGE-1〜3` を含む。`getUserMedia` 呼び出し0回、`/v1/realtime` へのリクエストなし。
- 基準3「音声デモモード」: API なし（localhost 以外へのリクエスト0件）・`getUserMedia` 0回。接続中→接続済みに遷移し、バッジに「音声デモモード…」。擬似 delta の間、発話状態が「話しています」。ログの説明本文はテキストのデモと同じ。
- 基準4「instructions.append → commentary.append」: `getSentEvents("doc")` に、各スライドで `instructions.append`（`スライド 1/3` 等を含む）に続いて、本文と一致する `commentary.append` が記録される。`delegation_id` は `null`、`content` は文字列。
- 基準5「1200文字の分割」: Anthropic をモックして長い本文を返すと、500/500/200 文字の3回に分割され、連結が表示本文と一致（各500文字以内）。
- 基準6「output_transcript は吹き出しにならない」: 注入した delta を含むテキストの吹き出しは0件。説明の吹き出しは1スライドにつき1つ。
- 基準7「発話完了による自動進行」: 1400ms 間隔で6回 delta を注入している間はスライド2に進まず、最後の注入から2000ms で発話状態が「待機中」、その後の約3秒でスライド2が始まった。自動進行OFFの挙動は既存の `advanceExplain` に従う（発話完了後も進まない）が、GPT-Live 経由では個別に再確認していない。
- 基準8「silent と再促し」: `setDemoOptions("doc",{silent:true})` で、commentary 送信の15秒後に `commentary.append` が1回だけ再送され（総数 instructions1+commentary2）、さらに15秒後に（エラー表示なしで）次のスライドの説明が始まった。
- 基準9「テキスト質問への回答」: 説明中に質問すると、テキストの回答吹き出しが表示され、続いて `instructions.append`（スライド n/N についての質問への回答）と回答本文の `commentary.append` が送られる。回答の発話完了後に Sprint 9 の再開規則で続きから再開。全スライド終了後の質問も同様に声で回答される。
- 基準10「一時停止・再開」: 一時停止で `session.input_audio.mute` が送られ、20秒待っても新たな instructions/commentary は送られない。再開で `unmute` が送られ、続きのスライド（2）の instructions/commentary が送られる。
- 基準11「終了・モード切替・セッション維持」: 「説明を終了」で `session.close` → 「終了処理中」→（デモは約0.4秒後に `session.closed`）「未接続」、以後 commentary なし。全スライド後も接続済みのまま「説明を終了」が有効で、質問後に終了して閉じられる。説明中にモードを切り替えると「終了処理中」を経て「未接続」になり `session.close` が送られる。実接続で `session.closed` が来ない場合は3秒で「未接続」にする実装（実接続のデータチャネルは検証環境で確立できないため、この経路は個別確認していない）。
- 基準12「音声エラーの縮退」: 401/429/500/`route.abort()`/不正な201応答で、それぞれ「APIキーが無効です」「レート制限に達しました」「サーバーエラー」「接続できません」「接続に失敗しました」＋「GPT-Live の音声を停止しました（テキストでの説明は続行します）」を表示し、接続状態は「未接続」、説明は最後まで進み3枚の説明が表示された。デモ中の `injectEvent("doc", error)`（「テストエラー」を含む）と `session.closed` でも同様に縮退し、テキストのみで全スライドの説明が表示された。デモOFF明示・音声用キー無しでは「音声用のOpenAI APIキーを設定してください…」を表示し、openai へのリクエスト0件で説明はテキストのみ進行。
- 基準13「経過時間・概算料金・設定ロック」: 稼働中に経過時間（例 00:34）と「約$0.028」が更新表示され、音声エンジン・声・マイクのコントロールは無効化されている。
- 基準14「回帰」: 「ブラウザ読み上げ」の Sprint 10 の読み上げフロー、テキスト会話・音声対話・AI同士の音声議論（デモ）の実行と履歴保存、資料説明の履歴保存が従来どおり動作（pageerror 0件）。375px で GPT-Live 設定表示中・稼働中とも横スクロールなし。
- 既知の制約・懸念点:
  - 実接続での WebRTC・データチャネル確立（`session.started` 受信後の commentary 送信、`session.closed` 待ち等）は、実APIが無い環境のため実機確認していない。送信・受信の処理はデモ・注入と同じ `handleDocEvent`/`sendDoc` 経路。実接続では `sendDoc` はデータチャネルが open のときだけ送信・記録する。
  - 「マイクで質問する」は Sprint 11 では保存のみで、マイクは使わない（Sprint 12 で `acquireDocInput()` と `onDocInputDelta()` を差し替える）。
  - GPT-Live の発話は途中で止められない（スコープ外）。一時停止・質問送信では発話完了待ちを破棄するだけで、すでに始まった発話は続く。
  - 一時停止中に完了した説明は GPT-Live には話させず（テキスト表示のみ）、再開後は続きのスライドから説明する。
  - 質問の回答待ちの間に完了した説明は、Sprint 10 と同様に音声化しない。
  - 利用モード切替は、GPT-Live 稼働中に限り説明中でも可能（他の場合は従来どおり説明中は切替不可）。
- アプリの起動方法: ビルド不要。`D:\dev\conversation_api\index.html` をブラウザで直接開く（`file://`）、または `D:\dev\conversation_api` で `python -m http.server 8000` を実行して `http://localhost:8000/` を開く。「利用モード」で「資料説明」→ `tests/fixtures/sample.pdf` 等を読み込み →「音声エンジン」で「GPT-Live」を選び「説明を開始」。音声用キー未設定なら音声デモモード。実接続は「設定」で音声用 OpenAI APIキーを保存し、デモモードをOFFにする。

### 評価結果 (Attempt 1) — 2026-12-10
- 総合判定: PASS
- 検証方法: python -m http.server 8812 + Playwright(Python)、page.clock。実接続経路はページ内 fetch 差し替え＋応答側 RTCPeerConnection のループバックで確認。
- 基準1（音声エンジン選択・設定UI・保存、ブラウザ読み上げは Sprint 10 のまま）: PASS
- 基準2（実接続 POST 1回・ヘッダー/ボディ・instructions に資料概要、getUserMedia 0回）: PASS
- 基準3（音声デモモード）: PASS
- 基準4（instructions.append → commentary.append、delegation_id null）: PASS
- 基準5（1200文字の分割、連結一致）: PASS
- 基準6（output_transcript は吹き出しにならない）: PASS
- 基準7（発話完了 2000ms 判定後の自動進行、OFF で進まない）: PASS
- 基準8（silent 時の再促しとスキップ）: PASS
- 基準9（テキスト質問への回答を音声化）: PASS
- 基準10（一時停止 mute / 再開 unmute）: PASS
- 基準11（終了・モード切替で session.close、closed 未着でも未接続に）: PASS
- 基準12（音声エラー時の縮退、テキスト説明は継続）: PASS
- 基準13（経過時間・概算料金・設定ロック）: PASS
- 基準14（回帰、375px）: PASS
- FAILの詳細: なし
- 備考: 実際の OpenAI サーバーとの通信・音声品質は未確認。
