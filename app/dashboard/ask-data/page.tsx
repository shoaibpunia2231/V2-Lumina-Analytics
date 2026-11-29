"use client";

import * as React from "react";
import { PageHeader } from "@/components/dashboard/page-header";
import { ApiStatusBadge } from "@/components/dashboard/api-status-badge";
import { EmptyState } from "@/components/dashboard/empty-state";
import { LoadingState } from "@/components/dashboard/loading-state";
import { analyticsApi, type Dataset, type AIConversationItem } from "@/lib/api/analytics-client";
import { useWorkspace } from "@/lib/workspace/workspace-context";
import {
  Send,
  Sparkles,
  User,
  Plus,
  MessageSquare,
  RotateCw,
  AlertCircle,
} from "lucide-react";

interface ChatMessage {
  id: string;
  sender: "user" | "bot";
  timestamp: string;
  text: string;
  structuredResult?: { columns: string[]; rows: (string | number)[][] };
  evidenceReferences?: Array<{ metric: string; value: any }>;
  suggestedFollowUps?: string[];
  error?: boolean;
}

function renderFormattedMessage(text: string) {
  const lines = text.split("\n");
  return (
    <div className="space-y-1.5 leading-relaxed">
      {lines.map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={idx} className="h-1" />;

        const headingMatch = trimmed.match(/^#{1,4}\s+(.+)$/);
        const content = headingMatch ? headingMatch[1] : trimmed;
        const isBullet = /^[-*]\s+/.test(content);
        const body = isBullet ? content.replace(/^[-*]\s+/, "") : content;

        const parts = body.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, pIdx) => {
          if (part.startsWith("**") && part.endsWith("**")) {
            return (
              <strong key={pIdx} className="font-semibold">
                {part.slice(2, -2)}
              </strong>
            );
          }
          if (part.startsWith("`") && part.endsWith("`")) {
            return (
              <code
                key={pIdx}
                className="rounded bg-black/5 px-1 py-0.5 font-mono text-[12px] dark:bg-white/10"
              >
                {part.slice(1, -1)}
              </code>
            );
          }
          return <React.Fragment key={pIdx}>{part}</React.Fragment>;
        });

        if (headingMatch) {
          return (
            <p key={idx} className="font-semibold text-[13px]">
              {parts}
            </p>
          );
        }
        if (isBullet) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[#0EA5A4] shrink-0" />
              <span>{parts}</span>
            </div>
          );
        }
        return <p key={idx}>{parts}</p>;
      })}
    </div>
  );
}

