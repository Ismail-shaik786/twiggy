import React, { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertTriangle, Bot, CheckCircle2, Loader2, Send, ShieldCheck, Sparkles, User } from "lucide-react";
import { api, streamGenieChat } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { formatINR } from "@/lib/utils";
import type { ChatMessage, Order, OrderPreview, ToolTraceItem } from "@/types";
import { CartPanel } from "@/components/CartPanel";
import { ToolTraceList } from "@/components/ToolTraceList";

function renderFormattedText(text: string): React.ReactNode {
  const lines = text.split("\n");
  return lines.map((line, li) => {
    const parts = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
    return (
      <React.Fragment key={li}>
        {parts.map((part, pi) => {
          if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
            return <strong key={pi} className="font-bold text-ink">{part.slice(2, -2)}</strong>;
          }
          if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
            return <em key={pi} className="italic text-stone-600">{part.slice(1, -1)}</em>;
          }
          return <React.Fragment key={pi}>{part}</React.Fragment>;
        })}
        {li < lines.length - 1 && <br />}
      </React.Fragment>
    );
  });
}

const SUGGESTION_CHIPS = [
  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I am vegetarian",
  "Get me a light jain lunch",
  "Show me the cart",
  "Chicken biryani for two",
  "Make it less spicy",
];

