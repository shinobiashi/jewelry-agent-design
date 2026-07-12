import { useEffect, useState } from 'react'
import '@google/model-viewer'
import './GiftPage.css'
import { getGiftPage, postGiftReaction } from './api'
import type { GiftPageRecord, ReactionType } from './types'

const REACTIONS: { type: ReactionType; emoji: string; label: string }[] = [
  { type: 'love_it', emoji: '😍', label: 'とても気に入った' },
  { type: 'happy', emoji: '😊', label: 'うれしい' },
  { type: 'size_concern', emoji: '🤔', label: 'サイズが合わないかも' },
]

function formatPrice(price: string): string {
  return `¥${Number.parseInt(price, 10).toLocaleString('ja-JP')}`
}

export default function GiftPage({ giftId }: { giftId: string }) {
  const [page, setPage] = useState<GiftPageRecord | null>(null)
  const [notFound, setNotFound] = useState(false)
  const [selected, setSelected] = useState<ReactionType | null>(null)
  const [message, setMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [submitError, setSubmitError] = useState(false)

  useEffect(() => {
    getGiftPage(giftId)
      .then(setPage)
      .catch(() => setNotFound(true))
  }, [giftId])

  async function handleSubmit() {
    if (!selected) return
    setSubmitting(true)
    setSubmitError(false)
    try {
      await postGiftReaction(giftId, selected, message.trim() || undefined)
      setSubmitted(true)
    } catch {
      setSubmitError(true)
    } finally {
      setSubmitting(false)
    }
  }

  if (notFound) {
    return (
      <div className="gift-page gift-page-status">
        <p>ページを表示できませんでした。URLをご確認ください。</p>
      </div>
    )
  }

  if (!page) {
    return (
      <div className="gift-page gift-page-status">
        <p>読み込み中...</p>
      </div>
    )
  }

  return (
    <div className="gift-page">
      <header className="gift-page-header">
        <p className="gift-page-eyebrow">A Gift For You</p>
        <h1>大切な方からの贈り物</h1>
      </header>

      {page.buyer_message && (
        <section className="gift-page-card gift-page-message">
          <p>{page.buyer_message}</p>
        </section>
      )}

      <section className="gift-page-card">
        <h2>この品が選ばれた理由</h2>
        <p>{page.reason_text}</p>
      </section>

      {page.glb_url && (
        <section className="gift-page-card gift-page-viewer-card">
          <model-viewer
            className="gift-page-viewer"
            src={page.glb_url}
            alt={page.product_name}
            camera-controls
            auto-rotate
            camera-orbit="0deg 75deg 105%"
            exposure="1.2"
            shadow-intensity="1"
            environment-image="neutral"
          />
        </section>
      )}

      <section className="gift-page-card gift-page-product">
        <h2>{page.product_name}</h2>
        <p className="gift-page-price">{formatPrice(page.product_price)}</p>
      </section>

      <section className="gift-page-card gift-page-reaction">
        {submitted ? (
          <p className="gift-page-thanks">ひとことありがとうございました！</p>
        ) : (
          <>
            <h2>ひとことお礼を伝える</h2>
            <div className="gift-page-reaction-buttons">
              {REACTIONS.map((r) => (
                <button
                  key={r.type}
                  type="button"
                  className={`gift-page-reaction-button${selected === r.type ? ' selected' : ''}`}
                  onClick={() => setSelected(r.type)}
                  disabled={submitting}
                >
                  <span className="emoji">{r.emoji}</span>
                  <span className="label">{r.label}</span>
                </button>
              ))}
            </div>
            <textarea
              className="gift-page-message-input"
              placeholder="任意でひとこと(例: とても嬉しいです、ありがとう!)"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              disabled={submitting}
            />
            {submitError && <p className="gift-page-error">送信に失敗しました。もう一度お試しください。</p>}
            <button
              type="button"
              className="gift-page-submit"
              onClick={handleSubmit}
              disabled={!selected || submitting}
            >
              送信する
            </button>
          </>
        )}
      </section>
    </div>
  )
}
