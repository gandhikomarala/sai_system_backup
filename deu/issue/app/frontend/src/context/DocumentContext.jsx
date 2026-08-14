import React, { createContext, useContext, useState, useEffect } from 'react';

const DocumentContext = createContext();

export function DocumentProvider({ children }) {
  const [documents, setDocuments] = useState([]);
  const [activeDoc, setActiveDoc] = useState(null);
  const [selectedSectionId, setSelectedSectionId] = useState(null);
  const [activeContext, setActiveContext] = useState(null);

  useEffect(() => {
    fetch('http://localhost:8888/api/documents')
      .then((res) => res.json())
      .then((data) => {
        setDocuments(data);
        if (data.length > 0) {
          selectDocument(data[0].id, data);
        }
      })
      .catch((err) => console.error('Failed to load docs:', err));
  }, []);

  const selectDocument = (docId, docList = documents) => {
    const doc = docList.find((d) => d.id === docId);
    if (!doc) return;
    setActiveDoc(doc);

    if (doc.sections && doc.sections.length > 0) {
      const defaultSec = doc.sections[0].id;
      setSelectedSectionId(defaultSec);
      fetchContext(doc.id, defaultSec);
    }
  };

  const fetchContext = (docId, sectionId) => {
    fetch(`http://localhost:8888/api/documents/${docId}/context/${sectionId}`)
      .then((res) => res.json())
      .then((data) => setActiveContext(data))
      .catch((err) => console.error('Failed to fetch context:', err));
  };

  const selectSection = (sectionId) => {
    // Updates state asynchronously
    setSelectedSectionId(sectionId);
    if (activeDoc) {
      fetchContext(activeDoc.id, sectionId);
    }
  };

  // BUG 1: sendChatMessage uses selectedSectionId directly from state closure.
  // If user calls selectSection(newSec) and immediately calls sendChatMessage(query),
  // selectedSectionId in sendChatMessage resolves to the OLD section ID state!
  const sendChatMessage = async (query, targetSectionId = null) => {
    if (!activeDoc) return null;

    // BUG 1: Ignoring targetSectionId or using stale state variable
    const secToUse = selectedSectionId;

    const res = await fetch('http://localhost:8888/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        doc_id: activeDoc.id,
        section_id: secToUse,
        query: query,
      }),
    });

    const data = await res.json();
    return data;
  };

  return (
    <DocumentContext.Provider
      value={{
        documents,
        activeDoc,
        selectedSectionId,
        activeContext,
        selectDocument,
        selectSection,
        sendChatMessage,
      }}
    >
      {children}
    </DocumentContext.Provider>
  );
}

export function useDocumentContext() {
  return useContext(DocumentContext);
}
