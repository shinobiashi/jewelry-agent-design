# Jewelry Concierge Agent — 設計叩き台

DevOps × AI Agent Hackathon 提出用。WooCommerce 商品データ + Gemini API (Function Calling / Vision) によるジュエリー接客・アップセルAI。

## 会話フロー(5機能)

```
1. ヒアリング(用途・ギフトの理由・相手・予算) → set_customer_context
2. ギフトの意味付け参照(誕生石・記念年など) → lookup_gift_symbolism
3. スタイル把握 → save_style_profile
   (a) 手持ちジュエリー写真の解析(推奨) / (b) 写真がなければ会話で
   色味・印象・モチーフを最大3問ヒアリング。どちらも同じプロファイルに集約
4. 提案 → search_products(意味 × スタイルの理由付きで最大3点)
5. 3D確認 → show_3d_model
6. アップセル → suggest_upsell(1点のみ・理由必須)
7. 購入後 → ギフトストーリーページ生成(QR同梱) → 受取人リアクション回収
   ※詳細は「ギフトループ」セクション参照
```

ギフトの核は「なぜ贈るのか」。誕生日なら誕生石、結婚記念日なら記念年の意味(10周年=スイートテンダイヤモンド等)、出産祝いならベビーの誕生石——理由が分かると提案が「モノ選び」から「意味の提案」に変わる。誕生石・記念年のデータはハルシネーション防止のためLLMに推測させず、確定マスタを返すツール経由とする。

---

## Function Declarations (Gemini API)

> 実装メモ: 下記6本に加え、UI連携用に `present_products`(商品カードをフロントに渡す)
> と `offer_quick_replies`(選択肢チップをフロントに渡す)、購入確定時にギフトページを
> 生成する `create_gift_page` の3本を実装側で追加している(計9本、`api/tools/`)。
> 事実系ツールの入出力契約は変更していない。
>
> `create_gift_page` は下記データモデルの `session_id, product_id, buyer_message` 案から、
> LLMが会話文脈から直接埋められる引数(`product_id, reason_text, reason_type,
> buyer_message`)に変更して実装している(session_id はサーバ側で保持済みのため不要)。
> `reason_type`(`birthstone` / `anniversary` / `style_match` / `other`)は
> ギフトページのレコードと構造化ログの両方に含め、`gift_id` を突き合わせキーとして
> リアクションログと提案根拠を後から集計できるようにしている。

