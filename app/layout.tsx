import type { Metadata } from "next";
import "./globals.css";
import { LayoutShell } from "@/components/layout/layout-shell";
import { ThemeProvider } from "@/components/providers/theme-provider";

export const metadata: Metadata = {
  title: "Lumina Analytics | Enterprise Data Intelligence & Medallion Lakehouse",
  description:
    "AI-powered, multi-tenant Big Data Intelligence and Medallion Lakehouse platform. Automated data quality profiling, Bronze-Silver-Gold pipelines, machine learning, and evidence-grounded AI insights.",
  keywords: [
    "Big Data Intelligence",
    "Medallion Lakehouse",
    "Apache Parquet",
    "PySpark",
    "Data Quality Profiling",
    "Evidence Grounded AI",
    "Automated ETL",
    "Machine Learning Forecasting",
  ],
  authors: [{ name: "Lumina Analytics Architecture Team" }],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full antialiased light font-sans" suppressHydrationWarning>
      <body className="min-h-full flex flex-col bg-[#F7F8FC] text-[#111827] dark:bg-[#0B0F19] dark:text-[#F9FAFB] selection:bg-[#4F46E5]/15 selection:text-[#4F46E5]">
        <ThemeProvider>
          <LayoutShell>{children}</LayoutShell>
        </ThemeProvider>
      </body>
    </html>
  );
}
