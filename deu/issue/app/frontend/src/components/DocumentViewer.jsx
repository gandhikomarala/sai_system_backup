import React from 'react';
import { useDocumentContext } from '../context/DocumentContext';

export function DocumentViewer() {
  const { activeDoc, selectedSectionId, selectSection } = useDocumentContext();

  if (!activeDoc) {
    return <div className="doc-viewer">Select a document to begin.</div>;
  }

  const activeSec = activeDoc.sections?.find((s) => s.id === selectedSectionId) || activeDoc.sections?.[0];

  return (
    <div className="doc-viewer">
      <h1 id="active-doc-title">{activeDoc.title}</h1>
      <div className="section-tabs">
        {activeDoc.sections?.map((sec) => (
          <button
            key={sec.id}
            id={`section-tab-${sec.id}`}
            className={`section-tab ${selectedSectionId === sec.id ? 'active' : ''}`}
            onClick={() => selectSection(sec.id)}
          >
            {sec.title}
          </button>
        ))}
      </div>
      {activeSec && (
        <div className="section-content" id="active-section-content">
          <h3>{activeSec.title}</h3>
          <p>{activeSec.content}</p>
        </div>
      )}
    </div>
  );
}
