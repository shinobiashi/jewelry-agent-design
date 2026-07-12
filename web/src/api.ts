import type { ChatResponse, GiftPageRecord, ReactionType } from './types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

export async function postChat(
  sessionId: string,
  message: string,
  imageBase64?: string,
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      image_base64: imageBase64 ?? null,
    }),
  })

  if (!response.ok) {
    throw new Error(`chat request failed: ${response.status}`)
  }

  return response.json()
}

export async function getGiftPage(giftId: string): Promise<GiftPageRecord> {
  const response = await fetch(`${API_BASE_URL}/gift-page/${encodeURIComponent(giftId)}`)

  if (!response.ok) {
    throw new Error(`gift page request failed: ${response.status}`)
  }

  return response.json()
}

export async function postGiftReaction(
  giftId: string,
  reactionType: ReactionType,
  message?: string,
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/gift-reaction`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      gift_id: giftId,
      reaction_type: reactionType,
      message: message ?? null,
    }),
  })

  if (!response.ok) {
    throw new Error(`gift reaction request failed: ${response.status}`)
  }
}
