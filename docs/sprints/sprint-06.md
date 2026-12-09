---
sprint: 6
status: pass
attempt: 1
max_attempts: 3
---

# Sprint 6: AI同士の音声議論モード

## 実装内容 (Attempt 1)
- 既存の単一ファイル `D:\dev\conversation_api\index.html` を拡張（外部依存なし。WebRTC / Web Audio / fetch のブラウザ標準APIのみ）。Sprint 5 の `createLiveSession` に任意引数（セッション本文）を足して再利用。
- モード切替: 「利用モード」に第3の選択肢「AI同士の音声議論」（`#app-mode-duel`）を追加。選ぶと `#duel-controls` を表示（テキスト会話用の操作と音声対話パネルは非表示）。テーマ・参加者設定は共有。
- 議論パネルの要素: 参加者A `#duel-a` / 参加者B `#duel-b`（既存の参加者設定から選択。相手側で選択中の参加者は option を disabled にして同一参加者は選べない。参加者名の編集・追加削除にも追従）、参加者Aの声 `#duel-voice-a`（既定 `marin`）/ Bの声 `#duel-voice-b`（既定 `cinder`。選択は設定に保存）、最初の話者 `#duel-first`（A/B）、制限時間（分）`#duel-minutes`（既定 3、1〜30の整数のみ）、「議論を開始」`#duel-start`・「停止」`#duel-stop`、セッションA/Bの接続状態 `#duel-conn-a` / `#duel-conn-b`、残り時間 `#duel-remaining`、経過時間 `#duel-elapsed`、概算料金 `#duel-cost`（約$0.05/分 × 2セッション × 経過分）、エラー `#duel-error`、状態 `#duel-status`、音声デモ/APIバッジ `#duel-badge`。
- 開始時の検証（複数該当時は改行区切りで全て表示）: テーマ空「テーマを入力してください」、同じ声「参加者ごとに異なる声を選んでください」、制限時間が1〜30の整数でない場合、音声用キー未設定かつデモOFF「音声用のOpenAI APIキーを設定してください」（リクエストなし）。
- 稼働中は「議論を開始」・参加者/声/最初の話者/制限時間・テーマ・参加者設定・設定画面・履歴操作・モード切替を無効化（`isBusy()` に議論を追加）。残り時間と経過時間・概算料金は1秒ごとに更新、「停止」で凍結表示。
- 音声デモモード（音声用キー未設定、または設定の「デモモード」ON。判定は Sprint 5 の `isVoiceDemo` と同じ）: API・`getUserMedia`・外部リクエスト一切なし。開始約0.6秒後に両セッションが「接続中」→「会話中」になり、最初の話者から A/B 交互に約2.4秒ごと1発話（各発話は2つの `session.output_transcript.delta`）を、実イベントと同じ処理（`handleDuelEvent`）に流して吹き出し化。本文は決定的で「[デモ] <話者名>（発言 #N）: 『<テーマ>』について、…」。吹き出しは各参加者の名前・色（B側は右寄せ）。制限時間まで続く。
- 文字起こしの吹き出し化（`addDuelTranscript`）: `session.output_transcript.delta` のみで吹き出しを作る。話者（A/B）が切り替われば新しい吹き出し、同じ話者で直前 `end_ms` から次の `start_ms` まで 1500ms 以上なら新規、未満なら連結。`session.input_transcript.delta`（相手の声の文字起こし）は無視（重複吹き出しを作らない）。吹き出し番号は A/B を通した連番。
- 実接続（`startDuelReal` / `startDuelSession`）: `getUserMedia` は呼ばない。AudioContext を作り、セッションごとに `createMediaStreamDestination()` の（最初は無音の）ストリームを入力トラックとして `RTCPeerConnection` に追加（オファーに `m=audio` が含まれる）。データチャネル `oai-events` を作成 → オファー・ICE収集完了待ち（最大5秒）→ 各セッションが `POST https://api.openai.com/v1/live/sessions`（ちょうど計2回。`Authorization: Bearer <音声用キー>`、`Content-Type: application/json`）。ボディは `session.model`（音声モデル）/ `session.instructions`（その参加者の名前・性格/立場・議論相手・テーマ・ルール）/ `session.audio.output.voice`（参加者ごとの声）と `transport: {type:'webrtc', sdp}`。**最初の話者のセッションにだけ** `session.input = [{role:'user', content:'議論を始めましょう。テーマは『<テーマ>』です。…口火を切ってください。'}]` を付与（最初の話者を切り替えると入れ替わる）。`/v1/realtime` は不使用。
- 音声の相互接続: 各セッションの `ontrack` で届いた相手の出力音声を `MediaStreamAudioSourceNode` にし、(1) 相手セッションの入力用 destination（= 相手セッションが送信するトラック）、(2) `AudioContext.destination`（ユーザーのスピーカー）へ接続。Chromium で WebRTC の音声を Web Audio に流すために、受信ストリームは muted の `Audio` 要素にも接続。両POSTが成功してから両方のアンサーSDPを適用（片方失敗時に、もう一方の応答適用が先にエラーになって原因が隠れるのを防ぐ）。各セッションの `session.started` で個別に「会話中」になり、両方そろうと議論開始。
- エラー処理: Sprint 5 と同じ区分（401「APIキーが無効です」/ 429「レート制限に達しました」/ 5xx「サーバーエラー」/ ネットワーク失敗・タイムアウト「接続できません」/ SDP不正・`session.started` 15秒未達・WebRTC failed「接続に失敗しました」）を、`【<参加者名>（セッションA）】…` の接頭辞付きで `#duel-error` に表示。片側でエラーが起きたら進行中のPOST・両方のPC/データチャネル/AudioContext/入力トラックを解放して両方を「未接続」に戻し、「議論を開始」を再度押せる。`error` イベントは `injectEvent("B", {type:"error", error:{message}})` なども同様（「テストエラー」を含む表示、両方終了、吹き出しは残し履歴に保存）。`session.closed` は、通常時はどちらのセッションから来ても両方終了。
- 終了: 「停止」/ 制限時間（開始ボタンを押した時点から計測。`setTimeout` と1秒ごとの更新）で両セッションを終了。デモは即時に「未接続」。実接続は開いているデータチャネルへ `session.close` を送り、両方の `session.closed`（または3秒）を待ってから終了。制限時間の場合は「制限時間に達したため議論を終了しました」を状態表示とログに出す。いずれも、稼働中に1件でも吹き出しがあれば履歴に保存。
- 履歴・エクスポート: `type: 'duel'` の記録として保存。履歴一覧に「AI同士の音声議論」種別バッジ（`.h-type`）と参加者名・発言数を表示、クリックで元と同じ順序・本文・名前・色で再表示。Markdown（種別・声 `A（名前）=voice、B（…）`・音声モデル・参加者（A/B）・各発言 `### #N 話者名`）と JSON（`type: "duel"`, `typeLabel`, `voice.voices[]`, `messages[]`）に両参加者の発言が順に含まれ、APIキーは含まれない。既存の履歴形式とは後方互換。
- テスト用フック: `window.aiTalkArenaVoice.injectEvent(sessionKey, event)` を拡張。`"A"` / `"B"` は議論稼働中のみ有効（デモ・実接続とも。`true` を返し、非稼働時は `false`）、`"main"` は従来どおり Sprint 5 の音声対話用。最初の A/B 注入時にデモの自動再生を止め、現在の吹き出しを区切る（Sprint 5 と同じ方針）。`getDuelPhases()` も追加（`isActive()` / `getPhase()` は議論にも対応）。
- 追加対応（基準外）: Sprint 5 評価の所見「テキスト用キー未設定時、デモトグルが見た目ONでも音声用キーだけ設定すると実接続になり、見た目と挙動が食い違う」への対処として、設定画面のデモトグル直下に判定表示 `#demo-status` を追加。「テキスト会話: デモモード / APIモード（…）」「音声対話・AI同士の音声議論: 音声デモモード / 音声APIモード（…）」を、キー入力・トグル操作・保存・削除に追従してリアルタイム表示し、トグル表示と音声側の判定が食い違うときは `#demo-status-warn` に赤字で注意文を出す（例:「ON表示だがテキスト会話の判定。音声用キーがあるため音声は実接続。音声もデモにするにはチェックを外してからONに」）。トグル操作時のメッセージも「テキスト会話・音声機能とも…」に更新。Sprint 5 の判定ロジック・受け入れ基準は変更なし。
- README に「6. AI同士の音声議論（GPT-Live）」と「デモモードの判定について」を追記し、主な機能一覧にも1行追加。
- 動作確認（Playwright / Python、`file://`）:
  - デモ: 第3モード表示・テキスト操作の非表示、既定声 marin/cinder、制限時間 3、A/B同一参加者の option 無効化、テーマ空/同じ声のエラー（両方該当時は両メッセージ）、最初の話者=B で B→A→B の交互・色違い・[デモ]/名前/テーマ含有、外部リクエスト0件・`getUserMedia` 0回、稼働中の入力欄/開始ボタン無効、`injectEvent("A"/"B")` による名前別吹き出し・1500ms未満連結・`input_transcript` 無視、停止→両方「未接続」・3秒後も増えない・履歴保存/リロード後保持/再表示一致/MD・JSON、`error`（B）注入で「テストエラー」・両方未接続・再開始可、`session.closed`（A）注入で両方終了。
  - 時計進行（`page.clock`）: 1分でカウントダウン（残り00:27 など）、60秒で自動終了・「制限時間に達したため議論を終了しました」・履歴保存・以後吹き出し増加なし。
  - 実接続（`page.route` でモック、`getUserMedia` はスタブ）: POST がちょうど2回、ヘッダー、`session.model`/`instructions`（名前・性格・テーマ）/`voice`（別々）/`transport`（`webrtc`、`v=0`・`m=audio`）、`input` が最初の話者側のみ（A/B切替で入れ替わる）、`getUserMedia` 0回、401/429/503（A側・B側それぞれ）と `route.abort()` で参加者名・セッション付きの各エラー文言・両方「未接続」・再開始可、キー未設定+デモOFFのメッセージ（リクエストなし）。
  - 実WebRTCループバック（別ページでアンサー側を2本立てて `session.started` を返す）: 両セッションが「会話中」→ データチャネル経由の `output_transcript` が各参加者の吹き出しになる → 「停止」で両方へ `session.close` が送られ「未接続」・履歴保存まで確認。
  - 回帰: テキスト会話デモ（4ターン+まとめ）、Sprint 5 の音声デモ（あなた/AI-A の吹き出し・終了・履歴「音声対話」）、`injectEvent("A")` が音声対話のみ稼働時に `false`、設定の判定表示（キー入力・トグルに追従、食い違い時の警告）、3モードとも 375px で横スクロールなし。コンソールエラー0件。

