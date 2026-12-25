import React from "react";

type Tone = "green" | "amber" | "red" | "neutral";

interface StatusBadgeProps {
  label: string;
  tone: Tone;
}

const TONE_STYLES: Record<Tone, React.CSSProperties> = {
  green: {
    color: "var(--pt-green-text)",
    backgroundColor: "var(--pt-green-bg)",
    borderColor: "var(--pt-green-border)",
  },
  amber: {
    color: "var(--pt-amber-text)",
    backgroundColor: "var(--pt-amber-bg)",
    borderColor: "var(--pt-amber-border)",
  },
  red: {
    color: "var(--pt-red-text)",
    backgroundColor: "var(--pt-red-bg)",
    borderColor: "var(--pt-red-border)",
  },
  neutral: {
    color: "var(--pt-neutral-text)",
    backgroundColor: "var(--pt-neutral-bg)",
    borderColor: "var(--pt-neutral-border)",
  },
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({ label, tone }) => {
  return (
    <span
      className="inline-flex items-center px-2 py-0.5 text-xs font-medium border rounded-[6px] whitespace-nowrap"
      style={TONE_STYLES[tone]}
    >
      {label}
    </span>
  );
};

export function paperStatusTone(status: string): Tone {
  switch (status) {
    case "completed":
      return "green";
    case "extracting":
    case "analysing":
      return "amber";
    case "failed":
      return "red";
    default:
      return "neutral";
  }
}

export function paperStatusLabel(status: string, stage?: string): string {
  switch (status) {
    case "uploaded":
      return "Uploaded";
    case "extracting":
      return stage || "Extracting";
    case "analysing":
      return stage || "Analysing";
    case "completed":
      return "Completed";
    case "failed":
      return "Failed";
    default:
      return status;
  }
}

export function verificationTone(status: string): Tone {
  if (status === "verified") return "green";
  if (status === "partial") return "amber";
  return "neutral";
}

export function reproducibilityTone(status: string): Tone {
  if (status === "available") return "green";
  if (status === "partially_specified") return "amber";
  return "neutral";
}

export function reproducibilityLabel(status: string): string {
  switch (status) {
    case "available":
      return "Available";
    case "partially_specified":
      return "Partially specified";
    case "not_specified":
      return "Not specified";
    case "not_applicable":
      return "Not applicable";
    default:
      return status;
  }
}

export function comparabilityTone(level: string): Tone {
  if (level === "directly_comparable") return "green";
  if (level === "partially_comparable") return "amber";
  return "red";
}

export function comparabilityLabel(level: string): string {
  switch (level) {
    case "directly_comparable":
      return "Directly comparable";
    case "partially_comparable":
      return "Partially comparable";
    case "not_directly_comparable":
      return "Not directly comparable";
    default:
      return level;
  }
}