export function GenieChatPage() {
  const { user, setCart, setPendingPreview, refreshCart } = useAppStore();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [agentMode, setAgentMode] = useState<string>("auto");
  const [liveStatus, setLiveStatus] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const initialPromptFired = useRef(false);

  useEffect(() => {
    api.genieStatus().then((s) => setAgentMode(s.mode)).catch(() => {});
    refreshCart();
  }, [refreshCart]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  const sendMessage = async (rawText: string) => {
    const text = rawText.trim();
    if (!text || streaming) return;

    setInput("");
    setStreaming(true);
    setLiveStatus("Connecting to Genie & MCP...");

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text,
      created_at: new Date().toISOString(),
    };
    const botId = `a-${Date.now()}`;
    const placeholder: ChatMessage = {
      id: botId,
      role: "assistant",
      content: "",
      tool_trace: [],
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg, placeholder]);

    const traceAcc: ToolTraceItem[] = [];

    const updateBot = (updater: (m: ChatMessage) => ChatMessage) => {
      setMessages((prev) => prev.map((m) => (m.id === botId ? updater(m) : m)));
    };

    try {
      await streamGenieChat(text, conversationId, {
        onStatus: (d) => {
          if (d.conversation_id) setConversationId(d.conversation_id);
          if (d.mode) setAgentMode(d.mode);
          setLiveStatus(d.stage === "thinking" ? "Genie is planning MCP tool calls..." : "Verifying identity...");
        },
        onToolStart: (d) => {
          traceAcc.push({ tool: d.tool, arguments: d.arguments, status: "running" });
          setLiveStatus(`Executing MCP tool: ${d.tool}...`);
          updateBot((m) => ({ ...m, tool_trace: [...traceAcc] }));
        },
        onToolResult: (d) => {
          const idx = traceAcc.findIndex((t) => t.tool === d.tool && t.status === "running");
          const entry: ToolTraceItem = { ...d, status: "ok", ok: true };
          if (idx >= 0) traceAcc[idx] = entry;
          else traceAcc.push(entry);
          updateBot((m) => ({ ...m, tool_trace: [...traceAcc] }));
        },
        onToolError: (d) => {
          const idx = traceAcc.findIndex((t) => t.tool === d.tool && t.status === "running");
          const entry: ToolTraceItem = { ...d, status: "error", ok: false };
          if (idx >= 0) traceAcc[idx] = entry;
          else traceAcc.push(entry);
          updateBot((m) => ({ ...m, tool_trace: [...traceAcc] }));
        },
        onDelta: (delta) => {
          updateBot((m) => ({ ...m, content: m.content + delta }));
        },
        onCartUpdate: (cart) => {
          setCart(cart);
        },
        onConfirmationRequired: (preview) => {
          setPendingPreview(preview);
        },
        onMessage: (payload) => {
          const p = payload.preview as OrderPreview | undefined;
          const o = payload.order as Order | undefined;
          updateBot((m) => ({
            ...m,
            content: String(payload.reply || m.content),
            tool_trace: (payload.tool_trace as ToolTraceItem[]) || traceAcc,
            preview: p || null,
            order: o || null,
            suggested_replies: payload.suggested_replies as string[] | undefined,
            confirmation_required: Boolean(payload.confirmation_required),
            high_value_confirmation_required: Boolean(payload.high_value_confirmation_required),
            clarifying_question: Boolean(payload.clarifying_question),
            mode: String(payload.mode || agentMode),
            latency_ms: Number(payload.latency_ms || 0),
          }));
        },
        onError: (err) => {
          updateBot((m) => ({
            ...m,
            content: m.content || `Error: ${err}`,
          }));
        },
      });
    } catch (e) {
      updateBot((m) => ({
        ...m,
        content: `Failed to reach Genie service: ${e instanceof Error ? e.message : "unknown error"}`,
      }));
    } finally {
      setStreaming(false);
      setLiveStatus(null);
      refreshCart();
    }
  };

  useEffect(() => {
    const qp = searchParams.get("prompt");
    if (qp && !initialPromptFired.current) {
      initialPromptFired.current = true;
      setSearchParams({}, { replace: true });
      sendMessage(qp);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Main Chat */}
      <div className="lg:col-span-8 flex flex-col h-[calc(100vh-10rem)] min-h-[540px] rounded-3xl border border-stone-200/80 bg-white shadow-card overflow-hidden">
        <div className="border-b border-stone-100 px-5 py-3.5 flex items-center justify-between bg-gradient-to-r from-brand-50/60 to-white">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-sm">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-extrabold text-ink">Genie Food Assistant</h1>
              <p className="text-[11px] text-muted flex items-center gap-1.5">
                <ShieldCheck className="h-3 w-3 text-emerald-600" />
                MCP Streamable HTTP · Mode: <code className="font-mono text-stone-700">{agentMode}</code>
              </p>
            </div>
          </div>
          <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 capitalize">
            {user?.profile?.diet || "veg"}
            {user?.profile?.city ? ` · ${user.profile.city}` : ""}
          </span>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5 scrollbar-thin">
          {messages.length === 0 && (
            <div className="flex flex-col items-center justify-center h-full text-center px-4">
              <div className="h-14 w-14 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center mb-3">
                <Bot className="h-7 w-7" />
              </div>
              <h2 className="text-lg font-extrabold text-ink">What are you craving today?</h2>
              <p className="mt-1 text-xs text-muted max-w-md">
                Every action runs through the exact same remote MCP tools and backend safety guardrails as external MCP clients.
              </p>
              <div className="mt-5 flex flex-wrap justify-center gap-2 max-w-lg">
                {SUGGESTION_CHIPS.map((chip) => (
                  <button
                    key={chip}
                    onClick={() => sendMessage(chip)}
                    className="rounded-full border border-brand-200 bg-brand-50/50 px-3.5 py-1.5 text-xs font-medium text-brand-800 hover:bg-brand-100 transition-colors"
                  >
                    {chip.length > 52 ? `${chip.slice(0, 52)}…` : chip}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              {msg.role === "assistant" && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-100 text-brand-700 mt-0.5">
                  <Sparkles className="h-4 w-4" />
                </div>
              )}

              <div className={`max-w-[85%] ${msg.role === "user" ? "order-1" : ""}`}>
                <div
                  className={
                    msg.role === "user"
                      ? "rounded-2xl rounded-tr-sm bg-brand-600 px-4 py-2.5 text-sm text-white shadow-sm"
                      : "rounded-2xl rounded-tl-sm border border-stone-200/80 bg-stone-50/70 px-4 py-3 text-sm text-ink leading-relaxed"
                  }
                >
                  {msg.content
                    ? msg.role === "assistant"
                      ? renderFormattedText(msg.content)
                      : msg.content
                    : streaming
                      ? <Loader2 className="h-4 w-4 animate-spin text-brand-500" />
                      : ""}
                </div>

                {msg.tool_trace && msg.tool_trace.length > 0 && (
                  <ToolTraceList trace={msg.tool_trace} />
                )}

                {msg.preview && (
                  <div className="mt-2.5 rounded-2xl border border-brand-200 bg-brand-50/40 p-3.5 text-xs space-y-2">
                    <div className="flex items-center justify-between font-bold text-ink">
                      <span>Order Preview · {msg.preview.restaurant.name}</span>
                      <span>{formatINR(msg.preview.total)}</span>
                    </div>
                    {msg.preview.requires_high_value_confirm && (
                      <div className="flex items-center gap-1.5 rounded-lg bg-amber-100/80 px-2.5 py-1.5 text-amber-900 font-semibold">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                        Above ₹{msg.preview.high_value_threshold} — explicit secondary confirmation required!
                      </div>
                    )}
                    <div className="flex gap-2">
                      <button
                        onClick={() =>
                          sendMessage(
                            msg.preview?.requires_high_value_confirm
                              ? "Confirm high value order"
                              : "Yes, place the order"
                          )
                        }
                        className="rounded-lg bg-brand-600 px-3 py-1.5 font-semibold text-white hover:bg-brand-700"
                      >
                        {msg.preview.requires_high_value_confirm ? "Confirm High-Value Order" : "Confirm & Place Order"}
                      </button>
                      <button
                        onClick={() => navigate("/confirm")}
                        className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 font-semibold text-stone-700 hover:bg-stone-50"
                      >
                        Full Review
                      </button>
                    </div>
                  </div>
                )}

                {msg.order && (
                  <div className="mt-2.5 rounded-2xl border border-emerald-200 bg-emerald-50/60 p-3.5 text-xs flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-emerald-800 font-semibold">
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                      <span>
                        Order {msg.order.order_id} · {msg.order.status}
                      </span>
                    </div>
                    <button
                      onClick={() => navigate(`/orders/${msg.order?.order_id}`)}
                      className="rounded-lg bg-emerald-600 px-3 py-1 font-semibold text-white hover:bg-emerald-700"
                    >
                      Track Live
                    </button>
                  </div>
                )}

                {msg.suggested_replies && msg.suggested_replies.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {msg.suggested_replies.map((sr) => (
                      <button
                        key={sr}
                        disabled={streaming}
                        onClick={() => sendMessage(sr)}
                        className="rounded-full border border-stone-200 bg-white px-3 py-1 text-[11px] font-semibold text-stone-700 hover:border-brand-300 hover:text-brand-700"
                      >
                        {sr}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {msg.role === "user" && (
                <div className="order-2 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-stone-200 text-stone-700 mt-0.5">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="border-t border-stone-100 bg-white p-3.5">
          {liveStatus && (
            <div className="mb-2 flex items-center gap-2 text-[11px] font-medium text-brand-700 px-1">
              <Loader2 className="h-3 w-3 animate-spin" />
              {liveStatus}
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input);
            }}
            className="flex gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={streaming}
              placeholder='Ask Genie... e.g. "Spicy veg under ₹300, no peanuts"'
              className="flex-1 rounded-2xl border border-stone-200 bg-stone-50 px-4 py-3 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              className="flex items-center gap-1.5 rounded-2xl bg-brand-600 px-5 py-3 text-sm font-bold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              Send
            </button>
          </form>
        </div>
      </div>

      {/* Live Cart Sidebar */}
      <aside className="lg:col-span-4 space-y-4">
        <CartPanel compact />
        <div className="rounded-2xl border border-stone-200/80 bg-white p-4 text-xs shadow-soft space-y-2">
          <div className="font-bold text-ink flex items-center gap-1.5">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            Active Safety Guardrails
          </div>
          <p className="text-muted">
            Diet: <strong className="text-ink capitalize">{user?.profile?.diet || "veg"}</strong> ·
            Allergens:{" "}
            <strong className="text-ink">
              {user?.profile?.allergens?.length ? user.profile.allergens.join(", ") : "none"}
            </strong>
          </p>
          <p className="text-muted">
            Orders above <strong>₹2,000</strong> require double confirmation. Untrusted restaurant descriptions are sanitized automatically.
          </p>
        </div>
      </aside>
    </div>
  );
}
