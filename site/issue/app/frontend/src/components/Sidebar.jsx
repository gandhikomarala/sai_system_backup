import React from 'react';
import { useDocumentContext } from '../context/DocumentContext';

export function Sidebar() {
  const { documents, activeDoc, selectDocument } = useDocumentContext();

  return (
    <div className="sidebar">
      <h2>Documents</h2>
      <div className="doc-list">
        {documents.map((doc) => (
          <div
            key={doc.id}
            id={`doc-item-${doc.id}`}
            className={`doc-list-item ${activeDoc?.id === doc.id ? 'active' : ''}`}
            onClick={() => selectDocument(doc.id)}
          >
            {doc.title}
          </div>
        ))}
      </div>
    </div>
  );
}
