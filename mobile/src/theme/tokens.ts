export const colors = {
  bg: "#EFF5FC",
  surface: "#FFFFFF",
  surfaceMuted: "#F6F9FE",
  navy: "#002970",
  navySoft: "#0B4299",
  primary: "#0E62F5", // Paytm-inspired bright royal blue
  primaryLight: "#E0F2FE",
  primaryDark: "#002970",
  paytmCyan: "#00BAF2",
  darkSpace: "#051329",
  darkSpaceCard: "#0B2247",
  scamDark: "#1B090D",
  scamRed: "#E11D48",
  accentBlue: "#0284C7",
  accentBlueSoft: "#E0F2FE",
  emerald: "#059669",
  emeraldBg: "#ECFDF5",
  emeraldBorder: "#6EE7B7",
  amber: "#D97706",
  amberBg: "#FFFBEB",
  amberBorder: "#FCD34D",
  coral: "#DC2626",
  coralBg: "#FEF2F2",
  coralBorder: "#FCA5A5",
  text: "#0B1B36",
  textSecondary: "#475569",
  textMuted: "#64748B",
  border: "#E2EBF6",
  borderStrong: "#C8DAF0",
  white: "#FFFFFF",
};

export const radii = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  pill: 999,
};

export const spacing = {
  xs: 6,
  sm: 10,
  md: 14,
  lg: 18,
  xl: 24,
};

export function formatInr(value: string | number): string {
  const num = typeof value === "number" ? value : parseFloat(value);
  if (Number.isNaN(num)) return String(value);
  return num.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function getWorkerGreeting(language: string, name?: string | null): string {
  const firstName = (name || "Friend").replace(/\s*\(Demo\)\s*/i, "").split(" ")[0];
  switch (language) {
    case "kn":
      return `ನಮಸ್ಕಾರ, ${firstName}`;
    case "hi":
      return `नमस्ते, ${firstName}`;
    case "ml":
      return `നമസ്കാരം, ${firstName}`;
    default:
      return `Hello, ${firstName}`;
  }
}