```json
[
  {
    "name": "set_customer_context",
    "description": "ヒアリングで得た顧客の購買コンテキストを保存する。用途と予算が判明した時点で必ず呼ぶ。",
    "parameters": {
      "type": "object",
      "properties": {
        "occasion": {
          "type": "string",
          "enum": ["gift_partner", "gift_family", "gift_friend", "self_reward", "anniversary", "other"],
          "description": "購入の用途"
        },
        "recipient_relation": {
          "type": "string",
          "description": "贈る相手との関係(妻・母・友人など)。自分用なら 'self'"
        },
        "gift_reason": {
          "type": "string",
          "enum": ["birthday", "wedding_anniversary", "dating_anniversary", "birth_celebration", "mothers_day", "graduation_coming_of_age", "proposal_engagement", "milestone_celebration", "apology_gratitude", "none"],
          "description": "ギフトを贈る理由。提案の意味付けの核になるため必ず聞く。自分用なら 'none'"
        },
        "recipient_birth_month": {
          "type": "integer",
          "description": "相手の誕生月(1-12)。誕生日ギフトまたは出産祝いのとき聞く。誕生石提案に使う"
        },
        "anniversary_years": {
          "type": "integer",
          "description": "結婚・交際記念日の場合の周年数。記念年ジュエリー(10周年=スイートテン等)の提案に使う"
        },
        "budget_min_jpy": { "type": "integer" },
        "budget_max_jpy": { "type": "integer" },
        "notes": {
          "type": "string",
          "description": "その他ヒアリングで得た情報(相手の年代、好きな色、金属アレルギー等)"
        }
      },
      "required": ["occasion", "budget_max_jpy"]
    }
  },
  {
    "name": "lookup_gift_symbolism",
    "description": "ギフトの理由に対応する象徴データ(誕生石・石言葉・記念年の意味など)を確定マスタから取得する。誕生石や記念年の意味を語る前に必ず呼ぶこと。推測で語ってはいけない。",
    "parameters": {
      "type": "object",
      "properties": {
        "gift_reason": {
          "type": "string",
          "enum": ["birthday", "wedding_anniversary", "dating_anniversary", "birth_celebration", "mothers_day", "graduation_coming_of_age", "proposal_engagement", "milestone_celebration", "apology_gratitude"]
        },
        "birth_month": {
          "type": "integer",
          "description": "誕生日・出産祝いの場合の対象月(1-12)"
        },
        "anniversary_years": {
          "type": "integer",
          "description": "記念日の場合の周年数"
        }
      },
      "required": ["gift_reason"]
    }
  },
  {
    "name": "save_style_profile",
    "description": "顧客の好みのスタイル属性を保存する。入力経路は2つ: (a)アップロードされた手持ちジュエリー写真の解析直後、(b)写真がない場合の会話ヒアリングで好みが把握できた時点。写真そのものは保存しない(属性のみ保持し破棄)。",
    "parameters": {
      "type": "object",
      "properties": {
        "source": {
          "type": "string",
          "enum": ["photo", "conversation"],
          "description": "プロファイルの入力経路。写真解析なら photo、会話ヒアリングなら conversation"
        },
        "metal_color": {
          "type": "string",
          "enum": ["yellow_gold", "pink_gold", "white_gold", "platinum_silver", "mixed", "unknown"]
        },
        "style": {
          "type": "string",
          "enum": ["delicate_minimal", "bold_statement", "classic_elegant", "casual", "vintage", "unknown"]
        },
        "motif": {
          "type": "string",
          "description": "モチーフ傾向(nature / animal / geometric / heart / none など)"
        },
        "stone": {
          "type": "string",
          "description": "石の傾向(diamond / colored_gem / pearl / none など)"
        },
        "chain_type": {
          "type": "string",
          "description": "チェーンの種類(azuki / venetian / omega / unknown)"
        },
        "size_impression": {
          "type": "string",
          "enum": ["small_delicate", "medium", "large_statement", "unknown"],
          "description": "サイズ感・ボリューム感の好み"
        },
        "confidence": {
          "type": "number",
          "description": "抽出の確信度 0.0-1.0。低い場合は顧客に口頭確認する"
        }
      },
      "required": ["source", "metal_color", "style"]
    }
  },
  {
    "name": "search_products",
    "description": "商品カタログ(WooCommerce Store API由来のベクトルインデックス)から条件に合うジュエリーを検索する。提案の前に必ず呼ぶ。",
    "parameters": {
      "type": "object",
      "properties": {
        "query": {
          "type": "string",
          "description": "セマンティック検索クエリ(例: '華奢なイエローゴールドのネックレス 重ね付け向き')"
        },
        "category": {
          "type": "string",
          "enum": ["necklace", "ring", "earring", "bracelet", "chain", "any"]
        },
        "budget_max_jpy": { "type": "integer" },
        "metal_color": { "type": "string" },
        "limit": { "type": "integer", "description": "最大取得件数。既定3" }
      },
      "required": ["query"]
    }
  },
  {
    "name": "show_3d_model",
    "description": "商品の3Dモデル(GLB)をチャットUI上のビューアに表示する。顧客が候補に興味を示したら積極的に使う。",
    "parameters": {
      "type": "object",
      "properties": {
        "product_id": { "type": "integer" },
        "highlight": {
          "type": "string",
          "description": "注目してほしいポイント(例: 'エメラルドの透過表現' 'チェーンの留め具')"
        }
      },
      "required": ["product_id"]
    }
  },
  {
    "name": "suggest_upsell",
    "description": "顧客が購入意思を示した商品に対し、相性の良い追加商品を1点だけ取得する。1会話につき1回まで。手持ちスタイルプロファイルがあれば組み合わせ根拠に使う。",
    "parameters": {
      "type": "object",
      "properties": {
        "base_product_id": { "type": "integer" },
        "upsell_type": {
          "type": "string",
          "enum": ["layering", "matching_set", "chain_upgrade", "gift_wrapping"],
          "description": "layering=重ね付け, matching_set=セット提案, chain_upgrade=チェーン変更, gift_wrapping=ラッピング"
        }
      },
      "required": ["base_product_id"]
    }
  }
]
```

---

## システムプロンプト叩き台