export default function AskDataPage() {
  const { activeWorkspaceId, loading: wsLoading } = useWorkspace();
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = React.useState<string>("");
  const [conversations, setConversations] = React.useState<AIConversationItem[]>([]);
  const [activeConversationId, setActiveConversationId] = React.useState<string>("");
  const [inputValue, setInputValue] = React.useState<string>("");
  const [loading, setLoading] = React.useState(true);
  const [isSending, setIsSending] = React.useState(false);
  const [apiMeta, setApiMeta] = React.useState<{ isLive: boolean; latencyMs?: number }>({
    isLive: false,
  });
  const [messages, setMessages] = React.useState<ChatMessage[]>([]);
  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  React.useEffect(() => {
    if (wsLoading) return;
    let active = true;
    async function initData() {
      setLoading(true);
      const [dsRes, cRes] = await Promise.all([
        analyticsApi.getDatasets(activeWorkspaceId || undefined),
        activeWorkspaceId
          ? analyticsApi.getConversations(activeWorkspaceId).catch(() => ({ success: false, data: [] }))
          : Promise.resolve({ success: false, data: [] }),
      ]);
      if (!active) return;

      const list = dsRes.data || [];
      setDatasets(list);
      setApiMeta({ isLive: dsRes.isLive, latencyMs: dsRes.latencyMs });
      if (list.length > 0) {
        setSelectedDatasetId(list[0].id);
        setMessages([
          {
            id: "welcome",
            sender: "bot",
            timestamp: "Ready",
            text: `Ask any analytical question about "${list[0].name}" (${list[0].rows.toLocaleString()} rows, ${list[0].columns} columns). Responses are grounded in computed dataset metrics.`,
            suggestedFollowUps: [
              "Summarize the key statistics of this dataset",
              "Which columns have missing values or anomalies?",
              "Show top correlations across numeric features",
            ],
          },
        ]);
      }

      if (cRes.data && Array.isArray(cRes.data)) {
        setConversations(cRes.data);
      }
      setLoading(false);
    }
    void initData();
    return () => {
      active = false;
    };
  }, [activeWorkspaceId, wsLoading]);

  const handleSelectConversation = async (convId: string) => {
    setActiveConversationId(convId);
    const res = await analyticsApi.getConversation(convId);
    const data = res.data as any;
    if (data?.messages) {
      setMessages(
        data.messages.map((m: any) => ({
          id: m.id,
          sender: m.role === "user" ? "user" : "bot",
          timestamp: new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          text: m.content,
          structuredResult: m.structured_result || m.structured_response,
          evidenceReferences: m.evidence_references,
        }))
      );
    }
  };

  const handleSendMessage = async (text?: string) => {
    const query = (text ?? inputValue).trim();
    if (!query || !selectedDatasetId || isSending) return;
    setInputValue("");

    const userMsg: ChatMessage = {
      id: "u-" + Date.now(),
      sender: "user",
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      text: query,
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsSending(true);

    try {
      const res = await analyticsApi.askData(
        query,
        selectedDatasetId,
        activeConversationId || undefined
      );
      setApiMeta({ isLive: res.isLive, latencyMs: res.latencyMs });
      if (res.success && res.data) {
        const d: any = res.data;
        if (d.conversation_id && d.conversation_id !== activeConversationId) {
          setActiveConversationId(d.conversation_id);
          if (activeWorkspaceId) {
            analyticsApi
              .getConversations(activeWorkspaceId)
              .then((cRes) => {
                if (Array.isArray(cRes.data)) setConversations(cRes.data);
              })
              .catch(() => {});
          }
        }
        setMessages((prev) => [
          ...prev,
          {
            id: "b-" + Date.now(),
            sender: "bot",
            timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
            text: d.answer || d.message || "Analysis completed.",
            structuredResult: d.structured_result || d.structured_response,
            evidenceReferences: d.evidence_references,
            suggestedFollowUps: d.suggested_follow_ups,
          },
        ]);
      } else {
        setMessages((prev) => [
          ...prev,
          {
            id: "e-" + Date.now(),
            sender: "bot",
            timestamp: "Error",
            text: res.message || "Unable to process question right now. Please retry.",
            error: true,
          },
        ]);
      }
    } catch (err: unknown) {
      setMessages((prev) => [
        ...prev,
        {
          id: "e-" + Date.now(),
          sender: "bot",
          timestamp: "Error",
          text: err instanceof Error ? err.message : "Network error while querying Ask Data.",
          error: true,
        },
      ]);
    } finally {
      setIsSending(false);
    }
  };

  if (!loading && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Ask Data"
          description="Query your datasets in natural language with evidence-grounded responses."
          breadcrumbs={[{ label: "Ask Data" }]}
        />
        <EmptyState
          icon={<MessageSquare className="h-5 w-5" />}
          title="No datasets yet"
          description="Upload a dataset first to ask analytical questions and inspect computed evidence."
          actionLabel="Upload Dataset"
          actionHref="/dashboard/datasets"
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Ask Data"
        description="Ask natural language questions backed by real dataset calculations and structured tables."
        breadcrumbs={[{ label: "Ask Data" }]}
        actions={
          <div className="flex items-center gap-2.5">
            <ApiStatusBadge isLive={apiMeta.isLive} latencyMs={apiMeta.latencyMs} />
          </div>
        }
      />

      {loading ? (
        <LoadingState message="Initializing Ask Data..." rows={4} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
          {/* Left Thread Sidebar */}
          <div className="lg:col-span-3 rounded-xl border border-[#E7EAF0] bg-white p-4 flex flex-col gap-3 dark:border-[#1F2937] dark:bg-[#111827]">
            <div>
              <label className="block text-[11px] font-medium text-[#667085] mb-1">Active Dataset</label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="w-full rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-2.5 py-1.5 text-xs font-medium text-[#111827] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              >
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>{ds.name}</option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={() => {
                setActiveConversationId("");
                setMessages([
                  {
                    id: "new-" + Date.now(),
                    sender: "bot",
                    timestamp: "Ready",
                    text: "New conversation started. Ask a question about your dataset.",
                    suggestedFollowUps: [
                      "Summarize this dataset",
                      "What are the top drivers or correlations?",
                    ],
                  },
                ]);
              }}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] py-2 text-xs font-medium text-[#111827] hover:border-[#4F46E5] dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
            >
              <Plus className="h-3.5 w-3.5" />
              New Thread
            </button>

            <div className="flex-1 overflow-y-auto space-y-1 max-h-[380px]">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-[#98A2B3] px-1">
                History ({conversations.length})
              </p>
              {conversations.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => handleSelectConversation(c.id)}
                  className={`w-full text-left rounded-lg px-2.5 py-2 text-xs truncate ${
                    activeConversationId === c.id
                      ? "bg-[#4F46E5]/10 text-[#4F46E5] font-medium"
                      : "text-[#667085] hover:bg-[#F7F8FC]"
                  }`}
                >
                  {c.title}
                </button>
              ))}
            </div>
          </div>

          {/* Right Chat Workspace */}
          <div className="lg:col-span-9 rounded-xl border border-[#E7EAF0] bg-white flex flex-col h-[600px] dark:border-[#1F2937] dark:bg-[#111827]">
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${msg.sender === "user" ? "justify-end" : "justify-start"}`}
                >
                  {msg.sender === "bot" && (
                    <div className="h-7 w-7 rounded-lg bg-[#4F46E5]/10 text-[#4F46E5] flex items-center justify-center shrink-0 mt-0.5">
                      <Sparkles className="h-4 w-4" />
                    </div>
                  )}

                  <div
                    className={`max-w-[82%] rounded-xl px-4 py-3 text-sm space-y-2.5 ${
                      msg.sender === "user"
                        ? "bg-[#4F46E5] text-white"
                        : msg.error
                        ? "border border-[#DC2626]/25 bg-[#DC2626]/5 text-[#DC2626]"
                        : "border border-[#E7EAF0] bg-[#F7F8FC] text-[#111827] dark:border-[#1F2937] dark:bg-[#0B0F19] dark:text-[#F9FAFB]"
                    }`}
                  >
                    {msg.error && <AlertCircle className="h-4 w-4 inline mr-1.5" />}
                    {msg.sender === "user" ? (
                      <p className="whitespace-pre-line leading-relaxed">{msg.text}</p>
                    ) : (
                      renderFormattedMessage(msg.text)
                    )}

                    {msg.structuredResult && msg.structuredResult.rows?.length > 0 && (
                      <div className="overflow-x-auto rounded-lg border border-[#E7EAF0] bg-white dark:border-[#374151] dark:bg-[#111827]">
                        <table className="w-full text-left text-xs font-mono">
                          <thead className="bg-[#F7F8FC] border-b border-[#E7EAF0] text-[#667085]">
                            <tr>
                              {msg.structuredResult.columns.map((c) => (
                                <th key={c} className="px-3 py-1.5">{c}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#E7EAF0]">
                            {msg.structuredResult.rows.slice(0, 10).map((r, rIdx) => (
                              <tr key={rIdx}>
                                {r.map((cell, cIdx) => (
                                  <td key={cIdx} className="px-3 py-1.5">{String(cell)}</td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                    {msg.evidenceReferences && msg.evidenceReferences.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {msg.evidenceReferences.map((ev, idx) => (
                          <span
                            key={idx}
                            className="rounded-md border border-[#E7EAF0] bg-white px-2 py-0.5 text-[11px] font-mono text-[#0EA5A4] dark:border-[#374151] dark:bg-[#111827]"
                          >
                            {ev.metric}: {String(ev.value)}
                          </span>
                        ))}
                      </div>
                    )}

                    {msg.suggestedFollowUps && msg.suggestedFollowUps.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {msg.suggestedFollowUps.map((q) => (
                          <button
                            key={q}
                            type="button"
                            onClick={() => handleSendMessage(q)}
                            className="rounded-full border border-[#E7EAF0] bg-white px-2.5 py-1 text-[11px] font-medium text-[#4F46E5] hover:border-[#4F46E5] transition-colors dark:border-[#374151] dark:bg-[#111827]"
                          >
                            {q}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>

                  {msg.sender === "user" && (
                    <div className="h-7 w-7 rounded-lg bg-[#F1F4F9] text-[#344054] flex items-center justify-center shrink-0 mt-0.5">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))}

              {isSending && (
                <div className="flex items-center gap-2 text-xs text-[#667085]">
                  <RotateCw className="h-3.5 w-3.5 animate-spin text-[#4F46E5]" />
                  <span>Querying dataset and grounding response...</span>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSendMessage();
              }}
              className="p-3 border-t border-[#E7EAF0] flex items-center gap-2 dark:border-[#1F2937]"
            >
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Ask a question about your dataset..."
                className="flex-1 rounded-lg border border-[#E7EAF0] bg-[#F7F8FC] px-3.5 py-2 text-sm text-[#111827] placeholder:text-[#98A2B3] focus:border-[#4F46E5] focus:outline-none dark:border-[#374151] dark:bg-[#0B0F19] dark:text-white"
              />
              <button
                type="submit"
                disabled={isSending || !inputValue.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                Ask
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
