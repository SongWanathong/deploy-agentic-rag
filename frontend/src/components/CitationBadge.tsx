"use client";

import { useState } from "react";
import clsx from "clsx";
import type { Citation } from "@/types/rag";

interface CitationBadgeProps {
  citation: Citation;
}

export function CitationBadge({ citation }: CitationBadgeProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="inline-flex flex-col items-start gap-1">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className={clsx(
          "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors",
          expanded
            ? "border-indigo-600 bg-indigo-600 text-white"
            : "border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950 dark:text-indigo-300",
        )}
      >
        <span>[p. {citation.page_number}]</span>
        <span className="max-w-36 truncate font-normal">
          {citation.section_title}
        </span>
      </button>

      {expanded && (
        <div className="mt-1 max-w-md rounded-lg border border-slate-200 bg-white p-2.5 text-xs text-slate-700 shadow-sm dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
          <div className="mb-1 font-semibold text-indigo-600 dark:text-indigo-400">
            หน้า {citation.page_number} · {citation.section_title}
          </div>
          <p className="leading-relaxed">{citation.snippet}</p>
        </div>
      )}
    </div>
  );
}
