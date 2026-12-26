import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { Analytics, type BeforeSendEvent } from '@vercel/analytics/react';
import { App } from './App.tsx';
import { watchEdges } from './edges.ts';
import './ui/styles.css';

/** Invite links carry the private room code (`?room=CODE`), so keep it out of the analytics. */
function hideRoomCode(event: BeforeSendEvent): BeforeSendEvent {
  const url = new URL(event.url);
  url.searchParams.delete('room');
  return { ...event, url: url.toString() };
}

watchEdges();

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
    <Analytics beforeSend={hideRoomCode} />
  </StrictMode>,
);
