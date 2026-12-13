"use client";

import { useRef, useState } from "react";
import clsx from "clsx";
import { getCsrfToken } from "@/lib/csrf";
import type { DocumentItem } from "@/types/rag";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

interface UploadDropzoneProps {
  documents: DocumentItem[];
  disabled: boolean;
  onUploaded: () => Promise<void>;
}

export function UploadDropzone({
  documents,
  disabled,
  onUploaded,
}: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);

  async function handleFile(file: File | undefined) {
    if (!file || disabled || isUploading) {
      return;
    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setIsError(true);
      setStatusMessage("รองรับเฉพาะไฟล์ .pdf เท่านั้น");
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setIsError(true);
      setStatusMessage("ขนาดไฟล์ต้องไม่เกิน 10 MB");
      return;
    }

    setIsUploading(true);
    setIsError(false);
    setStatusMessage("กำลังแปลง PDF ด้วย Docling และสร้าง Hybrid Index...");

    try {
      const formData = new FormData();
      formData.append("file", file);

      const res = await fetch("/api/documents", {
        method: "POST",
        headers: {
          "X-CSRF-Token": getCsrfToken(),
        },
        body: formData,
      });

      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail ?? "อัปโหลดเอกสารไม่สำเร็จ");
      }

      setStatusMessage(
        `สำเร็จ: ${payload.filename} (${payload.page_count} หน้า, ${payload.chunk_count} chunks)`,
      );
      await onUploaded();
    } catch (err) {
      setIsError(true);
      setStatusMessage(
        err instanceof Error ? err.message : "เกิดข้อผิดพลาดระหว่างอัปโหลด",
      );
    } finally {
      setIsUploading(false);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  }

  return (
    <aside className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div>
        <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500 dark:text-slate-400">
          เอกสารใน Session
        </h2>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          อัปโหลดไฟล์ PDF (เช่น DeepSeek-R1) ขนาดไม่เกิน 10 MB
        </p>
      </div>

      <div
        onDragOver={(ev) => {
          ev.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(ev) => {
          ev.preventDefault();
          setIsDragging(false);
          void handleFile(ev.dataTransfer.files[0]);
        }}
        className={clsx(
          "flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-5 text-center transition-colors",
          isDragging
            ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/40"
            : "border-slate-300 bg-slate-50 dark:border-slate-700 dark:bg-slate-950/40",
          (disabled || isUploading) && "opacity-60",
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          disabled={disabled || isUploading}
          onChange={(ev) => void handleFile(ev.target.files?.[0])}
          className="hidden"
        />
        <button
          type="button"
          disabled={disabled || isUploading}
          onClick={() => inputRef.current?.click()}
          className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isUploading ? "กำลังประมวลผล..." : "เลือกไฟล์ PDF"}
        </button>
        <span className="mt-2 text-xs text-slate-500 dark:text-slate-400">
          หรือลากไฟล์มาวางที่นี่
        </span>
      </div>

      {statusMessage && (
        <div
          className={clsx(
            "rounded-lg px-3 py-2 text-xs",
            isError
              ? "bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300"
              : "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300",
          )}
        >
          {statusMessage}
        </div>
      )}

      <ul className="flex flex-col gap-2">
        {documents.length === 0 ? (
          <li className="rounded-lg border border-slate-200 px-3 py-2.5 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
            ยังไม่มีเอกสารใน session นี้
          </li>
        ) : (
          documents.map((doc) => (
            <li
              key={doc.id}
              className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
            >
              <span className="truncate font-medium">{doc.filename}</span>
              <span className="shrink-0 rounded bg-slate-100 px-2 py-0.5 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                {doc.page_count} หน้า
              </span>
            </li>
          ))
        )}
      </ul>
    </aside>
  );
}
