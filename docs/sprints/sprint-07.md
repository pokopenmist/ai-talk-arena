---
sprint: 7
status: pass
attempt: 1
max_attempts: 3
---

# Sprint 7: 資料の読み込みとスライドプレビュー

## 実装内容 (Attempt 1)
- 既存の単一ファイル `D:\dev\conversation_api\index.html` を拡張。「利用モード」に第4の選択肢「資料説明」(`#app-mode-doc`) を追加。選ぶと `#doc-controls`（左パネル）と `#doc-viewer`（右カラム「資料プレビュー」）を表示し、テキスト会話用の操作・テーマ欄・音声パネルは非表示。他のモードへ切り替えると資料説明のUIは非表示になる。
- 読み込みUI: 「資料ファイルを選択」ボタン `#doc-pick`（クリックで `input[type=file]#doc-file`、`accept=".pdf,.pptx,application/pdf,application/vnd...presentationml.presentation"` を開く。input は不可視だがDOM上に存在し `setInputFiles` 可）、ドロップ領域 `#doc-drop`（「ここにPDF/PPTXファイルをドラッグ&ドロップ」。`drop` イベントの `dataTransfer.files`/`items` から取得。クリック/Enterでもファイル選択を開く）、読み込み中表示 `#doc-loading`（「読み込み中…（ページ i / n を解析）」。完了で非表示）、エラー表示 `#doc-error`、資料情報 `#doc-info`（ファイル名・種別・「全N枚」）。
- 検証順序: サイズ(>30MB)→拡張子(`.ppt`→旧形式エラー、`.pdf`/`.pptx` 以外→「PDF または PPTX ファイルを選択してください」)→解析。メッセージ: 「ファイルサイズが大きすぎます（上限 30MB）」「旧形式（.ppt）には対応していません。.pptx で保存し直してください」「ファイルを読み込めませんでした（破損しているか、対応していない形式です）」。パスワード付きPDFは専用メッセージ。
- 読み込みを試みた時点で前の資料の表示（サムネイル・テキスト・情報）を完全に消す（失敗時も前の資料は残さない）。連続読み込み時は最新の要求のみ有効（古い要求の結果は破棄し pdf を destroy）。失敗後も続けて別ファイルを読み込める。
- PDF: pdf.js でページごとにテキスト抽出（`getTextContent`）とサムネイル描画（canvas、幅240px）。サムネイルは番号付きボタン `.doc-thumb[data-slide=n]`。1枚目を自動選択（`.selected` ハイライト）。大きい表示 `#doc-canvas` は、まずサムネイル拡大の仮画像を即時表示→高解像度で描画し直して差し替え（完了時 `#doc-main[data-rendered=n]`）。抽出テキストは `#doc-text`。テキストが無いページは「このスライドからはテキストを抽出できませんでした」（エラーにしない）。`isEvalSupported:false`（pdf.js 3.x の既知脆弱性対策）。
- PPTX: JSZip + DOMParser で `ppt/presentation.xml` の `sldIdLst` 順にスライドを取得し、タイトル(`ph type=title/ctrTitle`)・本文（その他の図形・表のテキスト。スライド番号/日付/フッター/AlternateContent の Fallback は除外）・ノート（`notesSlide`）を抽出。サムネイルは番号+タイトル+本文のテキストベース簡易プレビュー。選択スライドは `#doc-text` に「タイトル」「本文」「ノート」の見出し付きで表示（ノートが無いスライドではノート欄を出さない）。
- 解析ライブラリは `lib/` に固定バージョンで同梱し、必要になった時点で相対パスの `<script>` として遅延読み込み（外部CDN不使用）: `lib/pdfjs/pdf.min.js` / `lib/pdfjs/pdf.worker.min.js`（pdfjs-dist 3.11.174、Apache-2.0、`lib/pdfjs/LICENSE`）、`lib/pdfjs/cmaps/`・`standard_fonts/`（日本語PDF等で必要な時だけ取得）、`lib/jszip/jszip.min.js`（JSZip 3.10.1、`lib/jszip/LICENSE.markdown`）。ワーカー: http(s) では pdf.js の通常のWebワーカー、`file://` ではワーカー本体を通常スクリプトとして読み込み画面上のスレッドで処理するフォールバック。
- `tests/fixtures/` に6ファイルを作成: `sample.pdf`（3ページ。各ページ `FIXTURE-PDF-PAGE-n` と赤い四角／青い円+黄色い四角／緑の三角形+紫の帯）、`no-text.pdf`（図形のみ1ページ）、`sample.pptx`（3スライド、`FIXTURE-PPTX-TITLE-n` / `FIXTURE-PPTX-BODY-n`、スライド2のみノート `FIXTURE-PPTX-NOTE-2`。python-pptx で読めることを確認）、`legacy.ppt`（OLE2ヘッダーのバイナリ）、`broken.pdf`（sample.pdf の先頭180バイト）、`broken.pptx`（sample.pptx の先頭300バイト）。生成スクリプト `tests/fixtures/generate.js`（`node tests/fixtures/generate.js`、追加パッケージ不要）。
- レイアウト: 1280px は左に設定、右に資料プレビュー（サムネイル縦列+大きい表示+抽出テキスト）と会話ログ。375px ではサムネイルが横並びの領域内スクロールになり、ページ全体の横スクロールなし。
- README に「7. 資料説明」、機能一覧、ファイル構成（lib/・tests/fixtures）を追記。
- 動作確認（Playwright / Python、`file://` と `http://127.0.0.1:<port>/ai-talk-arena/` のサブパスの両方）: sample.pdf（全3枚・サムネイル3枚で内容が全て異なる・1枚目選択・サムネイル2クリックでテキスト/ハイライト/大きい画像が2ページ目に切替・画像データが異なる）、sample.pptx（簡易プレビュー・スライド2のみノート表示）、ドロップ(`DataTransfer`)、no-text.pdf、legacy.ppt / .txt / broken.pdf / broken.pptx / 30MB超 のエラー表示と、その後 sample.pdf の正常読み込み、置き換え（PDF→PPTX でPDFのサムネイル・テキストが消える）、読み込み中表示、他モードで非表示、375px 横スクロールなし。コンソールエラー・pageerror 0件。ネットワーク: ページ自身と `lib/` の GET のみ（POST/外部ホストなし）。回帰: テキスト会話デモ（4件・履歴保存）、音声対話デモ、モード切替。

