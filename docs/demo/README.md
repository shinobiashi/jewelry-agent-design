# デモ撮影用サンプル

M8検証時に本番環境へ実際に生成したギフトストーリーページのサンプルです。
撮影でQR読み取りシーンにそのまま使えます。

- ギフトページURL: https://jewelry-agent-web-561001346815.asia-northeast1.run.app/gift/a092218750c8
- QRコード画像: [gift-page-qr-sample.png](./gift-page-qr-sample.png)(450×450 PNG、API `create_gift_page` が返す `qr_code_data_uri` をデコードしたもの)
- 内容: 「誕生石ペンダント ルビー(7月)」+ K18アズキチェーンのアップセルセット、
  ギフトメッセージ「いつもありがとう。お誕生日おめでとう」、リアクション😍(love_it)登録済み

再生成する場合は `docs/logs/final-check.md` の curl 手順を参照。
