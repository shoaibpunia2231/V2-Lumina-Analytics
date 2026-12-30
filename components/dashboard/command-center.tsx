"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import {
  Search,
  Database,
  FileText,
  Activity,
  Sparkles,
  ArrowRight,
  Compass,
  X,
  Loader2,
} from "lucide-react";
import { ALL_NAV_ITEMS } from "@/lib/constants/dashboard-nav";
import { analyticsApi } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";

interface CommandItem {
  id: string;
  title: string;
  subtitle: string;
  category: "Pages" | "Datasets" | "Reports" | "Jobs" | "Insights";
  href: string;
}

interface CommandCenterProps {
  open: boolean;
  onClose: () => void;
}

export function CommandCenter({ open, onClose }: CommandCenterProps) {
  const router = useRouter();
  const { activeWorkspaceId } = useWorkspace();
  const [query, setQuery] = React.useState("");
  const [selectedIndex, setSelectedIndex] = React.useState(0);
  const [loading, setLoading] = React.useState(false);
  const [dynamicItems, setDynamicItems] = React.useState<CommandItem[]>([]);
  const inputRef = React.useRef<HTMLInputElement>(null);

  // Load real workspace objects when opened
  React.useEffect(() => {
    if (!open) return;
    setQuery("");
    setSelectedIndex(0);
    setTimeout(() => inputRef.current?.focus(), 20);

    let active = true;
    async function indexObjects() {
      setLoading(true);
      try {
        const [dsRes, jobsRes, repRes] = await Promise.all([
          analyticsApi.getDatasets(activeWorkspaceId || undefined).catch(() => ({ success: false, data: [] })),
          analyticsApi.getJobs(activeWorkspaceId || undefined).catch(() => ({ success: false, data: [] })),
          activeWorkspaceId
            ? analyticsApi.getReports(activeWorkspaceId).catch(() => ({ success: false, data: { items: [] } }))
            : Promise.resolve({ success: false, data: { items: [] } }),
        ]);

        if (!active) return;
        const items: CommandItem[] = [];

        if (dsRes.data && Array.isArray(dsRes.data)) {
          dsRes.data.forEach((ds) => {
            items.push({
              id: `ds-${ds.id}`,
              title: ds.name,
              subtitle: `${ds.tier} · ${ds.rows.toLocaleString()} rows · ${ds.qualityScore === null ? "quality not checked" : `${ds.qualityScore}% quality`}`,
              category: "Datasets",
              href: `/dashboard/datasets?dataset=${encodeURIComponent(ds.id)}`,
            });
          });
        }

        if (repRes.data && Array.isArray(repRes.data.items)) {
          repRes.data.items.forEach((rep: any) => {
            items.push({
              id: `rep-${rep.id}`,
              title: rep.title || "Untitled Report",
              subtitle: `${rep.report_type || "executive"} · ${rep.status || "ready"}`,
              category: "Reports",
              href: `/dashboard/reports/${rep.id}`,
            });
          });
        }

        if (jobsRes.data && Array.isArray(jobsRes.data)) {
          jobsRes.data.slice(0, 12).forEach((job) => {
            items.push({
              id: `job-${job.id}`,
              title: job.name || job.id,
              subtitle: `${job.type} · ${job.status}`,
              category: "Jobs",
              href: "/dashboard/jobs",
            });
          });
        }

        setDynamicItems(items);
      } finally {
        if (active) setLoading(false);
      }
    }

    void indexObjects();
    return () => {
      active = false;
    };
  }, [open, activeWorkspaceId]);

  const pageItems: CommandItem[] = React.useMemo(
    () =>
      ALL_NAV_ITEMS.map((nav) => ({
        id: `nav-${nav.href}`,
        title: nav.label,
        subtitle: nav.description || nav.href,
        category: "Pages" as const,
        href: nav.href,
      })),
    []
  );

  const filtered = React.useMemo(() => {
    const q = query.trim().toLowerCase();
    const all = [...dynamicItems, ...pageItems];
    if (!q) return all.slice(0, 14);
    return all
      .filter(
        (item) =>
          item.title.toLowerCase().includes(q) ||
          item.subtitle.toLowerCase().includes(q) ||
          item.category.toLowerCase().includes(q)
      )
      .slice(0, 16);
  }, [query, dynamicItems, pageItems]);

  React.useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  React.useEffect(() => {
    if (!open) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIndex((i) => (filtered.length > 0 ? (i + 1) % filtered.length : 0));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIndex((i) => (filtered.length > 0 ? (i - 1 + filtered.length) % filtered.length : 0));
      } else if (e.key === "Enter" && filtered[selectedIndex]) {
        e.preventDefault();
        router.push(filtered[selectedIndex].href);
        onClose();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, filtered, selectedIndex, router, onClose]);

  if (!open) return null;

  const getCategoryIcon = (cat: CommandItem["category"]) => {
    switch (cat) {
      case "Datasets":
        return <Database className="h-4 w-4 text-[#0EA5A4]" />;
      case "Reports":
        return <FileText className="h-4 w-4 text-[#4F46E5]" />;
      case "Jobs":
        return <Activity className="h-4 w-4 text-[#D97706]" />;
      case "Insights":
        return <Sparkles className="h-4 w-4 text-[#4F46E5]" />;
      default:
        return <Compass className="h-4 w-4 text-[#667085]" />;
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4 bg-[#111827]/30 backdrop-blur-[2px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Global Command Center"
    >
      <div
        className="w-full max-w-xl rounded-xl border border-[#E7EAF0] bg-white shadow-2xl overflow-hidden dark:border-[#374151] dark:bg-[#111827]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3 border-b border-[#E7EAF0] dark:border-[#1F2937]">
          <Search className="h-4 w-4 text-[#667085] shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search datasets, reports, jobs, or jump to page..."
            className="flex-1 bg-transparent text-sm text-[#111827] placeholder:text-[#98A2B3] focus:outline-none dark:text-[#F9FAFB]"
          />
          {loading && <Loader2 className="h-4 w-4 animate-spin text-[#4F46E5]" />}
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-[#667085] hover:text-[#111827] hover:bg-[#F1F4F9] dark:hover:bg-[#1A2234]"
            aria-label="Close search"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-[380px] overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <div className="py-10 text-center text-sm text-[#667085]">
              No matching datasets, reports, jobs, or pages found for &ldquo;{query}&rdquo;.
            </div>
          ) : (
            <ul className="space-y-0.5">
              {filtered.map((item, idx) => {
                const active = idx === selectedIndex;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onMouseEnter={() => setSelectedIndex(idx)}
                      onClick={() => {
                        router.push(item.href);
                        onClose();
                      }}
                      className={`w-full flex items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-left transition-colors ${
                        active
                          ? "bg-[#4F46E5]/8 text-[#111827] dark:bg-[#4F46E5]/20 dark:text-white"
                          : "text-[#344054] hover:bg-[#F7F8FC] dark:text-[#D1D5DB] dark:hover:bg-[#1A2234]"
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F7F8FC] border border-[#E7EAF0] dark:bg-[#1A2234] dark:border-[#374151]">
                          {getCategoryIcon(item.category)}
                        </div>
                        <div className="min-w-0">
                          <p className="text-sm font-medium truncate">{item.title}</p>
                          <p className="text-xs text-[#667085] truncate dark:text-[#9CA3AF]">
                            {item.subtitle}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className="rounded-md bg-[#F1F4F9] px-2 py-0.5 text-[11px] font-medium text-[#667085] dark:bg-[#1A2234] dark:text-[#9CA3AF]">
                          {item.category}
                        </span>
                        {active && <ArrowRight className="h-3.5 w-3.5 text-[#4F46E5]" />}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="flex items-center justify-between px-4 py-2 border-t border-[#E7EAF0] bg-[#F7F8FC] text-[11px] text-[#667085] dark:border-[#1F2937] dark:bg-[#0B0F19]">
          <div className="flex items-center gap-3">
            <span>↑↓ Navigate</span>
            <span>↵ Open</span>
            <span>ESC Close</span>
          </div>
          <span>Lumina Command Center</span>
        </div>
      </div>
    </div>
  );
}
