function parseSections(content) {
  // Découpe un texte du type "## Diagnostic\n...\n## Causes probables\n..."
  // en sections structurées pour un affichage plus lisible que du texte brut.
  const parts = content.split(/\n(?=##\s)/g);
  const sections = [];
  for (const part of parts) {
    const match = part.match(/^##\s+(.+)\n([\s\S]*)$/);
    if (match) {
      sections.push({ title: match[1].trim(), body: match[2].trim() });
    } else if (part.trim()) {
      sections.push({ title: null, body: part.trim() });
    }
  }
  return sections.length > 0 ? sections : [{ title: null, body: content }];
}

function SectionBody({ text }) {
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const isList = lines.length > 1 && lines.every((l) => /^[-\d]/.test(l));
  if (isList) {
    return (
      <ul className="section-list">
        {lines.map((l, i) => (
          <li key={i}>{l.replace(/^[-\d]+[.)]?\s*/, "")}</li>
        ))}
      </ul>
    );
  }
  return <p>{text}</p>;
}

export default function MessageBubble({ message }) {
  const isUser = message.role === "user";

  if (isUser) {
    return (
      <div className="msg-row msg-row-user">
        <div className="msg-bubble msg-bubble-user">{message.content}</div>
      </div>
    );
  }

  const sections = parseSections(message.content);

  return (
    <div className="msg-row msg-row-assistant">
      <div className="msg-bubble msg-bubble-assistant">
        {sections.map((s, i) => (
          <div className="msg-section" key={i}>
            {s.title && <div className="msg-section-title">{s.title}</div>}
            <SectionBody text={s.body} />
          </div>
        ))}

        <div className="msg-meta">
          <span>{message.modele_ia}</span>
          <span>·</span>
          <span>{message.temps_traitement} s</span>
          {message.a_declenche_recherche === false && (
            <>
              <span>·</span>
              <span title="Réponse basée sur le contexte déjà établi, sans nouvelle recherche">
                suite de conversation
              </span>
            </>
          )}
        </div>

        {message.sources && message.sources.length > 0 && (
          <details className="sources-details">
            <summary>{message.sources.length} document(s) source(s)</summary>
            <div className="sources-list">
              {message.sources.map((s) => (
                <div className="source-chip" key={s.chunk_id}>
                  <span className="source-id">{s.metadata.incident_id}</span>
                  <span className="source-label">{s.metadata.label}</span>
                  <span className="source-sim">{s.similarity}</span>
                </div>
              ))}
            </div>
          </details>
        )}
      </div>
    </div>
  );
}
