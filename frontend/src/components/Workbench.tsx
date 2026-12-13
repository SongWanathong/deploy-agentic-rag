"use client";

import { useCallback, useEffect, useState } from "react";
import type { ChatMessage, DocumentItem } from "@/types/rag";
import { ChatPanel } from "./ChatPanel";
import { UploadDropzone } from "./UploadDropzone";

export function Workbench() {
  const [sessionReady, setSessionReady] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const loadWorkspaceData = useCallback(async () => {
    const [docsRes, chatRes] = await Promise.all([
      fetch("/api/documents", { cache: "no-store" }),
      fetch("/api/chat", { cache: "no-store" }),
    ]);

    if (docsRes.ok) {
      const docsPayload = (await docsRes.json()) as { documents?: DocumentItem[] };
      setDocuments(docsPayload.documents ?? []);
    }
    if (chatRes.ok) {
      const chatPayload = (await chatRes.json()) as { messages?: ChatMessage[] };
      setMessages(chatPayload.messages ?? []);
    }
  }, []);

  useEffect(() => {
    let active = true;

    async function bootstrap() {
      try {
        const res = await fetch("/api/sessions", {
          method: "POST",
          cache: "no-store",
        });
        if (!res.ok) {
          throw new Error("ไม่สามารถเริ่มต้น session ได้");
        }
        if (!active) {
          return;
        }
        setSessionReady(true);
        await loadWorkspaceData();
      } catch (err) {
        if (!active) {
          return;
        }
        setSessionError(
          err instanceof Error ? err.message : "เชื่อมต่อ backend ไม่สำเร็จ",
        );
      }
    }

    void bootstrap();
    return () => {
      active = false;
    };
  }, [loadWorkspaceData]);

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-6 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold tracking-tight sm:text-2xl">
            deploy-agentic-rag
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            FastAPI + PydanticAI + Docling + PostgreSQL pgvector + FlashRank
          </p>
        </div>
        <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
          {sessionReady ? "Session Active (HttpOnly Cookie)" : "กำลังเชื่อมต่อ..."}
        </span>
      </header>

      {sessionError && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/60 dark:text-red-300">
          {sessionError}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
        <UploadDropzone
          documents={documents}
          disabled={!sessionReady}
          onUploaded={loadWorkspaceData}
        />
        <ChatPanel
          messages={messages}
          setMessages={setMessages}
          disabled={!sessionReady}
          hasDocuments={documents.length > 0}
        />
      </div>
    </main>
  );
}
