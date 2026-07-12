# M8 最終検証ログ (2026-07-12)

検証者: Claude Code / 実行環境: 本番 Cloud Run
- API: https://jewelry-agent-api-561001346815.asia-northeast1.run.app (revision `jewelry-agent-api-00006-l2d`)
- Web: https://jewelry-agent-web-561001346815.asia-northeast1.run.app (revision `jewelry-agent-web-00004-8n5`)
- デプロイ済みコミット: `bee022f` fix: match chain upgrade upsell to base product's metal color

## ① 統合テスト (RUN_INTEGRATION=1)

```
cd api && RUN_INTEGRATION=1 pytest
```

結果: **139 passed, 0 failed**(実 Gemini API 呼び出しを含む全テスト)。修正不要。

## ② 本番デモシナリオ curl 一気通貫

セッション: `demo-finalcheck-v2-1783850375`(1回目の `demo-finalcheck-*` セッションで
下記バグを発見・修正後、修正版で再実行したもの)

| # | ステップ | ユーザー発話 | 呼ばれたツール | 結果 |
|---|---|---|---|---|
| 1 | ヒアリング | 「妻の誕生日プレゼントを探しています。7月生まれです。予算は3万円くらいです。」 | `set_customer_context`, `lookup_gift_symbolism`, `offer_quick_replies` | 誕生石ルビー(7月・情熱/深い愛情)を提示。予算3万円・妻・誕生日を正しく記録 |
| 2 | スタイル把握(写真) | 手持ちジュエリー写真(`gold_ring.jpg`)を送信 | `save_style_profile`(source=photo, metal_color=yellow_gold), `search_products`, `present_products` | イエローゴールド・上品スタイルと判定。誕生石ペンダントルビー(id=2, ¥28,000)を本命提案 |
| 3 | 3D表示 | 「ルビーのペンダントが気に入りました。3Dで見せてください。」 | `show_3d_model` | `model_url=/models/birthstone-pendant-ruby.glb` を返却 |
| 4 | アップセル | 「これを購入します。チェーンをもう少しグレードアップしたいです。」 | `suggest_upsell`(chain_upgrade) | **修正後**: K18アズキチェーン(id=5, ¥12,000, yellow_gold)を提案。返信文言とツール結果が完全一致 |
| 5 | 購入確定・ギフトページ生成 | 「チェーンのグレードアップもお願いします。購入を確定します。ギフトメッセージは『いつもありがとう。お誕生日おめでとう』でお願いします。」 | `create_gift_page` | `gift_id=a092218750c8`、`gift_url`・QRコード(data URI, PNG)を返却 |
| 6 | ギフトページ取得 | `GET /gift-page/a092218750c8` | - | 200。`reason_text`・`buyer_message`・`glb_url` 等が期待通り格納 |
| 7 | フロントのギフトページ表示 | `GET /gift/a092218750c8`(Web) | - | 200 |
| 8 | リアクション送信 | `POST /gift-reaction` reaction_type=`love_it` | - | 200、`gift-page` の `reactions` に反映確認 |
| 9 | ログ記録確認 | Cloud Logging を `gift_id` で検索 | - | `tool_call`(create_gift_page)・`gift_reaction` の構造化ログを確認(下記④参照) |

**結論: 一気通貫でデモシナリオは全ステップ成功。**

### 発見した問題と修正

1回目の実行(修正前コミット `0f68ffb`)で、チェーンのアップセル (`suggest_upsell` upsell_type=`chain_upgrade`) が
**常に最高額のチェーンを金属色を無視して返す**バグを発見。
イエローゴールドのルビーペンダント(id=2)に対し、白系のベネチアンチェーン(id=6, ¥18,000)が返り、
モデルはそれを見て「同じイエローゴールドのK18アズキチェーン(¥12,000)」と、実際には返っていない
別商品の名称・価格を回答文中で語ってしまう食い違いが発生(ツール結果に基づかない発話 — 設計原則
「事実はマスタ、トークはLLM」への違反)。

- 修正: `api/tools/suggest_upsell.py` の `chain_upgrade` ソートを金属色一致を最優先にするよう変更
- テスト追加: `test_chain_upgrade_prefers_matching_metal_color_over_higher_price`
- 単体テスト136件・lint(ruff)通過を確認しコミット `bee022f` としてpush → CI/CD(GitHub Actions)で
  api/web ともに自動デプロイ完了(2026-07-12 09:57 UTC 完了)
- 修正版で②のシナリオを再実行し、ツール結果とAI発話の一致を確認済み(上表ステップ4)

## ③ ギフトストーリーページ サンプル生成

`docs/demo/` に保存(撮影用)。詳細は `docs/demo/README.md` 参照。

- URL: https://jewelry-agent-web-561001346815.asia-northeast1.run.app/gift/a092218750c8
- QR画像: `docs/demo/gift-page-qr-sample.png`

## ④ Cloud Logging 構造化ログ確認

`gift_id=a092218750c8` で検索し、`tool_call`(create_gift_page, latency_ms=73)と
`gift_reaction`(reaction_type=love_it)の両方が `resource.type=cloud_run_revision` /
`service_name=jewelry-agent-api` に構造化JSONで記録されていることを確認。
サンプルは `docs/demo/log-sample.md` 参照。

## 総合判定

- 統合テスト: 139 passed / 0 failed
- 本番デモシナリオ: 全9ステップ成功(バグ1件発見・修正・再デプロイ・再検証済み)
- ログ記録: function call トレース・ギフトリアクションともに Cloud Logging で確認可能

**→ 提出可**
