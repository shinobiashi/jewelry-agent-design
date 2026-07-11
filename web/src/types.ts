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

export interface ChatResponse {
  reply: string
  tool_events: ToolEvent[]
  quick_replies: string[] | null
  product_cards: ProductCard[] | null
  model_url: string | null
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  imagePreviewUrl?: string
  quickReplies?: string[] | null
  productCards?: ProductCard[] | null
  modelUrl?: string | null
}
