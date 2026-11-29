export default function DashboardLoading() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="h-8 w-64 rounded-lg bg-[#E7EAF0] dark:bg-[#1F2937]" />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="h-28 rounded-xl bg-white border border-[#E7EAF0] dark:bg-[#111827] dark:border-[#1F2937]" />
        <div className="h-28 rounded-xl bg-white border border-[#E7EAF0] dark:bg-[#111827] dark:border-[#1F2937]" />
        <div className="h-28 rounded-xl bg-white border border-[#E7EAF0] dark:bg-[#111827] dark:border-[#1F2937]" />
      </div>
      <div className="h-64 rounded-xl bg-white border border-[#E7EAF0] dark:bg-[#111827] dark:border-[#1F2937]" />
    </div>
  );
}
