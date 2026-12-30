"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Copy, Download, Lock, Search, Terminal, Unlock } from "lucide-react";
import { buildMediaUrl } from "@/lib/api";
import { LogEntry, UICustomizationConfig } from "@/types/pipeline";

interface LiveProcessLogPanelProps {
  logs: LogEntry[];
  config: UICustomizationConfig;
}

const FILTER_TAGS = ["ALL", "PROGRESS", "DOWNLOAD", "CLIP", "INTERVAL", "HISTORY", "INGEST", "LINE", "MODEL", "WARN/ERR"] as const;

export default function LiveProcessLogPanel({ logs, config }: LiveProcessLogPanelProps) {
  const [activeFilter, setActiveFilter] = useState<string>("ALL");
  const [query, setQuery] = useState("");
  const [autoScroll, setAutoScroll] = useState(true);
  const [copied, setCopied] = useState(false);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return logs.filter((entry) => {
      if (activeFilter === "WARN/ERR") {
        if (entry.level !== "WARN" && entry.level !== "ERROR") return false;
      } else if (activeFilter !== "ALL") {
        if (entry.tag !== activeFilter) return false;
      }
      if (q && !entry.formatted.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [logs, activeFilter, query]);

  useEffect(() => {
    if (autoScroll && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [filtered, autoScroll]);

  if (!config.widgets.processLogs) return null;

  const rawLogUrl = buildMediaUrl(config.backendUrl, "/api/logs/raw");

  const handleCopy = () => {
    const text = filtered.map((e) => e.formatted).join("\n");
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    });
  };

  return (
    <section
      id="process-logs-section"
      className="overflow-hidden rounded-2xl border"
      style={{
        backgroundColor: "var(--ui-surface)",
        borderColor: "var(--ui-border)",
      }}
    >
      <div
        className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3"
        style={{ borderColor: "var(--ui-border)" }}
      >
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4" style={{ color: "var(--ui-accent)" }} />
          <h2 className="text-sm font-black uppercase tracking-wide">
            Live RunPod & CI/CD Process Log Stream
          </h2>
          <span
            className="rounded px-2 py-0.5 font-mono text-[11px] font-black text-black"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            {filtered.length} / {logs.length}
          </span>
        </div>

        <div className="flex w-full flex-wrap items-center gap-2 text-xs sm:w-auto">
          <div
            className="flex min-w-0 flex-1 items-center gap-1.5 rounded-lg border px-2.5 py-1 sm:flex-initial"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
            }}
          >
            <Search className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--ui-muted)" }} />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter logs..."
              className="w-full min-w-0 bg-transparent text-xs outline-none sm:w-44"
            />
          </div>

          <button
            onClick={() => setAutoScroll((a) => !a)}
            className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 font-bold transition"
            style={{
              backgroundColor: autoScroll ? "var(--ui-accent)" : "var(--ui-surface-alt)",
              borderColor: "var(--ui-accent)",
              color: autoScroll ? "#000000" : "var(--ui-text)",
            }}
          >
            {autoScroll ? <Lock className="h-3 w-3" /> : <Unlock className="h-3 w-3" />}
            Follow
          </button>

          <button
            onClick={handleCopy}
            className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 font-bold transition hover:opacity-85"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
            }}
          >
            <Copy className="h-3 w-3" />
            {copied ? "Copied!" : "Copy"}
          </button>

          <a
            href={rawLogUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 font-bold transition hover:opacity-85"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
            }}
          >
            <Download className="h-3 w-3" style={{ color: "var(--ui-accent)" }} />
            process.log
          </a>
        </div>
      </div>

      <div
        className="no-scrollbar flex items-center gap-1.5 overflow-x-auto border-b px-3 py-2 text-[11px] sm:flex-wrap sm:overflow-visible sm:px-4"
        style={{
          backgroundColor: "var(--ui-surface-alt)",
          borderColor: "var(--ui-border)",
        }}
      >
        {FILTER_TAGS.map((tag) => {
          const active = activeFilter === tag;
          return (
            <button
              key={tag}
              onClick={() => setActiveFilter(tag)}
              className="shrink-0 rounded-md px-2.5 py-1 font-mono font-black transition"
              style={{
                backgroundColor: active ? "var(--ui-accent)" : "transparent",
                color: active ? "#000000" : "var(--ui-muted)",
              }}
            >
              {tag}
            </button>
          );
        })}
      </div>

      <div
        ref={scrollRef}
        className="h-[360px] overflow-y-auto bg-[#050505] p-4 font-mono text-xs leading-relaxed text-white"
      >
        {filtered.length === 0 ? (
          <div className="text-neutral-500">
            Waiting for RunPod GPU pipeline log entries...
          </div>
        ) : (
          filtered.map((entry) => (
            <div
              key={entry.seq}
              className="whitespace-pre-wrap border-b border-white/[0.05] py-0.5 hover:bg-white/[0.04]"
            >
              <span className="text-neutral-500">[{entry.iso.slice(11, 19)}]</span>{" "}
              <span
                className={`font-black ${
                  entry.level === "OK" || entry.level === "WARN"
                    ? "text-[#FFD600]"
                    : entry.level === "ERROR"
                    ? "bg-[#FFD600] px-1 text-black"
                    : "text-white"
                }`}
              >
                [{entry.level.padEnd(5, " ")}]
              </span>{" "}
              <span className="font-bold text-[#FFD600]">
                [{entry.tag.padEnd(9, " ")}]
              </span>{" "}
              <span className="text-neutral-100">{entry.message}</span>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
