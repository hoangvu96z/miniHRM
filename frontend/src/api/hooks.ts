import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { http } from "./http"
import type {
  CandidateDetail,
  CandidateListItem,
  CandidateStatus,
  Credits,
  Criterion,
  HardFilters,
  Job,
  JobListItem,
  Me,
  Progress,
  UploadResult,
} from "./types"

export const keys = {
  me: ["me"] as const,
  jobs: ["jobs"] as const,
  job: (id: string) => ["job", id] as const,
  progress: (id: string) => ["progress", id] as const,
  candidates: (id: string) => ["candidates", id] as const,
  candidate: (id: string) => ["candidate", id] as const,
  credits: ["credits"] as const,
}

export function useMe() {
  return useQuery({ queryKey: keys.me, queryFn: () => http.get<Me>("/api/me"), retry: false })
}

export function useLogin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { email: string; password: string }) => http.post<Me>("/api/auth/login", body),
    onSuccess: (me) => qc.setQueryData(keys.me, me),
  })
}

export function useRegister() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { company_name: string; full_name: string; email: string; password: string }) =>
      http.post<Me>("/api/auth/register", body),
    onSuccess: (me) => qc.setQueryData(keys.me, me),
  })
}

export function useLogout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => http.post<void>("/api/auth/logout"),
    onSuccess: () => qc.clear(),
  })
}

export function useJobs() {
  return useQuery({ queryKey: keys.jobs, queryFn: () => http.get<JobListItem[]>("/api/jobs") })
}

export function useJob(id: string) {
  return useQuery({
    queryKey: keys.job(id),
    queryFn: () => http.get<Job>(`/api/jobs/${id}`),
    refetchInterval: (q) => (q.state.data?.criteria_status === "suggesting" ? 2000 : false),
  })
}

export function useCreateJob() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { title: string; jd_text: string }) => http.post<Job>("/api/jobs", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.jobs }),
  })
}

export function useUpdateJob(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { title?: string; jd_text?: string }) => http.patch<Job>(`/api/jobs/${id}`, body),
    onSuccess: (job) => qc.setQueryData(keys.job(id), job),
  })
}

export function useSuggestCriteria(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => http.post<Job>(`/api/jobs/${id}/criteria/suggest`),
    onSuccess: (job) => qc.setQueryData(keys.job(id), job),
  })
}

export function useSaveCriteria(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { criteria: Criterion[]; hard_filters: HardFilters }) =>
      http.put<Job>(`/api/jobs/${id}/criteria`, body),
    onSuccess: (job) => {
      qc.setQueryData(keys.job(id), job)
      void qc.invalidateQueries({ queryKey: keys.candidates(id) })
    },
  })
}

export function useUpload(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (files: File[]) => {
      const fd = new FormData()
      for (const f of files) fd.append("files", f, f.name)
      return http.post<UploadResult>(`/api/jobs/${id}/cvs`, fd)
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: keys.progress(id) })
      void qc.invalidateQueries({ queryKey: keys.me })
    },
  })
}

export function useProgress(id: string) {
  return useQuery({
    queryKey: keys.progress(id),
    queryFn: () => http.get<Progress>(`/api/jobs/${id}/progress`),
    refetchInterval: (q) => {
      const p = q.state.data
      return p && (p.queued > 0 || p.processing > 0 || p.unzipping > 0) ? 2500 : false
    },
  })
}

export function useRetryFailed(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => http.post<{ count: number }>(`/api/jobs/${id}/retry-failed`),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.progress(id) }),
  })
}

export function useRescore(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => http.post<{ count: number }>(`/api/jobs/${id}/rescore`),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.progress(id) }),
  })
}

export type CandidateFilters = {
  status?: CandidateStatus | ""
  min_score?: number | ""
  passed_only?: boolean
  hide_duplicates?: boolean
  sort?: "score" | "years" | "created"
}

export function useCandidates(id: string, f: CandidateFilters, refreshMs: number | false) {
  const params = new URLSearchParams({ limit: "200" })
  if (f.status) params.set("status", f.status)
  if (f.min_score !== undefined && f.min_score !== "") params.set("min_score", String(f.min_score))
  if (f.passed_only) params.set("passed_only", "true")
  if (f.hide_duplicates === false) params.set("hide_duplicates", "false")
  if (f.sort) params.set("sort", f.sort)
  return useQuery({
    queryKey: [...keys.candidates(id), params.toString()],
    queryFn: () =>
      http.get<{ items: CandidateListItem[]; total: number }>(`/api/jobs/${id}/candidates?${params}`),
    refetchInterval: refreshMs,
  })
}

export function useCandidate(id: string | null) {
  return useQuery({
    queryKey: keys.candidate(id ?? ""),
    queryFn: () => http.get<CandidateDetail>(`/api/candidates/${id}`),
    enabled: !!id,
  })
}

export function useUpdateCandidate(jobId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; status?: CandidateStatus; note?: string }) =>
      http.patch<CandidateDetail>(`/api/candidates/${id}`, body),
    onSuccess: (c) => {
      qc.setQueryData(keys.candidate(c.id), c)
      void qc.invalidateQueries({ queryKey: keys.candidates(jobId) })
    },
  })
}

export function useBulkStatus(jobId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { ids: string[]; status: CandidateStatus }) =>
      http.post<{ count: number }>(`/api/jobs/${jobId}/candidates/bulk-status`, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.candidates(jobId) }),
  })
}

export function useCredits() {
  return useQuery({ queryKey: keys.credits, queryFn: () => http.get<Credits>("/api/credits") })
}
