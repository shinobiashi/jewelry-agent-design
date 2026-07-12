export interface ProductPrice {
  price: string
  currency_symbol: string
}

export interface ProductImage {
  src: string
  alt: string
}

export interface ProductCard {
  id: number
  name: string
  short_description: string
  prices: ProductPrice
  images: ProductImage[]
  category: string
}

export interface ToolEvent {
  tool: string
  args: Record<string, unknown>
  result: Record<string, unknown>
  latency_ms: number
}

export interface GiftPageSummary {
  gift_id: string
  gift_url: string
  qr_code_data_uri: string
}

export interface ChatResponse {
  reply: string
  tool_events: ToolEvent[]
  quick_replies: string[] | null
  product_cards: ProductCard[] | null
  model_url: string | null
  gift_page: GiftPageSummary | null
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  imagePreviewUrl?: string
  quickReplies?: string[] | null
  productCards?: ProductCard[] | null
  modelUrl?: string | null
  giftPage?: GiftPageSummary | null
}

export type ReactionType = 'love_it' | 'happy' | 'size_concern'

export interface GiftPageReaction {
  reaction_type: ReactionType
  message: string | null
  reacted_at: number
}

export interface GiftPageRecord {
  gift_id: string
  product_id: number
  product_name: string
  product_image: string | null
  product_price: string
  glb_url: string | null
  reason_text: string
  reason_type: 'birthstone' | 'anniversary' | 'style_match' | 'other'
  buyer_message: string
  reactions: GiftPageReaction[]
}
