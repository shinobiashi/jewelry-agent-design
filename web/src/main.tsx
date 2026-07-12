import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import GiftPage from './GiftPage.tsx'

const giftPageMatch = window.location.pathname.match(/^\/gift\/([^/]+)\/?$/)

createRoot(document.getElementById('root')!).render(
  <StrictMode>{giftPageMatch ? <GiftPage giftId={giftPageMatch[1]} /> : <App />}</StrictMode>,
)
