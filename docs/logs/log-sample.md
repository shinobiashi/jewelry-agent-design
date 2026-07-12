# Cloud Logging サンプル(function call トレース)

2026-07-12 の M8 本番デモ検証(`docs/logs/final-check.md`)で実際に
Cloud Logging(`run.googleapis.com/stdout`, `resource.type=cloud_run_revision`,
`service_name=jewelry-agent-api`)に記録された構造化ログの抜粋。
`api/logging_utils.py` の `log_event` が全 Function Calling 呼び出しを
`message: "tool_call"` として stdout に JSON 出力し、Cloud Run が自動収集している。

同一 `session_id` で1会話分のツール呼び出し(ヒアリング→スタイル把握→
アップセル→ギフトページ生成)を時系列に並べたもの。

## 1. ヒアリング: set_customer_context

```json
{
  "message": "tool_call",
  "tool": "set_customer_context",
  "session_id": "demo-finalcheck-v2-1783850375",
  "args": {
    "occasion": "gift_partner",
    "recipient_relation": "wife",
    "gift_reason": "birthday",
    "recipient_birth_month": 7,
    "budget_max_jpy": 30000
  },
  "error": null,
  "latency_ms": 0
}
```

## 2. 意味付け: lookup_gift_symbolism(事実はマスタ、トークはLLM)

```json
{
  "message": "tool_call",
  "tool": "lookup_gift_symbolism",
  "session_id": "demo-finalcheck-v2-1783850375",
  "args": { "gift_reason": "birthday", "birth_month": 7 },
  "error": null,
  "latency_ms": 3
}
```

## 3. スタイル把握(写真): save_style_profile

```json
{
  "message": "tool_call",
  "tool": "save_style_profile",
  "session_id": "demo-finalcheck-v2-1783850375",
  "args": {
    "source": "photo",
    "metal_color": "yellow_gold",
    "style": "classic_elegant",
    "motif": "geometric",
    "stone": "none",
    "size_impression": "medium",
    "confidence": 0.9
  },
  "error": null,
  "latency_ms": 0
}
```

## 4. アップセル: suggest_upsell

```json
{
  "message": "tool_call",
  "tool": "suggest_upsell",
  "session_id": "demo-finalcheck-v2-1783850375",
  "args": { "base_product_id": 2, "upsell_type": "chain_upgrade" },
  "error": null,
  "latency_ms": 0
}
```

## 5. 購入確定: create_gift_page

```json
{
  "message": "tool_call",
  "tool": "create_gift_page",
  "session_id": "demo-finalcheck-v2-1783850375",
  "gift_id": "a092218750c8",
  "reason_type": "birthstone",
  "args": {
    "product_id": 2,
    "reason_type": "birthstone",
    "reason_text": "お写真のイエローゴールドの指輪に調和する華奢なデザインに、7月の誕生石であるルビーをあしらったペンダントです。「深い愛情」という想いを込めて選ばれました。",
    "buyer_message": "いつもありがとう。お誕生日おめでとう"
  },
  "error": null,
  "latency_ms": 73
}
```

## 6. ギフトリアクション: gift_reaction(受取人側)

```json
{
  "message": "gift_reaction",
  "gift_id": "a092218750c8",
  "product_id": 2,
  "reason_type": "birthstone",
  "reaction_type": "love_it",
  "has_message": true
}
```

`gift_id` を突き合わせキーとして、`create_gift_page`(どの提案根拠 `reason_type` で
生成されたか)と `gift_reaction`(受取人の反応)をCloud Logging上で追跡できることが確認できる。
