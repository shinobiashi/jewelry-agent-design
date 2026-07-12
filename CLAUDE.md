# CLAUDE.md — Jewelry Concierge Agent

## プロジェクト概要

DevOps × AI Agent Hackathon (Findy × Google Cloud) 提出作品。
ネットショップ(WooCommerce)の商品情報を読み込み、ジュエリーのギフト相談・
提案・アップセルを行う接客AIエージェント。

- **提出締切**: 2026年7月12日(日) 23:59(メール連絡による延長後の期限)
- **提出方法**: ProtoPedia に作品提出 → Google Form で正式エントリー
- **必須要件**: Google Cloud(Gemini API 等)の活用。デプロイ・運用まで含む
  DevOpsサイクルが評価軸
- **SNS**: #findy_hackathon

## 最重要ドキュメント

実装前に必ず `docs/plan/jewelry-agent-design.md` を読むこと。
以下が全て定義済み:
- 会話フロー(7ステップ: ヒアリング → 意味付け → スタイル把握 →
  提案 → 3D表示 → アップセル → ギフトループ)
- Function Declarations 6本(JSON、Gemini API形式)。実装では
  UI連携用に offer_quick_replies / present_products、購入確定時の
  ギフトページ生成用に create_gift_page の3本を追加し、計9本
  (下記ディレクトリ構成参照)。追加分も設計docに1行追記済み
- システムプロンプト全文
- ギフトループ(受取人QR→リアクション回収)の設計とデータモデル

設計に疑義がある場合は実装を止めて確認する。勝手に設計変更しない。

## 技術スタック

| レイヤ | 技術 |
|---|---|
| エージェントAPI | Python 3.12 / FastAPI / google-genai SDK |
| LLM | Gemini API `gemini-flash-latest`(Function Calling + Vision) |
| 商品データ | ローカルJSON(WooCommerce Store API互換スキーマ、10点)※デモ用 |
| フロント | React 19 + TypeScript(strict) + Vite / @google/model-viewer |
| 3Dアセット | GLB一式(web/public/models/、スネークペンダント含む10種)。
|            | gltf-transformで圧縮済みを使用 |
| デプロイ | Cloud Run(API) + Cloud Run or Firebase Hosting(フロント) |
| CI/CD | GitHub Actions(lint → test → deploy) |
| ログ | Cloud Logging(function call・ギフトリアクションを構造化JSONでstdout出力) |

## ディレクトリ構成

```
/
├── CLAUDE.md
├── docs/plan/jewelry-agent-design.md   # 設計の正
├── api/                                # FastAPI
│   ├── main.py                         # エントリポイント(/chat, /gift-page/{id},
│   │                                   #  /gift-reaction)
│   ├── agent.py                        # Geminiエージェントループ
│   │                                   # (_sanitize_reply は複数の安全網を
│   │                                   #  兼ねるため削除・簡略化しないこと)
│   ├── config.py                       # 環境変数(pydantic-settings)
│   ├── gift_store.py                   # ギフトページの永続化(インメモリ+JSON、
│   │                                   #  gift_store.configure() でテスト時に差し替え可)
│   ├── logging_utils.py                # 構造化ログ(log_event、stdout JSON、M7)
│   ├── tools/                          # Function Calling実装(1ファイル1関数、計9本)
│   │   ├── set_customer_context.py
│   │   ├── lookup_gift_symbolism.py
│   │   ├── save_style_profile.py
│   │   ├── search_products.py
│   │   ├── present_products.py         # 設計docにない追加ツール(UI連携用)
│   │   ├── show_3d_model.py
│   │   ├── suggest_upsell.py
│   │   ├── offer_quick_replies.py      # 設計docにない追加ツール(UI連携用)
│   │   └── create_gift_page.py         # 設計docにない追加ツール(ギフトページ生成)
│   ├── data/
│   │   ├── products.json               # ダミーカタログ(10点)
│   │   ├── gift_symbolism.json         # 誕生石・記念年マスタ
│   │   └── gift_sessions.json          # ギフトページ永続化(実行時生成、gitignore対象)
│   ├── prompts/system.md               # システムプロンプト(設計docから転記)
│   └── tests/                          # ツール単体テスト + 統合テスト
│                                        # (統合テストは RUN_INTEGRATION=1
│                                        #  かつ GEMINI_API_KEY 設定時のみ実行。
│                                        #  デフォルト・CIではスキップ)
├── web/                                # React チャットUI(現状は App.tsx に集約、
│   └── src/                            # components/ 分割は未実施)
│       ├── App.tsx
│       ├── GiftPage.tsx                # /gift/:id 開封体験ページ(main.tsxで
│       │                               #  パス判定してルーティング、react-router未使用)
│       ├── api.ts
│       └── types.ts
│   └── public/
│       ├── images/products/            # 商品サムネイル画像
│       └── models/                     # GLB一式
└── .github/workflows/
```

