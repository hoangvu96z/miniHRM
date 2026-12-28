// Mirrors backend/app/api/schemas.py. Keep in sync.
export type Role = "owner" | "hr" | "manager" | "employee"
export type Me = {
  user_id: string
  email: string
  full_name: string
  company_id: string
  company_name: string
  role: Role
  employee_id: string | null
  credit_balance: number
  credits_available: number
}

export type CriterionKind = "must" | "nice"
export type Criterion = {
  id: string
  name: string
  description: string
  kind: CriterionKind
  weight: number
}

export type DegreeLevel = "none" | "high_school" | "college" | "bachelor" | "master" | "phd"
export type HardFilters = {
  min_years_experience: number | null
  max_years_experience: number | null
  locations: string[]
  min_degree: DegreeLevel | null
}

export type Job = {
  id: string
  title: string
  jd_text: string
  criteria: Criterion[]
  hard_filters: HardFilters
  criteria_version: number
  criteria_status: "idle" | "suggesting" | "failed"
  status: "open" | "closed"
  created_at: string
}

export type JobListItem = {
  id: string
  title: string
  status: string
  created_at: string
  cv_total: number
  cv_done: number
  cv_pending: number
  cv_failed: number
  passed: number
}

export type UploadResult = {
  accepted: number
  zips: number
  duplicates: string[]
  rejected: { name: string; code: string }[]
}

export type Progress = {
  total: number
  queued: number
  processing: number
  done: number
  failed: number
  no_credit: number
  unzipping: number
  failures: { cv_file_id: string; name: string; code: string; message: string }[]
}

export type CandidateStatus = "new" | "shortlisted" | "rejected"

export type CandidateListItem = {
  id: string
  name: string | null
  total: number | null
  passed_hard_filter: boolean | null
  hard_filter_reasons: string[]
  years_experience: number | null
  location: string
  headline: string
  top_skills: string[]
  cv_language: string | null
  status: CandidateStatus
  is_duplicate: boolean
  stale_score: boolean
  file_name: string
}

export type BreakdownItem = {
  criterion_id: string
  name: string
  kind: CriterionKind
  weight: number
  score: number
  model_score: number
  reason: string
  evidence: string
  evidence_verified: boolean
}

export type CandidateDetail = CandidateListItem & {
  job_id: string
  email: string | null
  phone: string | null
  profile: {
    skills?: string[]
    languages?: string[]
    highest_degree?: DegreeLevel
    experiences?: { title: string; company: string; start: string | null; end: string | null }[]
    education?: { school: string; degree: string; major: string; year: string | null }[]
  }
  breakdown: BreakdownItem[]
  summary: string
  note: string
  file_mime: string
  extract_method: string | null
  duplicate_of_id: string | null
  model: string | null
}

export type LedgerItem = { id: string; delta: number; reason: string; note: string; created_at: string }
export type Credits = { balance: number; available: number; items: LedgerItem[] }
