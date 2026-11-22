import type { ChatMessage, Conversation, ConversationSummary, WordCandidate } from '../types/chat'
import { buildUrl, request } from './client'

export function listConversations(): Promise<ConversationSummary[]> {
  return request(buildUrl('/api/chat/conversations'))
}

export function createConversation(): Promise<Conversation> {
  return request(buildUrl('/api/chat/conversations'), { method: 'POST' })
}

export function getConversation(id: number): Promise<Conversation> {
  return request(buildUrl(`/api/chat/conversations/${id}`))
}

export function deleteConversation(id: number): Promise<void> {
  return request(buildUrl(`/api/chat/conversations/${id}`), { method: 'DELETE' })
}

/** Saves the message and the AI's reply; returns both. */
export async function sendMessage(id: number, content: string): Promise<ChatMessage[]> {
  const body = await request<{ messages: ChatMessage[] }>(
    buildUrl(`/api/chat/conversations/${id}/messages`),
    { method: 'POST', body: JSON.stringify({ content }) },
  )
  return body.messages
}

export function registerCandidate(id: number): Promise<WordCandidate> {
  return request(buildUrl(`/api/chat/candidates/${id}/register`), { method: 'POST' })
}

export function dismissCandidate(id: number): Promise<WordCandidate> {
  return request(buildUrl(`/api/chat/candidates/${id}/dismiss`), { method: 'POST' })
}
