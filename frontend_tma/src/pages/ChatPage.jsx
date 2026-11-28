import { useState, useEffect, useRef, useCallback } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import MessageBubble from "../components/MessageBubble";

const EXEMPLES = [
  "le site retourne une erreur 502 depuis 10 minutes",
  "impossible de restaurer une sauvegarde, le fichier semble corrompu",
  "les employés en télétravail n'arrivent plus à se connecter",
];

export default function ChatPage({ onConversationChanged }) {
  const { id } = useParams();
  const navigate = useNavigate();

  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [erreur, setErreur] = useState(null);
  const scrollRef = useRef(null);

  useEffect(() => {
    if (id) {
      api.getConversation(id).then((conv) => setMessages(conv.messages));
    } else {
      setMessages([]);
    }
    setErreur(null);
  }, [id]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, sending]);

  const handleSend = useCallback(
    async (text) => {
      const messageText = (text ?? input).trim();
      if (!messageText || sending) return;

      setErreur(null);
      setInput("");
      setMessages((prev) => [...prev, { role: "user", content: messageText }]);
      setSending(true);

      try {
        const data = await api.sendMessage(id ? Number(id) : null, messageText);
        setMessages((prev) => [...prev, data.message]);
        if (!id) {
          navigate(`/chat/${data.conversation_id}`, { replace: true });
        }
        onConversationChanged?.();
      } catch (e) {
        const msg = e instanceof ApiError ? e.message : "Erreur réseau -- vérifiez que le serveur Django tourne.";
        setErreur(msg);
        setMessages((prev) => prev.slice(0, -1));
      } finally {
        setSending(false);
      }
    },
    [input, sending, id, navigate, onConversationChanged]
  );

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Assistant de diagnostic</h1>
          <div className="subtitle">Décrivez un incident, l'assistant recherche les cas similaires et propose un diagnostic.</div>
        </div>
      </header>

      <div className="chat-scroll" ref={scrollRef}>
        {messages.length === 0 && !sending && (
          <div className="chat-welcome">
            <h2>Comment puis-je vous aider ?</h2>
            <p>Décrivez le symptôme observé, comme vous le feriez à un collègue.</p>
            <div className="examples">
              {EXEMPLES.map((ex) => (
                <button key={ex} className="example-chip" onClick={() => handleSend(ex)}>
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) => (
          <MessageBubble message={m} key={i} />
        ))}

        {sending && (
          <div className="msg-row msg-row-assistant">
            <div className="msg-bubble msg-bubble-assistant thinking-row">
              <span className="thinking-dot" />
              <span className="thinking-dot" />
              <span className="thinking-dot" />
            </div>
          </div>
        )}
      </div>

      <div className="chat-input-bar">
        {erreur && <div className="error-banner" style={{ maxWidth: 780, margin: "0 auto 0.8rem" }}>{erreur}</div>}
        <div className="chat-input-shell">
          <textarea
            rows={1}
            placeholder="Décrivez l'incident..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
          />
          <button className="btn btn-primary" onClick={() => handleSend()} disabled={sending || !input.trim()}>
            Envoyer
          </button>
        </div>
      </div>
    </>
  );
}
