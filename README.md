# Jewelry Concierge Agent

ジュエリーのギフト選びに寄り添う接客AIエージェント。誕生石・記念年といった
「贈る理由」の意味付けと、手持ちジュエリー写真からのスタイル把握を掛け合わせ、
プロの販売員のように商品を提案し、購入後は受取人向けの「ギフトストーリーページ」で
リアクションまで回収する。DevOps × AI Agent Hackathon (Findy × Google Cloud) 提出作品。

## デモ・本番URL

| | URL |
|---|---|
| フロント(チャットUI) | https://jewelry-agent-web-561001346815.asia-northeast1.run.app |
| API | https://jewelry-agent-api-561001346815.asia-northeast1.run.app |

デモシナリオの一気通貫検証ログ: [`docs/logs/final-check.md`](docs/logs/final-check.md)

## アーキテクチャ

```mermaid
flowchart LR
    subgraph Client
        Web["React 19 + TypeScript<br/>@google/model-viewer"]
    end

    subgraph "Cloud Run (asia-northeast1)"
        API["FastAPI (Python 3.12)<br/>agent.py: Gemini会話ループ"]
    end

    Gemini["Gemini API<br/>gemini-flash-latest<br/>Function Calling + Vision"]

    subgraph "Function Calling Tools (9本)"
        T1[set_customer_context]
        T2[lookup_gift_symbolism]
        T3[save_style_profile]
        T4[search_products]
        T5[present_products]
        T6[show_3d_model]
        T7[suggest_upsell]
        T8[offer_quick_replies]
        T9[create_gift_page]
    end

    Data[("data/products.json<br/>data/gift_symbolism.json<br/>data/gift_sessions.json")]

    Web -- "POST /chat (text/image)" --> API
    API -- "Function Calling" --> Gemini
    Gemini -. tool calls .-> T1 & T2 & T3 & T4 & T5 & T6 & T7 & T8 & T9
    T1 & T2 & T3 & T4 & T5 & T6 & T7 & T9 --> Data
    API -- "structured JSON logs" --> Logging["Cloud Logging<br/>(function call trace)"]

    Recipient["受取人(QR)"] -- "GET /gift/:id" --> Web
    Web -- "GET /gift-page/:id<br/>POST /gift-reaction" --> API
```

### ギフトループ

```mermaid
sequenceDiagram
    participant Buyer as 購入者
    participant Agent as チャットAI
    participant API as API (create_gift_page)
    participant Recipient as 受取人

    Buyer->>Agent: 購入確定 + ギフトメッセージ
    Agent->>API: create_gift_page(product_id, reason_text, reason_type, buyer_message)
    API-->>Buyer: gift_url + QRコード
    Note over Buyer,Recipient: 商品に同梱・またはその場で提示
    Recipient->>API: QR読み取り → GET /gift-page/:id
    API-->>Recipient: 選定理由(誕生石/記念年の意味) + 3Dビューア + メッセージ
    Recipient->>API: POST /gift-reaction (絵文字1タップ)
    API-->>API: 構造化ログ出力 (gift_id で提案根拠と突き合わせ可能)
```

## 主要な設計判断

1. **事実はマスタ、トークはLLM** — 誕生石の意味や結婚記念年(10周年=スイートテン等)を
   LLMに推測させず、`data/gift_symbolism.json` という確定マスタから `lookup_gift_symbolism`
   経由でのみ取得させる。ハルシネーション防止と、接客トークの自然さを両立させる設計。
2. **誕生石優先のヒアリング設計** — 「なぜ贈るのか」を最初に聞き出し
   (`set_customer_context` の `gift_reason`)、理由に応じた深掘り(誕生日なら誕生月)を
   1ターン1問で行うことで、提案が「モノ選び」ではなく「意味の提案」になるようにしている。
3. **ギフトループ(購入後フィードバック)** — 満足度調査としてではなく、受取人にとって
   「感謝を伝える」体験(絵文字リアクション1タップ)に変換することで、正直な反応を
   構造化データとして回収する。`gift_id` を突き合わせキーに、Cloud Logging上で
   どの提案根拠(誕生石/スタイル一致など)が高リアクションに繋がったかを追跡できる。

設計の詳細は [`docs/plan/jewelry-agent-design.md`](docs/plan/jewelry-agent-design.md) を参照。

## 技術スタック

| レイヤ | 技術 |
|---|---|
| エージェントAPI | Python 3.12 / FastAPI / google-genai SDK |
| LLM | Gemini API `gemini-flash-latest`(Function Calling + Vision) |
| 商品データ | ローカルJSON(WooCommerce Store API互換スキーマ、10点、デモ用) |
| フロント | React 19 + TypeScript(strict) + Vite / @google/model-viewer |
| デプロイ | Cloud Run(API・フロントとも) |
| CI/CD | GitHub Actions(lint → test → deploy、`main` push で自動デプロイ) |
| ログ | Cloud Logging(function call・ギフトリアクションを構造化JSONでstdout出力) |

3Dモデル(GLB)と商品画像(SVGベースで生成)はすべて本プロジェクトのために自作したものです。

## セットアップ

```bash
# API
cd api
cp .env.example .env   # GEMINI_API_KEY を設定
uvicorn main:app --reload --port 8000
pytest                              # 単体テスト
RUN_INTEGRATION=1 pytest            # 実Gemini APIを叩く統合テスト(要 GEMINI_API_KEY)
ruff check .

# Web
cd web
cp .env.example .env   # VITE_API_BASE_URL を設定
npm install
npm run dev
npm run build
```

### 環境変数

```
# api/.env
GEMINI_API_KEY=        # ローカルは .env、Cloud RunはSecret Manager
GEMINI_MODEL=gemini-flash-latest
CORS_ORIGINS=http://localhost:5173
FRONTEND_BASE_URL=     # create_gift_page が発行する gift_url のベースURL

# web/.env
VITE_API_BASE_URL=http://localhost:8000
```

`.env` はコミットしないでください。

## ディレクトリ構成

```
/
├── docs/plan/jewelry-agent-design.md   # 設計ドキュメント(設計の正)
├── docs/logs/                          # M8 最終検証ログ・ログサンプル
├── docs/demo/                          # デモ撮影用サンプル(ギフトページ・QR)
├── api/                                # FastAPI(main.py, agent.py, tools/ など)
├── web/                                # React チャットUI
└── .github/workflows/                  # CI/CD (lint → test → deploy)
```

## ライセンス

MIT License。詳細は [`LICENSE`](LICENSE) を参照。
