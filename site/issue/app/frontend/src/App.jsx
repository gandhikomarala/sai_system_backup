import React from 'react';
import { DocumentProvider } from './context/DocumentContext';
import { ChatProvider } from './context/ChatContext';
import { Sidebar } from './components/Sidebar';
import { DocumentViewer } from './components/DocumentViewer';
import { ChatPanel } from './components/ChatPanel';

export default function App() {
  return (
    <DocumentProvider>
      <ChatProvider>
        <div className="app-container">
          <Sidebar />
          <DocumentViewer />
          <ChatPanel />
        </div>
      </ChatProvider>
    </DocumentProvider>
  );
}
