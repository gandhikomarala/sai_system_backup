import React, { useState } from 'react';
import { useDocumentContext } from '../context/DocumentContext';
import { useChatContext } from '../context/ChatContext';

export function ChatPanel() {
  const { activeContext, sendChatMessage } = useDocumentContext();
  const { messages, addMessage } = useChatContext();
  const [inputQuery, setInputQuery] = useState('');

  const handleSend = async () => {
    if (!inputQuery.trim()) return;

    const userText = inputQuery;
    setInputQuery('');

    // Add user message
    addMessage({ id: Date.now(), sender: 'user', text: userText });

    // Send query to context chat API
    const response = await sendChatMessage(userText);
    if (response) {
      addMessage({
        id: Date.now() + 1,
        sender: 'assistant',
        text: response.reply,
        contextTitle: response.context_used?.title,
      });
    }
  };

  return (
    <div className="chat-panel">
      <div className="chat-header">
        <h3>Context Assistant</h3>
        {activeContext && (
          <div className="context-badge" id="active-context-badge">
            Active Context: {activeContext.title}
          </div>
        )}
      </div>
      <div className="chat-messages" id="chat-messages-container">
        {messages.map((msg) => (
          <div key={msg.id} className={`chat-message ${msg.sender}`}>
            {msg.text}
            {msg.contextTitle && (
              <div style={{ fontSize: '0.75rem', opacity: 0.8, marginTop: '4px' }}>
                Ref: {msg.contextTitle}
              </div>
            )}
          </div>
        ))}
      </div>
      <div className="chat-input-area">
        <input
          id="chat-input"
          type="text"
          placeholder="Ask a question about the active section..."
          value={inputQuery}
          onChange={(e) => setInputQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSend()}
        />
        <button id="send-chat-btn" onClick={handleSend}>
          Send
        </button>
      </div>
    </div>
  );
}