## 自己評価 (Attempt 1)
- 基準1「モード切替・参加者A/B・声・最初の話者・制限時間・開始/停止・接続状態・残り時間」: 「AI同士の音声議論」ラジオで `#duel-controls` が表示され、基準に挙げられた全要素（参加者A/B選択、参加者ごとの声、最初の話者 A/B、制限時間 既定3・1〜30整数のみ、「議論を開始」「停止」、セッションA/B接続状態、残り時間）がある。同一参加者は option を無効化して選べない。
- 基準2「声の既定値が異なる・同じ声はエラー」: 既定 A=`marin`、B=`cinder`。同じ声で開始すると「参加者ごとに異なる声を選んでください」を表示し開始しない。
- 基準3「テーマ空はエラー」: 「テーマを入力してください」を表示し開始しない。
- 基準4「音声デモ」: 外部リクエスト0件・`getUserMedia` 0回。両セッションが「会話中」になり、最初の話者から A/B 交互に名前・色付きの吹き出し。本文は決定的で「[デモ]」・話者名・テーマを含む。
- 基準5「injectEvent A/B と input_transcript」: `injectEvent("A"|"B", output delta)` がそれぞれの名前の吹き出しに追加される。`input_transcript` は無視され吹き出しを作らない。
- 基準6「停止・履歴・エクスポート」: 停止で両方「未接続」、3秒後も増えない。「AI同士の音声議論」バッジ付きで履歴保存・リロード後保持・再表示、MD/JSON に両参加者の発言が順に入る。
- 基準7「制限時間で自動終了」: 1分でカウントダウンし、60秒経過（`page.clock` で確認）で両セッション終了・「制限時間に達したため議論を終了しました」表示・履歴保存。
- 基準8「実接続のPOST2回」: `page.route` で傍受し、POSTがちょうど2回、`Authorization: Bearer <音声用キー>`、`session.model`、`transport.type`=`webrtc`、`m=audio` を含むSDP、参加者ごとの `instructions`（名前・性格/立場・テーマ）と別々の `voice` を確認。
- 基準9「初期メッセージは最初の話者のみ」: `session.input`（テーマ含む）は最初の話者のセッションのボディにのみ付き、最初の話者を B にすると入れ替わる。
- 基準10「マイクを使わない」: 実接続フローでも `getUserMedia` は呼ばない（スタブで0回を確認）。入力トラックは Web Audio の出力ストリーム。
- 基準11「片側エラー」: A側/B側いずれかの 401/429/503 と `route.abort()` で、参加者名・セッション付きの日本語エラー、両方「未接続」、再開始可を確認。
- 基準12「error / session.closed の注入」: `injectEvent("B", error)` で「テストエラー」を含む表示、A・B両方終了、吹き出しは残り履歴に保存。`injectEvent("A", session.closed)` でも両方終了。
- 基準13「経過時間・概算料金・入力欄の無効化」: 稼働中は経過時間と概算料金（約$0.05/分 × 2 × 経過分）を表示し、開始ボタン・参加者・声・最初の話者・制限時間が無効。
- 基準14「回帰」: Sprint 5 の音声対話（デモ）とテキスト会話（デモ、4ターン+まとめ、履歴、375px）が従来どおり動作することを確認。
- 追加対応（デモ判定の見える化）: 設定画面の `#demo-status` で、テキスト会話と音声機能それぞれの現在の判定（デモ/実接続）を常時表示し、トグル表示と音声側の判定が食い違うときは警告を出す。Sprint 5 の基準（キー未設定ならデモ、トグル明示ONでデモ、明示OFFで実接続）は変更なし。
- 既知の制約・懸念点:
  - 実GPT-Live・実音声での動作は未検証。2セッション間の音声中継は Web Audio（`MediaStreamAudioSourceNode` → 相手側の `MediaStreamAudioDestinationNode`）の設計で、実際に相手の声が相手のセッションへ届くかの自動検証はできていない（ループバックで SDP/データチャネル/状態遷移のクライアント側ロジックのみ確認）。
  - `session.input` の各要素の形式（`{role:'user', content:'<文字列>'}`）は spec の記述（role は developer/user/assistant）に基づく推定。実APIが content を配列形式で要求する場合は調整が必要。また、初期入力だけで最初の話者が自動で話し始めるかは実API次第（ターン開始用のクライアントイベントは spec に無いため追加していない）。
  - 制限時間の計測は「議論を開始」を押した時点から（接続中も含む）。両POSTの成功を待ってからアンサーを適用するため、片方の応答が遅いと接続が遅れる。
  - 参加者A/Bの同一選択は「相手側で選択中の参加者の option を disabled」にして防ぐ。2人しかいない場合に A/B を入れ替えたいときは「最初の話者」や声の選択で調整する（選択欄の入れ替えはできない）。
  - デモでは `injectEvent("A"|"B")` の最初の注入でデモの自動再生が止まる（Sprint 5 と同じ方針）。
  - 議論の履歴の「声」は `voiceName` に `"marin / cinder"`（参加者A / B の順）で保存。
  - テーマ・参加者名などの入力欄が複数ラベルを持つため、`#duel-*` の id を使うのが確実（「声」の部分一致は Sprint 5 の `#voice-voice` とも重なる）。
