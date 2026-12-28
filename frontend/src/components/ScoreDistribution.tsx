import { TIER_COLOR, TIER_LABEL, type Tier, tierOf } from "@/lib/score"

/** One stacked bar showing how many candidates fall in each fit band. */
export function ScoreDistribution({ scores }: { scores: (number | null)[] }) {
  const tiers: Tier[] = ["high", "mid", "low", "none"]
  const counts = Object.fromEntries(tiers.map((t) => [t, 0])) as Record<Tier, number>
  for (const s of scores) counts[tierOf(s)] += 1
  const total = scores.length || 1
  return (
    <div className="flex flex-col gap-3">
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-muted">
        {tiers.map((t) =>
          counts[t] ? (
            <div key={t} style={{ width: `${(counts[t] / total) * 100}%`, background: TIER_COLOR[t] }} />
          ) : null,
        )}
      </div>
      <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
        {tiers.filter((t) => t !== "none" || counts.none).map((t) => (
          <div key={t} className="flex items-center gap-2">
            <span className="size-2.5 rounded-full" style={{ background: TIER_COLOR[t] }} />
            <span className="text-muted-foreground">{TIER_LABEL[t]}</span>
            <span className="font-semibold tabular-nums">{counts[t]}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
