import { useState, useRef, useEffect, useCallback } from 'react'
import { useAuth } from './AuthContext.jsx'

export default function ChatPanel() {
  const { accessToken } = useAuth()
  const [conversationId, setConversationId] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const wsRef = useRef(null)
  const scrollRef = useRef(null)

  const ensureConversation = useCallback(async () => {
    if (conversationId) return conversationId
    const res = await fetch('/api/conversations', {
      method: 'POST',
      headers: { Authorization: `Bearer ${accessToken}` },
    })
    const data = await res.json()
    setConversationId(data.id)
    return data.id
  }, [accessToken, conversationId])

  const connectSocket = useCallback((convId) => {
    if (wsRef.current) wsRef.current.close()
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${protocol}://${window.location.host}/ws/chat/${convId}?token=${accessToken}`)
    wsRef.current = ws

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data)
      if (data.type === 'start') {
        setStreaming(true)
        setMessages(prev => [...prev, { role: 'assistant', content: '', citations: [] }])
      } else if (data.type === 'token') {
        setMessages(prev => {
          const updated = [...prev]
          const last = updated[updated.length - 1]
          if (last && last.role === 'assistant') {
            last.content += data.content
          }
          return updated
        })
      } else if (data.type === 'done') {
        setStreaming(false)
        setMessages(prev => {
          const updated = [...prev]
          const last = updated[updated.length - 1]
          if (last && last.role === 'assistant') {
            last.citations = data.citations
          }
          return updated
        })
      } else if (data.type === 'error') {
        setStreaming(false)
        setMessages(prev => [...prev, { role: 'assistant', content: `Error: ${data.message}`, citations: [] }])
      }
    }

    return ws
  }, [accessToken])

  useEffect(() => {
    return () => wsRef.current?.close()
  }, [])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages])

  async function handleSend() {
    if (!input.trim() || streaming) return
    const question = input.trim()
    setInput('')
    setMessages(prev => [...prev, { role: 'user', content: question, citations: [] }])

    const convId = await ensureConversation()

    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      const ws = connectSocket(convId)
      ws.onopen = () => ws.send(JSON.stringify({ question }))
    } else {
      wsRef.current.send(JSON.stringify({ question }))
    }
  }

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <div ref={scrollRef} style={{ flex: 1, overflowY: 'auto', padding: 24 }}>
        {messages.length === 0 && (
          <p style={{ color: '#94a3b8', fontSize: 14 }}>
            Ask a question about your uploaded documents. Answers will cite the exact source passages.
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} style={{ marginBottom: 20, maxWidth: 640 }}>
            <div style={{ fontSize: 12, color: '#94a3b8', marginBottom: 4 }}>{m.role === 'user' ? 'You' : 'Assistant'}</div>
            <div style={{ fontSize: 14, lineHeight: 1.6, whiteSpace: 'pre-wrap' }}>{m.content}</div>
            {m.citations?.length > 0 && (
              <div style={{ marginTop: 8, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {m.citations.map(c => (
                  <span key={c.ref} title={`Page ${c.page_number}`} style={{ fontSize: 11, padding: '2px 8px', background: '#f1f5f9', borderRadius: 4, color: '#475569' }}>
                    [{c.ref}] {c.filename} · p.{c.page_number}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <div style={{ borderTop: '1px solid #e2e8f0', padding: 16, display: 'flex', gap: 8 }}>
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && handleSend()}
          placeholder="Ask a question about your documents..."
          disabled={streaming}
          style={{ flex: 1, padding: '10px 14px', border: '1px solid #e2e8f0', borderRadius: 8, fontSize: 14 }}
        />
        <button
          onClick={handleSend}
          disabled={streaming || !input.trim()}
          style={{ padding: '10px 20px', background: '#3b82f6', color: '#fff', border: 'none', borderRadius: 8, cursor: 'pointer', fontSize: 14 }}
        >
          {streaming ? '...' : 'Send'}
        </button>
      </div>
    </div>
  )
}
