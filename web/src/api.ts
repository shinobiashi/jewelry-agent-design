import type { ChatResponse } from './types'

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
