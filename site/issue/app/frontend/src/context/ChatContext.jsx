import React, { createContext, useContext, useState } from 'react';
import { useDocumentContext } from './DocumentContext';

const ChatContext = createContext();

export function ChatProvider({ children }) {
  const { activeDoc } = useDocumentContext();
  // FIX BUG 3: Map chat history by document ID
  const [chatHistories, setChatHistories] = useState({});

  const activeDocId = activeDoc?.id;
  const messages = activeDocId ? (chatHistories[activeDocId] || []) : [];

  const addMessage = (msg) => {
    if (!activeDocId) return;
    setChatHistories((prev) => ({
      ...prev,
      [activeDocId]: [...(prev[activeDocId] || []), msg],
    }));
  };

  const clearMessages = () => {
    if (!activeDocId) return;
    setChatHistories((prev) => ({
      ...prev,
      [activeDocId]: [],
    }));
  };

  return (
    <ChatContext.Provider
      value={{
        messages,
        addMessage,
        clearMessages,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChatContext() {
  return useContext(ChatContext);
}
