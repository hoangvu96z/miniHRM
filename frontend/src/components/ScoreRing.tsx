import { TIER_COLOR, tierOf } from "@/lib/score"
import { cn } from "@/lib/utils"

export function ScoreRing({ value, size = 44, className }: { value: number | null; size?: number; className?: string }) {
  const stroke = Math.max(3, Math.round(size / 11))
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const v = value === null ? 0 : Math.max(0, Math.min(100, value))
  const color = TIER_COLOR[tierOf(value)]
  return (
    <div className={cn("relative shrink-0", className)} style={{ width: size, height: size }} role="img"
      aria-label={value === null ? "Chưa có điểm" : `${Math.round(v)} trên 100 điểm`}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--muted)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke}
          strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - v / 100)} />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center font-semibold tabular-nums"
        style={{ fontSize: Math.round(size * 0.32) }}>
        {value === null ? "—" : Math.round(v)}
      </span>
    </div>
  )
}

export function ScoreBar({ value, max = 10 }: { value: number; max?: number }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100))
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
      <div className="h-full rounded-full" style={{ width: `${pct}%`, background: TIER_COLOR[tierOf(pct)] }} />
    </div>
  )
}
