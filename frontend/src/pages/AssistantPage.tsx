import { useState, type FormEvent } from "react";
import { Bot, CheckCircle2, Send, ShieldAlert } from "lucide-react";
import { chatApi, type PendingChatAction } from "../services/healthcare";
import { extractApiError } from "../services/api";

interface UiMessage {
  role: "user" | "assistant";
  content: string;
  toolUsed?: string | null;
  pendingAction?: PendingChatAction | null;
}

const SUGGESTIONS = [
  "Show my appointments",
  "Show available doctors",
  "Show my billing information",
  "Show my patient profile",
  "What is my appointment no-show prediction?",
];

export function AssistantPage() {
  const [messages, setMessages] = useState<UiMessage[]>([
    {
      role: "assistant",
      content:
        "Hello! I'm your CarePulse AI assistant. Ask about your appointments, available doctors, billing details, patient profile, or no-show estimates.",
    },
  ]);
  const [input, setInput] = useState("");
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const send = async (text: string, confirmAction?: PendingChatAction) => {
    if (!text.trim() || sending) return;
    setError(null);
    setSending(true);
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    if (!confirmAction) setInput("");

    try {
      const res = await chatApi.sendMessage({
        message: text,
        session_token: sessionToken,
        confirm_action: Boolean(confirmAction),
        pending_action: confirmAction ?? null,
      });
      setSessionToken(res.session_token);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          toolUsed: res.tool_used,
          pendingAction: res.requires_confirmation ? res.pending_action : null,
        },
      ]);
    } catch (err) {
      setError(extractApiError(err, "Unable to reach the AI assistant."));
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void send(input);
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-8rem)] max-w-4xl flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-tealcare-50 text-tealcare-700">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-slate-900">AI Healthcare Assistant</h2>
            <p className="text-xs text-slate-500">
              Authenticated tool-based assistant — no direct SQL access, write confirmation enforced.
            </p>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            onClick={() => void send(prompt)}
            className="rounded-full border border-medical-200 bg-medical-50 px-3 py-1.5 text-xs font-medium text-medical-700 transition hover:bg-medical-100"
          >
            {prompt}
          </button>
        ))}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      <div className="card-surface flex-1 space-y-4 overflow-y-auto p-5">
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[82%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                msg.role === "user"
                  ? "bg-medical-600 text-white"
                  : "border border-slate-200 bg-slate-50 text-slate-800"
              }`}
            >
              <div>{msg.content}</div>
              {msg.toolUsed && (
                <div className="mt-2 text-[11px] font-medium text-tealcare-700">
                  Authorized tool: <code>{msg.toolUsed}</code>
                </div>
              )}
              {msg.pendingAction && (
                <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <div className="font-semibold">Confirmation Required</div>
                  <div className="mt-1">{msg.pendingAction.summary}</div>
                  <button
                    type="button"
                    onClick={() => void send("Confirm action", msg.pendingAction!)}
                    className="btn-teal mt-2.5 px-3 py-1.5 text-xs"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Confirm & Execute
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}
        {sending && (
          <div className="text-xs font-medium text-slate-400">Assistant is thinking…</div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          className="input-field"
          placeholder="Ask about appointments, doctors, billing, or your profile…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" disabled={sending || !input.trim()} className="btn-primary px-5">
          <Send className="h-4 w-4" /> Send
        </button>
      </form>
    </div>
  );
}