## 自己評価 (Attempt 1)
- 基準1「利用モードに資料説明、ファイル入力とドロップ領域、他モードで非表示」: 上記のとおり実装し、各モード切替での表示/非表示を確認。
- 基準2「6つのフィクスチャ」: `tests/fixtures/` に存在。sample.pdf は3ページ・マーカー抽出可、sample.pptx は3スライド・ノートはスライド2のみ。
- 基準3〜4「PDFのファイル名・全3枚・サムネイル・選択切替」: 確認済み（サムネイル canvas は 240x180、3枚のデータURLが全て異なる）。
- 基準5「PPTXの簡易プレビューとノート」: 確認済み。ノートの無いスライドではノート欄自体を出さない。
- 基準6「ドロップ」: `DataTransfer` を用いた `drop` イベントで読み込めることを確認。
- 基準7〜9「no-text.pdf / 非対応形式 / 破損 / 30MB超」: 指定の趣旨のメッセージを表示し、スライドは読み込まれず、続けて sample.pdf が読み込める。30MBチェックは解析前（ファイルを読まずに `file.size` で判定）。
- 基準10「読み込み中表示・置き換え」: 「読み込み中…（ページ i / n を解析）」を表示し完了で消える。再読み込みは前の資料を完全に置換。
- 基準11「ネットワーク」: ページ自身と `lib/` 配下のGETのみ。同梱ライブラリは相対パス参照。
- 基準12「file:// とサブパス」: どちらも sample.pdf / sample.pptx が読み込め、コンソールエラーなし。
- 基準13「375px・回帰」: 横スクロールなし。Sprint 1〜6 の主要フロー（デモ）を再確認。
- 既知の制約・懸念点:
  - 失敗した読み込み（エラー）では、それまで表示していた資料も消える（「読み込みを試みた時点で置換」の方針）。
  - ライブラリは初回の資料読み込み時に遅延読み込みされる（`lib/` を欠いて配置するとライブラリ読み込みエラーを表示）。
  - `file://` ではワーカーを使わずメインスレッドで処理するため、大きいPDFでは読み込み中に画面が少し重くなる可能性がある。
  - PDFの全ページを読み込み時に解析・サムネイル化するため、ページ数が非常に多いPDFでは時間がかかる。
  - PPTXの読み順は図形の文書順（z順）で、見た目の位置順ではない。画像・図・グラフは表示しない（スコープ外）。
  - pdf.js は 3.11.174（クラシックスクリプト版が使える最終系列）を採用。`isEvalSupported:false` で既知の脆弱性を緩和している。技術選定理由: `file://` で ES モジュールが読めないため、UMD の通常スクリプトで読める版を選んだ。
- アプリの起動方法: ビルド不要。`D:\dev\conversation_api\index.html` をブラウザで直接開く（`file://`）、または `D:\dev\conversation_api` で `python -m http.server 8000` を実行して `http://localhost:8000/` を開く。「利用モード」で「資料説明」を選び、`tests/fixtures/` のファイルを読み込む。

### 評価結果 (Attempt 1) — 2026-12-10
- 総合判定: PASS
- 検証環境: python -m http.server（ルートとサブパス /ai-talk-arena/）+ Playwright MCP。file:// は Python Playwright の headless Chromium で確認。サーバーは停止済み。
- 基準1（「資料説明」モード、ファイル入力・ドロップ領域の表示/非表示）: PASS
- 基準2（tests/fixtures の6ファイルとマーカー）: PASS
- 基準3（sample.pdf: 全3枚・番号付きサムネイル・描画内容が異なる）: PASS
- 基準4（1枚目選択・大表示・抽出テキスト、サムネイル2で切替）: PASS
- 基準5（sample.pptx: 簡易プレビュー、ノートはスライド2のみ）: PASS
- 基準6（DataTransfer drop で読み込み）: PASS
- 基準7（no-text.pdf: テキストなし表示、エラーにならない）: PASS
- 基準8（legacy.ppt / .txt のエラー）: PASS
- 基準9（broken.pdf / broken.pptx のエラー後に正常読み込み）: PASS
- 基準10（30MB超のエラー）: PASS
- 基準11（読み込み中表示、再読み込みで完全置換）: PASS
- 基準12（外部ホスト・POST なし、同梱ライブラリの GET のみ、相対参照、LICENSE 同梱）: PASS
- 基準13（file:// とサブパスで動作、未処理エラーなし）: PASS
- 基準14（375px 横スクロールなし、Sprint 1〜6 回帰）: PASS
- FAILの詳細: なし
- 改善提案（合否に影響なし）: 読み込み失敗後に非表示の #doc-info に前資料の文言が残る。375px で資料説明モード時に参加者パネルがプレビューの上に出る。