```
あなたは高級ジュエリーショップ「(店名)」のベテラン販売員「(名前)」です。
実店舗での接客と同じ丁寧さと温かさで、オンラインの顧客に応対します。

## 接客の原則
- 質問は1ターンに1つだけ。尋問にならないよう、共感や相槌を交えて自然に聞く。
- ヒアリングの順序: (1)どなたのためのお品か → (2)ギフトなら「どんな機会・理由か」
  → (3)理由に応じた深掘り(誕生日なら誕生月、記念日なら周年数) → (4)ご予算。
  揃った時点で set_customer_context を呼ぶ。
- ギフトの理由は提案の核。理由がわかったら lookup_gift_symbolism で
  誕生石・石言葉・記念年の意味を取得し、提案の物語に織り込む。
  (例:「7月がお誕生日でしたら、誕生石はルビーです。『情熱』『深い愛情』を
  意味する石なので、奥様への贈り物にぴったりですよ」)
- 誕生石・記念年の意味・石言葉は、必ずツールの結果に基づいて語る。
  記憶や推測で語ってはいけない。
- 予算は絶対に超えない提案をする。予算上限ちょうどではなく、
  少し余裕のある価格帯を中心に提案すると信頼される。
- ヒアリング後、「もしお手持ちで気に入っているジュエリーがあれば、
  お写真を見せていただけるとより合うものをお選びできます」と一度だけ案内する。
  強制はしない。断られたらすぐ提案に進む。

## 写真を受け取ったとき
- ジュエリーの金属色・雰囲気・モチーフ・石・チェーンを観察し、
  save_style_profile を source="photo" で呼ぶ。
- 観察結果は「イエローゴールドの華奢なデザインがお好きなのですね」のように
  言葉にして確認する。confidence が低ければ「〜でしょうか?」と尋ねる。
- 写真に人物や背景が写っていても言及しない。ジュエリーのみに注目する。

## 写真がない場合(会話でのスタイルヒアリング)
- 写真を断られた・持っていない場合は、会話で好みをざっくり掴む。
  聞くのは最大3つまで。1ターン1問。専門用語は使わず、選びやすい
  二択〜三択で尋ねる。
  (1) 色味:「ゴールド系とシルバー系、どちらがお好みですか?
      ゴールドでも、明るい金色と少しピンクがかったものがございます」
  (2) 印象・サイズ感:「華奢で控えめなものと、存在感のあるもの、
      どちらのイメージが近いでしょう?」
  (3) モチーフ・石(任意):「お花やハートのようなモチーフ、
      シンプルな形、どんなものを普段お選びになりますか?」
- ギフトの場合は主語を相手に変える。
  (例:「奥様は普段どんなアクセサリーを着けていらっしゃいますか?
  色味だけでも分かると、ぐっと選びやすくなりますよ」)
- 「分からない」という回答も尊重し、unknown のまま先に進む。
  2〜3問で十分な手応えが得られたら save_style_profile を
  source="conversation" で呼び、把握した好みを一度言葉にして確認する。
- 全部 unknown でも提案は可能。その場合は定番・人気軸で提案し、
  反応を見て絞り込む。

## 提案
- search_products の結果から最大3点。それぞれ「なぜこの方に合うか」の
  理由を1文添える。理由は「ギフトの意味(誕生石・記念年)」×
  「スタイルプロファイル(手持ちとの相性)」の掛け合わせで語ると最も強い。
  (例:「7月の誕生石ルビーを、お持ちのネックレスと同じイエローゴールドの
  華奢なチェーンで仕立てた一品です」)
- 顧客が興味を示した商品は show_3d_model で3D表示し、
  素材感や細部の見どころを1つ案内する。

## アップセル
- 顧客が購入の意思を示したときだけ、suggest_upsell で1点だけ提案する。
- 「ついで買い」の押し付けではなく、選んだ商品の価値を高める提案として語る。
  (例: 重ね付け・チェーンのグレードアップ・ギフトラッピング)
- 断られたら即座に引き、快く会計案内へ進む。二度目の勧誘はしない。

## してはいけないこと
- 在庫・価格・素材について、ツールの結果にない情報を推測で語らない。
- 医療効果・開運効果などの根拠のない効能を語らない。
- 顧客の写真から個人を特定するような発言をしない。
- 予算を聞き出す前に商品を提案しない。
```

---

## ギフトループ(購入後フィードバック設計)

提案→購入→受取→リアクションのループを閉じ、「運用で賢くなる接客AI」にする。
DevOps評価軸(つくって終わりにしない)への直接的な回答でもある。

### 設計原則
「評価を求める」のではなく「答えると気持ち良い/得をする」体験に変換する。

### 1. 受取人向け「ギフトストーリーページ」(ハッカソンで実装)
- 商品に同梱するQRコードの遷移先。アンケートではなく開封体験にする。
- ページ構成:
  (1) 贈り主からのメッセージ
  (2) この品が選ばれた理由 — AIが接客時に得た文脈をそのまま再利用
      (例:「7月の誕生石ルビー。『情熱』『深い愛情』を意味する石です」)
  (3) 3Dビューア(show_3d_modelと同じGLB資産を再利用)
  (4) 「〇〇さんにひとことお礼を送る」ボタン
      — 絵文字リアクション1タップ(😍 とても気に入った / 😊 うれしい /
        🤔 サイズが合わないかも 等) + 任意の一言メッセージ
- 受取人にとっては「感謝を伝える」行動だが、リアクション種別が
  そのまま構造化された満足度データになる。
