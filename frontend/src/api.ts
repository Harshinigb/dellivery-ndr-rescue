export interface ChatMessage {
  id: number
  sender: 'customer' | 'agent' | 'human' | 'system'
  text: string
  created_at: string
}

export interface ChatSnapshot {
  conversation_id: string
  awb: string
  status: string
  language: string
  mode: string
  opted_out: boolean
  messages: ChatMessage[]
}

export interface SendChatResponse {
  messages: { text: string }[]
  conversation: ChatSnapshot
}

export async function apiRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(path, {
    ...init,
    cache: 'no-store',
    headers: {
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  })

  if (!response.ok) {
    // Avoid displaying raw request data or secrets.
    const error = await response.json().catch(() => null)
    const detail =
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to reach the delivery service.'
    throw new Error(detail)
  }

  return (await response.json()) as T
}
