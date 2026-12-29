import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { http } from "@/api/http"

export type Course = {
  id: string
  title: string
  filename: string
  status: "generating" | "draft" | "published" | "failed"
  error: string | null
  created_at: string
}
export type Question = { id?: string; question: string; options: string[]; correct_index: number; source_quote: string }
export type CourseDetail = Course & { questions: Question[] }
export type ResultRow = { employee_id: string; employee_name: string; best_score: number | null; total: number | null; attempts: number }
export type MyCourse = { course_id: string; title: string; best_score: number | null; total: number | null; attempts: number }
export type Quiz = { course_id: string; title: string; questions: { id: string; question: string; options: string[] }[] }
export type AttemptResult = {
  score: number
  total: number
  details: { question_id: string; chosen: number; correct_index: number; is_correct: boolean; source_quote: string }[]
}

const P = "/api/training"
const KEY = ["training"] as const

export const useCourses = () =>
  useQuery({
    queryKey: [...KEY, "courses"],
    queryFn: () => http.get<Course[]>(`${P}/courses`),
    refetchInterval: (q) => (q.state.data?.some((c) => c.status === "generating") ? 2500 : false),
  })
export const useCourse = (id: string | null) =>
  useQuery({
    queryKey: [...KEY, "course", id],
    queryFn: () => http.get<CourseDetail>(`${P}/courses/${id}`),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data?.status === "generating" ? 2500 : false),
  })
export const useResults = (id: string | null) =>
  useQuery({ queryKey: [...KEY, "results", id], queryFn: () => http.get<ResultRow[]>(`${P}/courses/${id}/results`), enabled: !!id })
export const useMyCourses = () =>
  useQuery({ queryKey: [...KEY, "my"], queryFn: () => http.get<MyCourse[]>(`${P}/my`) })
export const useQuiz = (id: string) =>
  useQuery({ queryKey: [...KEY, "quiz", id], queryFn: () => http.get<Quiz>(`${P}/my/${id}`) })

function useInvalidating<V, R>(fn: (v: V) => Promise<R>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries({ queryKey: KEY }) })
}

export const useUploadCourse = () =>
  useInvalidating(({ title, file }: { title: string; file: File }) => {
    const fd = new FormData()
    fd.append("title", title)
    fd.append("file", file, file.name)
    return http.post<Course>(`${P}/courses`, fd)
  })
export const useRegenerate = () => useInvalidating((id: string) => http.post<Course>(`${P}/courses/${id}/regenerate`))
export const useSaveQuestions = () =>
  useInvalidating(({ id, questions }: { id: string; questions: Question[] }) =>
    http.put<CourseDetail>(`${P}/courses/${id}/questions`, { questions }))
export const usePublish = () => useInvalidating((id: string) => http.post<Course>(`${P}/courses/${id}/publish`))
export const useAssignCourse = () =>
  useInvalidating(({ id, employee_ids }: { id: string; employee_ids: string[] }) =>
    http.post<{ assigned: number }>(`${P}/courses/${id}/assign`, { employee_ids }))
export const useAttempt = (id: string) =>
  useInvalidating((answers: number[]) => http.post<AttemptResult>(`${P}/my/${id}/attempt`, { answers }))
