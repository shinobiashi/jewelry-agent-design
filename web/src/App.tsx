import { useCallback, useEffect, useRef, useState } from 'react'
import '@google/model-viewer'
import ReactMarkdown from 'react-markdown'
import remarkBreaks from 'remark-breaks'
import remarkCjkFriendly from 'remark-cjk-friendly'
import remarkGfm from 'remark-gfm'
import './App.css'
import { postChat } from './api'
import type { ChatMessage, ProductCard } from './types'

function ExternalLink({
  href,
  children,
}: {
  href?: string
  children?: React.ReactNode
}) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  )
}

function createId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

const NEAR_BOTTOM_THRESHOLD = 150

function formatPrice(product: ProductCard): string {
  const amount = Number.parseInt(product.prices.price, 10)
  return `${product.prices.currency_symbol}${amount.toLocaleString('ja-JP')}`
}

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const result = reader.result as string
      resolve(result.split(',')[1] ?? '')
    }
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}

function ProductCards({
  products,
  onImageLoad,
}: {
  products: ProductCard[]
  onImageLoad: () => void
}) {
  return (
    <div className="product-cards">
      {products.map((product) => (
        <div className="product-card" key={product.id}>
          {product.images[0] && (
            <img
              className="product-card-image"
              src={product.images[0].src}
              alt={product.images[0].alt}
              onLoad={onImageLoad}
              onError={(e) => {
                e.currentTarget.style.display = 'none'
              }}
            />
          )}
          <div className="product-card-body">
            <p className="product-card-name">{product.name}</p>
            <p className="product-card-price">{formatPrice(product)}</p>
          </div>
        </div>
      ))}
    </div>
  )
}

function GiftPageCard({ giftPage }: { giftPage: NonNullable<ChatMessage['giftPage']> }) {
  return (
    <div className="gift-page-share-card">
      <img className="gift-page-share-qr" src={giftPage.qr_code_data_uri} alt="ギフトページのQRコード" />
      <div className="gift-page-share-body">
        <p className="gift-page-share-title">ギフトページを発行しました</p>
        <a className="gift-page-share-link" href={giftPage.gift_url} target="_blank" rel="noopener noreferrer">
          {giftPage.gift_url}
        </a>
      </div>
    </div>
  )
}

function AssistantMessage({
  message,
  onContentLoaded,
}: {
  message: ChatMessage
  onContentLoaded: () => void
}) {
  const modelRef = useRef<HTMLElement>(null)

  useEffect(() => {
    const el = modelRef.current
    if (!el) return
    el.addEventListener('load', onContentLoaded)
    return () => el.removeEventListener('load', onContentLoaded)
  }, [message.modelUrl, onContentLoaded])

  return (
    <div className="message assistant">
      <div className="bubble">
        <div className="bubble-text markdown-body">
          <ReactMarkdown
            remarkPlugins={[remarkGfm, remarkCjkFriendly, remarkBreaks]}
            components={{ a: ExternalLink }}
          >
            {message.text}
          </ReactMarkdown>
        </div>
      </div>
      {message.productCards && message.productCards.length > 0 && (
        <ProductCards products={message.productCards} onImageLoad={onContentLoaded} />
      )}
      {message.giftPage && <GiftPageCard giftPage={message.giftPage} />}
      {message.modelUrl && (
        <model-viewer
          ref={modelRef}
          className="model-viewer"
          src={message.modelUrl}
          alt="商品の3Dモデル"
          camera-controls
          auto-rotate
          camera-orbit="0deg 75deg 105%"
          exposure="1.2"
          shadow-intensity="1"
          environment-image="neutral"
        />
      )}
    </div>
  )
}

