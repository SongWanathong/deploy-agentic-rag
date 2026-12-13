"use client";

import { useState } from "react";
import clsx from "clsx";
import { getCsrfToken } from "@/lib/csrf";
import type { ChatMessage, Citation } from "@/types/rag";
import { CitationBadge } from "./CitationBadge";

interface ChatPanelProps {
  messages: ChatMessage[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  disabled: boolean;
  hasDocuments: boolean;
}

const SAMPLE_PROMPTS = [
  "What is this paper about?",
  "What is the difference between DeepSeek-R1 and DeepSeek-R1-Zero?",
  "What is RL and how does it help reasoning?",
];

export function ChatPanel({
  messages,
  setMessages,
  disabled,
  hasDocuments,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function sendQuestion(questionText: string) {
    const trimmed = questionText.trim();
    if (!trimmed || disabled || isStreaming) {
      return;
    }

    setErrorMsg(null);
    setInput("");
    setIsStreaming(true);

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: trimmed,
      citations: [],
    };
    const assistantId = `assistant-${Date.now()}`;
    const assistantPlaceholder: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      citations: [],
    };

    setMessages((prev) => [...prev, userMsg, assistantPlaceholder]);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": getCsrfToken(),
        },
        body: JSON.stringify({ message: trimmed }),
      });

      if (!res.ok || !res.body) {
        throw new Error("ไม่สามารถเชื่อมต่อระบบสนทนาได้");
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) {
          break;
        }
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() ?? "";

        for (const rawEvent of events) {
          const line = rawEvent.trim();
          if (!line.startsWith("data:")) {
            continue;
          }
          const payload = JSON.parse(line.slice(5).trim()) as {
            type: string;
            content?: string;
            citations?: Citation[];
            message?: string;
          };

          if (payload.type === "token" && payload.content) {
            const delta = payload.content;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + delta } : m,
              ),
            );
          } else if (payload.type === "citations" && payload.citations) {
            const nextCitations = payload.citations;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, citations: nextCitations } : m,
              ),
            );
          } else if (payload.type === "error") {
            setErrorMsg(payload.message ?? "เกิดข้อผิดพลาดในการสร้างคำตอบ");
          }
        }
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "เกิดข้อผิดพลาดในการสตรีมคำตอบ",
      );
    } finally {
      setIsStreaming(false);
    }
  }

  return (
    <section className="flex min-h-[540px] flex-col rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
        <div>
          <h2 className="text-sm font-bold">Agentic RAG Chat</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            PydanticAI · Hybrid Search (pgvector + BM25) · FlashRank
          </p>
        </div>
        <span
          className={clsx(
            "rounded-full px-2.5 py-0.5 text-xs font-semibold",
            isStreaming
              ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
              : "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
          )}
        >
          {isStreaming ? "กำลังสตรีม..." : "พร้อมใช้งาน"}
        </span>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-start justify-center gap-3 py-8 text-sm text-slate-600 dark:text-slate-300">
            <p className="font-medium">
              {hasDocuments
                ? "เลือกตัวอย่างคำถามด้านล่าง หรือพิมพ์คำถามของคุณเอง:"
                : "เริ่มต้นโดยอัปโหลดไฟล์ PDF ด้านซ้าย แล้วถามคำถามเกี่ยวกับเอกสาร"}
            </p>
            <div className="flex flex-wrap gap-2">
              {SAMPLE_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={disabled || !hasDocuments || isStreaming}
                  onClick={() => void sendQuestion(prompt)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-left text-xs hover:border-indigo-400 hover:bg-indigo-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={clsx(
                "flex flex-col gap-2 rounded-xl px-4 py-3 text-sm",
                msg.role === "user"
                  ? "ml-auto max-w-[85%] bg-indigo-600 text-white"
                  : "mr-auto max-w-[92%] border border-slate-200 bg-slate-50 text-slate-900 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-100",
              )}
            >
              <div className="whitespace-pre-wrap leading-relaxed">
                {msg.content || (msg.role === "assistant" && isStreaming ? "..." : "")}
              </div>

              {msg.role === "assistant" && msg.citations.length > 0 && (
                <div className="flex flex-wrap gap-1.5 border-t border-slate-200 pt-2 dark:border-slate-700">
                  {msg.citations.map((cit, idx) => (
                    <CitationBadge
                      key={`${msg.id}-${cit.page_number}-${idx}`}
                      citation={cit}
                    />
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {errorMsg && (
        <div className="mx-4 mb-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700 dark:bg-red-950/60 dark:text-red-300">
          {errorMsg}
        </div>
      )}

      <form
        onSubmit={(ev) => {
          ev.preventDefault();
          void sendQuestion(input);
        }}
        className="flex gap-2 border-t border-slate-200 p-3 dark:border-slate-800"
      >
        <input
          type="text"
          value={input}
          onChange={(ev) => setInput(ev.target.value)}
          disabled={disabled || isStreaming || !hasDocuments}
          placeholder={
            hasDocuments
              ? "ถามคำถามจากเอกสารที่อัปโหลด..."
              : "กรุณาอัปโหลดไฟล์ PDF ก่อนเริ่มสนทนา"
          }
          className="flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm outline-none focus:border-indigo-500 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-950"
        />
        <button
          type="submit"
          disabled={disabled || isStreaming || !hasDocuments || !input.trim()}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          ส่ง
        </button>
      </form>
    </section>
  );
}
