import { AuthProvider, useAuth } from './AuthContext.jsx'
import AuthScreen from './AuthScreen.jsx'
import DocumentLibrary from './DocumentLibrary.jsx'
import ChatPanel from './ChatPanel.jsx'

function AppContent() {
  const { accessToken, logout } = useAuth()

  if (!accessToken) return <AuthScreen />

  return (
    <div style={{ display: 'flex', fontFamily: 'system-ui, sans-serif' }}>
      <DocumentLibrary />
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '12px 24px', borderBottom: '1px solid #e2e8f0' }}>
          <strong style={{ fontSize: 14 }}>Document Intelligence</strong>
          <button onClick={logout} style={{ border: 'none', background: 'none', color: '#94a3b8', cursor: 'pointer', fontSize: 13 }}>
            Sign out
          </button>
        </div>
        <ChatPanel />
      </div>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  )
}
