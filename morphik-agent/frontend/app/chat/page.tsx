"use client";
import { useState, useRef, useEffect } from "react";
import { Send, ChevronDown, ChevronRight, Wrench } from "lucide-react";
import { queryAgent } from "@/lib/api";
import ReactMarkdown from "react-markdown";

type AgentEvent =
  | { type: "thinking"; iteration: number }
  | { type: "text"; content: string }
  | { type: "tool_call"; tool: string; args: Record<string, any> }
  | { type: "tool_result"; tool: string; result: string; elapsed_s: number }
  | { type: "final"; response: string; tool_history: any[]; content_blocks: any[] }
  | { type: "error"; message: string };

type Message = {
  role: "user" | "assistant";
  query?: string;
  events: AgentEvent[];
  final?: string;
  tool_history?: any[];
};

function ToolStep({ event }: { event: AgentEvent & { type: "tool_call" | "tool_result" } }) {
  const [open, setOpen] = useState(false);
  if (event.type === "tool_call") {
    return (
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 text-xs text-brand-400 hover:text-brand-300 mt-1"
      >
        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <Wrench size={12} />
        <span>Called <code className="font-mono">{event.tool}</code></span>
        {open && (
          <pre className="ml-4 text-gray-400 font-mono text-xs bg-gray-900 rounded p-2 mt-1 whitespace-pre-wrap">
            {JSON.stringify(event.args, null, 2)}
          </pre>
        )}
      </button>
    );
  }
  return (
    <p className="text-xs text-gray-500 ml-4">
      ↳ result in {event.elapsed_s}s
    </p>
  );
}

function AssistantMessage({ msg }: { msg: Message }) {
  const [showTools, setShowTools] = useState(false);
  const toolEvents = msg.events.filter(
    (e) => e.type === "tool_call" || e.type === "tool_result"
  ) as any[];

  return (
    <div className="bg-gray-900 rounded-xl p-4 max-w-3xl">
      {msg.final ? (
        <div className="prose prose-invert prose-sm max-w-none">
          <ReactMarkdown>{msg.final}</ReactMarkdown>
        </div>
      ) : (
        <p className="text-gray-400 text-sm animate-pulse">Thinking...</p>
      )}

      {toolEvents.length > 0 && (
        <div className="mt-3 border-t border-gray-800 pt-3">
          <button
            onClick={() => setShowTools(!showTools)}
            className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-400"
          >
            {showTools ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
            {toolEvents.filter((e) => e.type === "tool_call").length} tool calls
          </button>
          {showTools && (
            <div className="mt-2 space-y-1">
              {toolEvents.map((e, i) => <ToolStep key={i} event={e} />)}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const cancelRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = () => {
    if (!input.trim() || loading) return;
    const query = input.trim();
    setInput("");
    setLoading(true);

    const userMsg: Message = { role: "user", query, events: [] };
    const asstMsg: Message = { role: "assistant", events: [], final: "" };
    setMessages((prev) => [...prev, userMsg, asstMsg]);

    cancelRef.current = queryAgent(query, (event: AgentEvent) => {
      setMessages((prev) => {
        const msgs = [...prev];
        const last = { ...msgs[msgs.length - 1] };
        last.events = [...last.events, event];

        if (event.type === "final") {
          last.final = event.response;
          last.tool_history = event.tool_history;
          setLoading(false);
        }
        if (event.type === "text" && !last.final) {
          last.final = (last.final ?? "") + event.content;
        }
        msgs[msgs.length - 1] = last;
        return msgs;
      });
    });
  };

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.length === 0 && (
          <div className="text-center text-gray-500 mt-20">
            <p className="text-lg">Ask anything about your documents</p>
            <p className="text-sm mt-2">The agent will search, reason, and cite sources</p>
          </div>
        )}
        {messages.map((msg, i) =>
          msg.role === "user" ? (
            <div key={i} className="flex justify-end">
              <div className="bg-brand-600 rounded-xl px-4 py-2 max-w-lg text-white text-sm">
                {msg.query}
              </div>
            </div>
          ) : (
            <div key={i} className="flex justify-start">
              <AssistantMessage msg={msg} />
            </div>
          )
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="border-t border-gray-800 p-4">
        <div className="flex gap-3 max-w-3xl mx-auto">
          <input
            className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-4 py-2 text-white text-sm focus:outline-none focus:border-brand-500"
            placeholder="Ask a question about your documents..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && send()}
            disabled={loading}
          />
          <button
            onClick={send}
            disabled={loading || !input.trim()}
            className="bg-brand-600 hover:bg-brand-700 disabled:opacity-40 text-white rounded-lg px-4 py-2 transition-colors"
          >
            <Send size={18} />
          </button>
        </div>
      </div>
    </div>
  );
}