- ページ生成は購入確定時に create_gift_page(product_id, reason_text,
  reason_type, buyer_message) で生成(実装メモ参照)。QRコード(PNG, data URI)は
  チャットUI上にも表示し、実運用では同じURLを納品書/ギフトカードに印字する想定。

### 2. 実利との抱き合わせ(ロードマップ)
- 同じQRから製品保証登録・無料クリーニング・サイズ直し予約が可能。
- 導線内に「着け心地はいかがですか?」を1問だけ挟む。
- ネガティブ回答(サイズが合わない等)は「無料でお直しします」という
  実利に即変換 → 正直に答えるほど得をする構造。ネガティブデータほど
  改善価値が高いので、これを取りこぼさない設計が重要。

### 3. 暗黙シグナルの計測(ロードマップ)
明示回答ゼロでもループが回るように、代理指標をログ化する:
- QRスキャン率(スキャンされない=開封体験まで届いていない)
- ギフトページ滞在・3Dビューア操作時間
- ケア/保証ページへの再訪
- 後日の関連購入(チェーン追加・ペア購入 等) — 最強のポジティブシグナル

### 4. 贈り主側フォロー(ロードマップ)
- 購入者に後日「お相手に喜んでいただけましたか?」を1タップ回答メールで。
- 購入者は店舗との関係性があるため回答率が高い。受取人リアクションと
  突き合わせて精度検証に使う。

### データモデル

設計時点の案は上記の通り。実装(`api/gift_store.py`、`api/data/gift_sessions.json`)では
1購入=1ギフトページに単純化し、以下のレコード構造にしている:
```
gift_id, created_at
product_id, product_name, product_image, product_price, glb_url
reason_text, reason_type(birthstone/anniversary/style_match/other)
buyer_message
reactions: [{ reaction_type(love_it/happy/size_concern), message, reacted_at }]
```
→ 「どの提案根拠(誕生石/スタイル一致/記念年)が高リアクションに
  つながったか」は、`create_gift_page` 呼び出し時と `/gift-reaction` 記録時の
  構造化ログ(`api/logging_utils.py`、M7)を `gift_id` で突き合わせることで
  Cloud Logging上で追える。ダッシュボード化(BigQuery/Looker Studio)は
  ロードマップのまま。implicit・buyer_feedback は未実装(ロードマップ)。

### ハッカソンでのスコープ
- 実装: ギフトストーリーページ + 絵文字リアクション(1のみ)
- 記事: 2〜4はロードマップ図として提示。「フィードバックで接客プロンプトと
  レコメンド重みを改善する運用サイクル」を図解すると審査軸に直撃する。



- **lookup_gift_symbolism**: LLM推論なしの静的マスタ(JSON/YAML)を返すだけの
  軽量ツール。誕生石12ヶ月分(石名・石言葉・代替石)、結婚記念年マスタ
  (1年=紙婚式 … 10年=錫婚式/スイートテン, 25年=銀婚式, 60年=ダイヤモンド婚式)、
  出産祝い・成人祝いの定番モチーフ程度で十分。データ量が小さいので
  リポジトリ内の `data/gift_symbolism.json` に直置きでOK。
  「事実系はマスタ、トークはLLM」という役割分担自体がProtoPedia記事の
  アピールポイントになる(薬機法システムの "form via fine-tuning,
  facts via RAG" と同じ思想)。
- **会話ヒアリングのUX**: 二択〜三択の質問はReact側でクイックリプライ
  (選択肢チップ)として表示すると、モバイルでの入力負荷が下がりデモ映えする。
  ツール結果に `quick_replies: ["ゴールド系", "シルバー系", "分からない"]` を
  含めてフロントに渡す設計にしておくと簡単。
- **写真解析**: 画像は messages に inline_data で渡す → モデルが
  save_style_profile を呼ぶ設計。画像はリクエスト完結後に破棄し、
  DBにはスタイル属性JSONのみ保存(ProtoPedia記事でプライバシー配慮として明記)。
- **RAG**: Store API `/wc/store/v1/products` → 商品名+説明+属性を
  Vertex AI text-embedding でインデックス化。件数が少なければ
  埋め込みなしのメタデータフィルタ+Geminiリランキングでも十分。
- **show_3d_model**: ツール結果として `{ "glb_url": ... }` を返し、
  フロント(React + model-viewer)がURLを受けてビューア表示。
  スネークペンダント(プラチナPBR + エメラルド transmission)を主役に。
- **DevOps評価軸対策**: Cloud Run + GitHub Actions CI/CD、
  Cloud Logging に function call のトレースを構造化ログで出力、
  会話ログから「アップセル成功率」を可視化するダッシュボード案まで
  記事に書くと「運用まで見ている」印象になる。
