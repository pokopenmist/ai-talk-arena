---
sprint: 18
status: in_progress
attempt: 1
max_attempts: 3
---

# Sprint 18: GPT-Live による音声通話（客役）

## 実装内容 (Attempt 1)
- 通話形態「あなたが客（音声・GPT-Live）」を有効化（`CC_FORMS` の `ready: true`）。選ぶと、オペレーターの声（`#cc-voice-op`、既定 `marin`）・担当者の声（`#cc-voice-agent`、既定 `cinder`。選択肢は既存と同じ `fillVoiceSelect`。相手の声の option を disabled にし、同じ声を選んでも元に戻す）、「マイクをミュート」ボタン（`#cc-voice-mute`）、接続状態（`#cc-voice-conn`）、判定役（`#cc-judge-role`）、経過時間（`#cc-voice-elapsed`）と「約$0.05/分」を表示。文字入力欄・「無言で返す」は非表示。
- 判定役の表（`ccVPlan`）: デモON、またはデモ未指定で音声に使えるキー（`liveKey`）なし → 音声デモ・デモ規則。デモ未指定/OFFでテキスト用キーあり＋音声に使えるキーあり → 実接続・テキストAPI（`getRunConfig` のプロバイダ・モデル）。テキスト用キーなし＋音声用キーあり → 実接続・OpenAI（音声用キー）（`https://api.openai.com/v1/chat/completions`、`gpt-6-luna`）。デモOFFで音声に使えるキーなし → 「音声用のOpenAI APIキーを設定してください…」を表示して開始せず（POST・`getUserMedia` なし）。通話前は現在の設定でなる見込みの判定役を表示し、開始後は開始時に決めたものを固定表示。
- 実接続（`ccVConnect`）: `getUserMedia` を1回（既存の `getMicStream`）→ `/v1/live/sessions` へ POST 1回（`createLiveSession` 再利用、`transport.type: "webrtc"`）。`session.instructions` はオペレーター名・状況・確認項目（記録値付き）・照合用データ・カスハラ方針・「照合用データを客に教えない」を含み、`<call_status>` の合図は求めない（`ccBuildOperatorVoiceSystem`）。`audio.output.voice` はオペレーターの声。マイクの MediaStream は通話で1つ共有（転送後の担当者セッションにも同じトラックを使う）。
- テスト用フック: `aiTalkArenaVoice.injectEvent / getSentEvents / setDemoOptions` をセッションキー `cc` / `cc-agent` に対応（稼働中でなければ `injectEvent` は `false`）。デモでも注入してもデモの擬似応答は止まらない。`silent` は挨拶を含む擬似 output を止める（デモ判定は動く）。`getState().judgeSeq` は音声の判定リクエストの最新連番。
- 文字起こし（`ccVTranscript`）: `input_transcript.delta` は「あなた（客）」、`output_transcript.delta` はオペレーター名（担当者セッションなら担当者名）の吹き出し。Sprint 5 と同じ区切り規則（話者切替、直前 `end_ms` から 1500ms 以上）。オペレーター・担当者の文字起こしは、デルタごとに累積文を再度伏せ字（`ccMask`）にしてから表示・履歴に保存（元の文字列は保存しない）。伏せたら注記「客がまだ伝えていない記録の値を伏せました」。
- 判定の同期（実接続）: 最後の `output_transcript.delta` から2000ms で判定リクエストを1回送る（`ccVJudgeFire`）。リクエストには確認項目・照合用データ・文字起こし（「お客様:」「オペレーター（名前）:」）と `<call_status>` の合図だけを返す旨を含める。連番 `judgeSeq` を付け、最新連番の応答だけ反映（`inflight` が一致しなければ破棄）。2000ms 前の客の `input_transcript.delta` で予約を取消（リクエストなし、連番も進めない）、待機中に新しい output が来れば数え直し、応答待ちの間に次の発話が始まれば待っている判定を破棄。失敗（HTTPエラー・合図なし・壊れた合図）は状態を変えず注記「判定に失敗しました（次の発話で判定し直します）」（再試行ボタンなし）。結果の確定後は一切判定しない。反映規則（転送条件・終了の根拠・警告段階・応答上限・handoff/reason の伏せ字）は Sprint 14 の `ccApplyOperator` と同じ（`ccVApplyJudge`）。
- 判定（デモ規則）: 客の発話の区切り（input の後に output が来たとき、または最後の input から1500ms）ごとに Sprint 13 の `ccJudge` を適用し、決定的な擬似応答（0.2〜1.5秒の擬似待ち後に1回の output delta）を返す。外部へは何も送らない。
- 終話・転送: 結果が `end` → `session.instructions.append`（終話の挨拶を指示）を記録し、発話の完了（最後の output から2000ms）または15秒後に `session.close`、マイクのトラックを停止し「未接続」。`transfer` → 転送の案内を指示する append → `session.close`（オペレーター）→ 担当者用の2回目の POST（担当者の名前・人物像・引継ぎメモ・担当者の声）／デモでは擬似の担当者セッション（挨拶に「[デモ]」と担当者名）。担当者の発話・`session.started` で状態「担当者対応中」。転送は1回だけ、担当者 POST も1回だけ。
- 「電話を切る」: 全セッションへ `session.close`（`session.closed` が来なくても5秒、デモは0.4秒で「未接続」）、マイクを即停止、送信中の判定リクエストを破棄・中止、結果確定（未確定なら「未判定（お客様が終話）」）。通話中は他モード・設定・声の変更を無効化（`cc.active` で既存のロックに乗る）。
- エラー（`ccVFail`）: `NotAllowedError` →「マイクの使用が許可されていません」、POST なし。POST 401/429/5xx・abort、`session.closed` の予期せぬ注入、`error` イベント、WebRTC 失敗は Sprint 5 と同じ日本語メッセージ。結果が未確定なら新しい `noneReason: 'disconnect'`（「未判定（接続が切れました）」。マイク失敗は `'mic'`）、確定後は確定した結果のまま「終話」。いずれもマイクのトラックは `ended`。何も話さないまま失敗した通話は履歴に保存しない。
- ミュート: 稼働中のセッションへ `session.input_audio.mute` / `unmute` を送り（`getSentEvents` で確認可）、トラックの `enabled` も切替。ボタン表示は「マイクをミュート」⇔「マイクをミュート解除」、ミュート中表示あり。
- 履歴・エクスポート: 種別 `callcenter`・通話形態「あなたが客（音声・GPT-Live）」で保存。`cc.voice = { opVoice, agentVoice, judge }`（実際に使った声。ChatGPT の声が拒否されて代替された場合は代替後）を保存し、再表示（シナリオ欄に「使用した声」「判定役」、声の選択欄・判定役表示にも反映）と Markdown（使用した声・判定役）・JSON（`voices`、`judge`、`judgeLabel`）に含める。音声データ・APIキー・記録値は含まない。`sanitizeCcRecord` に `voice` と新しい `noneReason` を追加。
- `createLiveSession` に、代替の声の通知先を差し替えられる `vs.notice` を追加（既存の呼び出しは従来どおり `addNotice`）。README のコールセンターの節に音声通話を追記。

