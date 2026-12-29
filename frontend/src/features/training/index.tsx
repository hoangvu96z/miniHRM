import { BookOpenCheckIcon, GraduationCapIcon } from "lucide-react"
import type { FeatureDef } from "@/features/registry"
import { MyTrainingPage, QuizPage } from "@/features/training/MyTrainingPage"
import { TrainingPage } from "@/features/training/TrainingPage"

export const feature: FeatureDef = {
  id: "training",
  group: "grow",
  nav: [
    { to: "/training", label: "Đào tạo", icon: GraduationCapIcon, order: 20 },
    { to: "/training/my", label: "Bài kiểm tra của tôi", icon: BookOpenCheckIcon, minRole: "employee", order: 21 },
  ],
  routes: [
    { path: "/training", element: <TrainingPage /> },
    { path: "/training/my", element: <MyTrainingPage /> },
    { path: "/training/my/:courseId", element: <QuizPage /> },
  ],
}