export default function App() {
  const sessionId = useRef(createId())
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: createId(),
      role: 'assistant',
      text: 'いらっしゃいませ。本日はどのようなジュエリーをお探しでしょうか?',
    },
  ])
  const [input, setInput] = useState('')
  const [pendingImage, setPendingImage] = useState<{ file: File; previewUrl: string } | null>(
    null,
  )
  const [isSending, setIsSending] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const messagesContainerRef = useRef<HTMLDivElement>(null)
  const bottomAnchorRef = useRef<HTMLDivElement>(null)
  const isNearBottomRef = useRef(true)
  const forceScrollRef = useRef(false)

  function scrollToBottom() {
    bottomAnchorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }

  function handleMessagesScroll() {
    const el = messagesContainerRef.current
    if (!el) return
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
    isNearBottomRef.current = distanceFromBottom <= NEAR_BOTTOM_THRESHOLD
  }

  const handleContentLoaded = useCallback(() => {
    if (isNearBottomRef.current) {
      scrollToBottom()
    }
  }, [])

  useEffect(() => {
    if (forceScrollRef.current) {
      forceScrollRef.current = false
      isNearBottomRef.current = true
      scrollToBottom()
      return
    }
    if (isNearBottomRef.current) {
      scrollToBottom()
    }
  }, [messages, isSending])

  async function sendMessage(text: string) {
    const trimmed = text.trim()
    if (!trimmed && !pendingImage) return

    const imageBase64 = pendingImage ? await fileToBase64(pendingImage.file) : undefined

    forceScrollRef.current = true
    setMessages((prev) => [
      ...prev,
      {
        id: createId(),
        role: 'user',
        text: trimmed,
        imagePreviewUrl: pendingImage?.previewUrl,
      },
    ])
    setInput('')
    setPendingImage(null)
    setIsSending(true)

    try {
      const response = await postChat(sessionId.current, trimmed, imageBase64)
      setMessages((prev) => [
        ...prev,
        {
          id: createId(),
          role: 'assistant',
          text: response.reply,
          quickReplies: response.quick_replies,
          productCards: response.product_cards,
          modelUrl: response.model_url,
          giftPage: response.gift_page,
        },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: createId(),
          role: 'assistant',
          text: '申し訳ございません、通信エラーが発生しました。もう一度お試しください。',
        },
      ])
    } finally {
      setIsSending(false)
    }
  }

  function handleImageSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setPendingImage({ file, previewUrl: URL.createObjectURL(file) })
    e.target.value = ''
  }

  const lastMessage = messages[messages.length - 1]
  const showQuickReplies =
    !isSending &&
    lastMessage?.role === 'assistant' &&
    !!lastMessage.quickReplies &&
    lastMessage.quickReplies.length > 0

  return (
    <div className="chat-app">
      <header className="chat-header">
        <h1>ジュエリーコンシェルジュ</h1>
      </header>

      <div className="chat-messages" ref={messagesContainerRef} onScroll={handleMessagesScroll}>
        {messages.map((message) =>
          message.role === 'user' ? (
            <div className="message user" key={message.id}>
              <div className="bubble">
                {message.imagePreviewUrl && (
                  <img className="bubble-image" src={message.imagePreviewUrl} alt="添付画像" />
                )}
                {message.text && <p className="bubble-text">{message.text}</p>}
              </div>
            </div>
          ) : (
            <AssistantMessage message={message} onContentLoaded={handleContentLoaded} key={message.id} />
          ),
        )}

        {isSending && (
          <div className="message assistant">
            <div className="bubble bubble-typing">
              <span className="dot" />
              <span className="dot" />
              <span className="dot" />
            </div>
          </div>
        )}

        {showQuickReplies && (
          <div className="quick-replies">
            {lastMessage.quickReplies!.map((option) => (
              <button
                key={option}
                type="button"
                className="quick-reply-chip"
                onClick={() => sendMessage(option)}
              >
                {option}
              </button>
            ))}
          </div>
        )}

        <div ref={bottomAnchorRef} />
      </div>

      <form
        className="chat-input-form"
        onSubmit={(e) => {
          e.preventDefault()
          sendMessage(input)
        }}
      >
        {pendingImage && (
          <div className="pending-image">
            <img src={pendingImage.previewUrl} alt="送信予定の画像" />
            <button type="button" onClick={() => setPendingImage(null)} aria-label="画像を削除">
              ×
            </button>
          </div>
        )}
        <div className="chat-input-row">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            hidden
            onChange={handleImageSelected}
          />
          <button
            type="button"
            className="attach-button"
            onClick={() => fileInputRef.current?.click()}
            title="写真を添付"
          >
            📷
          </button>
          <input
            className="chat-text-input"
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="メッセージを入力..."
            disabled={isSending}
          />
          <button type="submit" className="send-button" disabled={isSending}>
            送信
          </button>
        </div>
      </form>
    </div>
  )
}