## 自己評価 (Attempt 1)
- 基準1（形態を選ぶと声の選択欄ほか表示、入力欄なし）: `#cc-voice-op`=marin、`#cc-voice-agent`=cinder、同じ声は disabled/元に戻る、ミュートボタン・接続状態・判定役・経過時間・「約$0.05/分」を表示、`#cc-input` と「無言で返す」は非表示（t18.py 検証済み）。
- 基準2（判定役の表の各行）: 5行すべてを Playwright で確認。デモON／自動+Anthropic のみは音声デモ・デモ規則で外部リクエスト0・`getUserMedia` 0。OpenAI公式テキスト用キーのみ（音声用キー空）は実接続・テキストAPI・POST の Authorization がそのテキスト用キー。デモOFFでキーなし（Anthropic のみ含む）は「音声用のOpenAI APIキーを設定してください」で POST・`getUserMedia` なし。
- 基準3（実接続のボディ）: `getUserMedia` 1回、POST 1回、`transport.type: "webrtc"`、`/v1/live/sessions` のみ、instructions に各要素を含み `call_status`・「合図」を含まない、voice=operator の声。（RTCPeerConnection とデータチャネルは Playwright でスタブ化。）
- 基準4（注入の表示）: 「あなた（客）」とオペレーター名の吹き出し、区切り規則は Sprint 5 と同じ実装。
- 基準5（API判定）: 2000ms 後に1回、リクエストに確認項目・照合用データ・客/オペレーター区別付き文字起こし・`<call_status>` を含む。「OpenAI（音声用キー）」は `https://api.openai.com/v1/chat/completions`・`Bearer <音声用キー>`・`gpt-6-luna`。
- 基準6（判定の同期）: 連番（#1 保留中に新発話→#2、#1 の応答を後から返しても捨てられる）、予約取消（1000ms 後の客発話で請求なし・連番増えず、次のオペレーター発話で1回だけ、文字起こしに客発話を含む）、失敗（500／合図なし）で注記と再判定、確定後の判定ゼロ、transfer 2回でも担当者 POST は1回、handoff/reason/オペレーター吹き出しの伏せ字を検証（t18.py / t18b.py）。
- 基準7（デモ規則）: 区切りごとに `ccJudge`。「苦情対応」の入力列で全項目 ok→転送。リクエストなし。
- 基準8・9（終了・転送）: end は終話の挨拶 append→発話完了（または15秒）→`session.close`→未接続・結果表示・トラック `ended`。transfer は append→`session.close`→引継ぎメモ→2回目の POST（担当者の名前・人物像・引継ぎ・担当者の声）→担当者吹き出し→「担当者対応中」→「電話を切る」で担当者セッションも閉じて「終話」・トラック停止。
- 基準10（音声デモ）: `api.openai.com` 等へのリクエストなし、`getUserMedia` なし、「接続済み（デモ）」、「[デモ]」＋オペレーター名の挨拶、注入しても擬似応答は止まらない、「苦情対応」入力列で転送して担当者の挨拶（「[デモ]」＋担当者名）。
- 基準11（silent）: オペレーター挨拶なし・デモ規則での判定は動く・`cc-agent` も同様。稼働していないときの `injectEvent("cc")` は `false`。
- 基準12（ロックと終話）: 通話中は形態・声・モードが無効。「電話を切る」で `session.close`、5秒以内に closed が来なくても未接続、トラック停止、保留中の判定応答は無視、未判定（お客様が終話）。
- 基準13（エラー）: マイク拒否、POST 401/429/503/abort、終話操作によらない `session.closed`（未確定→未判定（接続が切れました）、担当者対応中→転送のまま終話）、いずれもトラック `ended`。
- 基準14（ミュート）・基準15（自作シナリオ）: 会員番号〔M-777〕＋ご用件の自作シナリオで3発言の注入により自作担当者に転送、擬似挨拶に自作担当者名。基準16（履歴）: 再表示・Markdown・JSON に声と判定役を含むことを確認。
- 回帰: Sprint 13（5プリセット）、14（94項目）、15（52項目）、16（71項目）、17（74項目）、既存の音声・議論・テキスト・375px のスクリプトを実行し、新規の失敗なし。新規テスト t18.py（163項目）と t18b.py（37項目）はすべて PASS（スクリプトはリポジトリ外）。
- 既知の制約・懸念点:
  - 実接続の通信（WebRTC・データチャネル）は実APIを呼ばない方針のためスタブで検証しており、実機の GPT-Live での挙動（通話の最初に自分から挨拶するか等）は未確認。そのため `session.started` 後に挨拶を促す `session.instructions.append` を実接続のみ送る（デモでは送らない）。
  - 通話が「通話終了」で確定しても、既存のテキスト通話と同様に「電話を切る」を押すまで通話中（状態「通話終了」）のまま。セッションとマイクは終話の挨拶後に閉じる。
  - 音声デモの擬似応答は1回の delta（擬似待ち 0.2〜1.5 秒後）として流す。
  - 担当者対応後の客の発話（`cc-agent` への `input_transcript`）は、デモでは区切りごとに擬似応答を返し、実接続では判定しない。
  - 声の選択は設定に保存しない（通話ごとに既定が戻る）。
- アプリの起動方法: 静的ファイルのみ。`D:\dev\conversation_api` で `python -m http.server 8765` を起動し（評価用サーバー `http://127.0.0.1:8765/` が起動済み）、`http://127.0.0.1:8765/index.html` を開く。「利用モード」で「コールセンター」→「通話形態」で「あなたが客（音声・GPT-Live）」→「通話を開始」。音声デモは設定のデモモードON（またはAPIキー未設定）で、実接続は「設定」で音声用 OpenAI APIキー（デモOFF）を保存して使う（ブラウザのマイク許可が必要）。