- アプリの起動方法: ビルド不要。`D:\dev\conversation_api\index.html` をブラウザで直接開く（`file://`）、または `D:\dev\conversation_api` で `python -m http.server 8000` を実行して `http://localhost:8000/` を開く。AI同士の音声議論のデモは、音声用キー未設定のまま「利用モード」で「AI同士の音声議論」を選び、テーマを入力して「議論を開始」を押す。実接続の検証は、設定で音声用キーを保存して「デモモード」のチェックを外し（設定画面の判定表示で「音声APIモード」になっていることを確認）、`page.route('https://api.openai.com/v1/live/sessions', …)` でモックする（マイクは使わないので `getUserMedia` のスタブは不要）。

### 評価結果 (Attempt 1) — 2026-12-10
- 総合判定: PASS
- 検証方法: python -m http.server で配信し Playwright で操作。実APIは page.route でモック、getUserMedia はスタブで回数計測、制限時間は page.clock。
- 基準1（モード切替・A/B・声・最初の話者・制限時間・開始/停止・接続状態・残り時間）: PASS
- 基準2（声の既定値が異なる・同じ声はエラー）: PASS — A=marin、B=cinder
- 基準3（テーマ空はエラー）: PASS
- 基準4（音声デモ: 外部リクエスト0・getUserMedia 0・交互の吹き出し）: PASS
- 基準5（injectEvent A/B、input_transcript は吹き出しにしない、1500ms 閾値）: PASS
- 基準6（停止・履歴・エクスポート）: PASS
- 基準7（制限時間で自動終了）: PASS — 1分で 61 秒時点に両セッション終了・履歴保存
- 基準8（実接続 POST ちょうど2回、instructions/voice が別）: PASS
- 基準9（初期メッセージは最初の話者のみ）: PASS
- 基準10（マイクを使わない）: PASS
- 基準11（片側エラーで両方閉じる）: PASS — A/B 双方で 401/429/503/abort/不正SDP
- 基準12（error / session.closed 注入）: PASS
- 基準13（経過時間・概算料金・入力欄の無効化）: PASS
- 基準14（Sprint 1〜5 回帰・375px）: PASS
- FAILの詳細: なし
- 補足: #demo-status は追従し、トグル表示と音声判定の食い違い時は警告文を表示。実WebRTCでの実音声ルーティングは未検証（スコープ外）。
