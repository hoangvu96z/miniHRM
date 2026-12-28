export type Tier = "high" | "mid" | "low" | "none"

export function tierOf(score: number | null | undefined): Tier {
  if (score === null || score === undefined) return "none"
  if (score >= 70) return "high"
  if (score >= 40) return "mid"
  return "low"
}

export const TIER_LABEL: Record<Tier, string> = {
  high: "Rất phù hợp",
  mid: "Có thể xem xét",
  low: "Ít phù hợp",
  none: "Chưa chấm",
}

// CSS variable per tier, used for rings, bars and dots.
export const TIER_COLOR: Record<Tier, string> = {
  high: "var(--success)",
  mid: "var(--warning)",
  low: "var(--destructive)",
  none: "var(--border)",
}

export function criterionTier(score10: number): Tier {
  return tierOf(score10 * 10)
}
