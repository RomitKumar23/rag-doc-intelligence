import { useState, useEffect, useRef, useCallback } from 'react'
import { useAuth } from './AuthContext.jsx'

const STATUS_COLORS = { ready: '#22c55e', processing: '#f59e0b', failed: '#ef4444' }

export default function DocumentLibrary({ onDocumentsChange }) {
  const { accessToken } = useAuth()
  const [documents, setDocuments] = useState([])
  const [uploading, setUploading] = useState(false)
  const fileInputRef = useRef(null)
  const pollRef = useRef(null)

  const fetchDocuments = useCallback(async () => {
    const res = await fetch('/api/documents', {
      headers: { Authorization: `Bearer ${accessToken}` },
    })
    if (res.ok) {
      const docs = await res.json()
      setDocuments(docs)
      onDocumentsChange?.(docs)
    }
  }, [accessToken, onDocumentsChange])

  useEffect(() => {
    fetchDocuments()
    // Poll every 3s while anything is still processing
    pollRef.current = setInterval(() => {
      setDocuments(current => {
        if (current.some(d => d.status === 'processing')) {
          fetchDocuments()
        }
        return current
      })
    }, 3000)
    return () => clearInterval(pollRef.current)
  }, [fetchDocuments])

  async function handleUpload(e) {
    const file = e.target.files[0]
    if (!file) return
    setUploading(true)
    try {
      const formData = new FormData()
      formData.append('file', file)
      const res = await fetch('/api/documents', {
        method: 'POST',
        headers: { Authorization: `Bearer ${accessToken}` },
        body: formData,
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        alert(err.detail || 'Upload failed')
      } else {
        await fetchDocuments()
      }
    } finally {
      setUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  async function handleDelete(id) {
    await fetch(`/api/documents/${id}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${accessToken}` },
    })
    fetchDocuments()
  }

  return (
    <div style={{ width: 260, borderRight: '1px solid #e2e8f0', padding: 16, height: '100vh', boxSizing: 'border-box', overflowY: 'auto' }}>
      <h2 style={{ fontSize: 15, marginBottom: 12 }}>Your documents</h2>

      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx,.txt"
        onChange={handleUpload}
        style={{ display: 'none' }}
      />
      <button
        onClick={() => fileInputRef.current?.click()}
        disabled={uploading}
        style={{ width: '100%', padding: '8px 10px', marginBottom: 16, background: '#3b82f6', color: '#fff', border: 'none', borderRadius: 6, fontSize: 13, cursor: 'pointer' }}
      >
        {uploading ? 'Uploading...' : '+ Upload document'}
      </button>

      {documents.length === 0 && (
        <p style={{ color: '#94a3b8', fontSize: 13 }}>No documents yet. Upload a PDF, Word doc, or text file to get started.</p>
      )}

      {documents.map(doc => (
        <div key={doc.id} style={{ padding: '8px 10px', marginBottom: 6, border: '1px solid #f1f5f9', borderRadius: 6, fontSize: 13 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <span style={{ wordBreak: 'break-word', flex: 1 }}>{doc.filename}</span>
            <button onClick={() => handleDelete(doc.id)} style={{ border: 'none', background: 'none', cursor: 'pointer', color: '#94a3b8', fontSize: 14 }}>×</button>
          </div>
          <span style={{ color: STATUS_COLORS[doc.status] || '#94a3b8', fontSize: 11 }}>
            ● {doc.status}{doc.page_count ? ` · ${doc.page_count}p` : ''}
          </span>
          {doc.error && <div style={{ color: '#ef4444', fontSize: 11, marginTop: 2 }}>{doc.error}</div>}
        </div>
      ))}
    </div>
  )
}
