/**
 * Lumina Analytics — Single Design System Tokens
 * Premium Light Enterprise Analytics SaaS Theme
 */

export const LUMINA_TOKENS = {
  colors: {
    light: {
      background: "#F7F8FC",
      surface: "#FFFFFF",
      surfaceMuted: "#F1F4F9",
      textPrimary: "#111827",
      textSecondary: "#667085",
      textMuted: "#98A2B3",
      border: "#E7EAF0",
      borderStrong: "#D0D5DD",
    },
    dark: {
      background: "#0B0F19",
      surface: "#111827",
      surfaceMuted: "#1A2234",
      textPrimary: "#F9FAFB",
      textSecondary: "#9CA3AF",
      textMuted: "#6B7280",
      border: "#1F2937",
      borderStrong: "#374151",
    },
    brand: {
      indigo: "#4F46E5",
      indigoHover: "#4338CA",
      indigoSoft: "rgba(79, 70, 229, 0.08)",
      teal: "#0EA5A4",
      tealHover: "#0D9488",
      tealSoft: "rgba(14, 165, 164, 0.08)",
    },
    semantic: {
      success: "#16A34A",
      successSoft: "rgba(22, 163, 74, 0.08)",
      warning: "#D97706",
      warningSoft: "rgba(217, 119, 6, 0.08)",
      danger: "#DC2626",
      dangerSoft: "rgba(220, 38, 38, 0.08)",
    },
  },
  typography: {
    pageTitle: "text-[28px] leading-[1.2] font-semibold tracking-tight",
    sectionTitle: "text-[18px] leading-[1.3] font-semibold tracking-tight",
    cardTitle: "text-[14px] leading-[1.4] font-semibold",
    body: "text-[14px] leading-[1.5]",
    metadata: "text-[12px] leading-[1.4]",
  },
  radius: {
    sm: "6px",
    md: "8px",
    lg: "12px",
    xl: "16px",
  },
  transitions: {
    fast: "150ms cubic-bezier(0.16, 1, 0.3, 1)",
    normal: "200ms cubic-bezier(0.16, 1, 0.3, 1)",
  },
} as const;