## コーディング規約

- Python: ruff + type hints必須。ツール実装は「入力Pydanticモデル →
  純粋関数 → 出力dict」で統一し、単体テスト可能に保つ
- TypeScript: strict。APIレスポンス型は `web/src/types/api.ts` に集約
- Function Callingの宣言(JSON)と実装は必ず1:1対応。宣言の変更は
  設計docの更新とセットで行う
- コミット: Conventional Commits(feat/fix/docs/chore)
- 事実系データ(誕生石・記念年)はLLMに推測させない。必ず
  gift_symbolism.json 経由(設計原則「事実はマスタ、トークはLLM」)

## 開発コマンド

```bash
# API
cd api && uvicorn main:app --reload --port 8000
cd api && pytest
cd api && ruff check .

# Web
cd web && npm run dev
cd web && npm run build
```

## 環境変数

```
GEMINI_API_KEY=        # ローカルは .env、Cloud RunはSecret Manager
GCP_PROJECT_ID=
FRONTEND_BASE_URL=     # create_gift_page が発行する gift_url のベース。
                        # 本番はCI/CDでフロントのCloud Run URLを注入
```

`.env` は絶対にコミットしない。

## マイルストーン(残り2日)

### Day 1 (7/11)
- [x] M1: リポジトリ初期化 + データファイル(products.json / gift_symbolism.json)
- [x] M2: FastAPI + Geminiエージェントループ + ツール群(テキストのみで会話成立)
- [x] M3: 写真アップロード → save_style_profile(Vision)
- [x] M4: Reactチャット + クイックリプライ + ProductCard + 3Dビューア
- [x] M5: Cloud Runデプロイ + GitHub Actions CI/CD

### Day 2 (7/12)
- [x] M6: ギフトストーリーページ(QR → 選定理由 + 3D + 絵文字リアクション)
- [x] M7: Cloud Logging構造化ログ(function call・ギフトリアクションのトレース)
- [x] M8: デモシナリオ通し確認(下記) + 微調整
      (統合テスト139件 + 本番curl一気通貫 済み。詳細: docs/logs/final-check.md。
      chain_upgradeアップセルが金属色を無視するバグを発見・修正・再デプロイ済み)
- [ ] M9: ProtoPedia記事 + デモ動画(3分) + **昼までに一次提出**(再提出可)
- [ ] M10: 記事磨き込み → 最終提出 23:59まで

### デモシナリオ(M8で必ず通すこと)
「妻の誕生日(7月生まれ)、予算3万円」→ 誕生石ルビーの意味提示 →
手持ち写真からイエローゴールド華奢と判定 → スネークペンダント提案 →
3D表示 → チェーンのアップセル → 購入 → ギフトページQR → 😍リアクション

## やらないこと(スコープ外)

- 決済・在庫のリアルタイム連携(WooCommerce実接続はロードマップ扱い)
- 認証・マルチテナント
- ギフトループの2〜4(保証連携・暗黙シグナル・贈り主フォロー)は記事のみ
- 過剰なテストカバレッジ(ツール関数の単体テストのみでよい)

## 注意事項

- 締切優先。迷ったら「デモシナリオが通るか」で判断する
- 各マイルストーン完了時にコミット + 動作確認を挟む
- ProtoPedia記事は成果物の一部。実装と同格に扱う
