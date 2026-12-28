import { createBrowserRouter, Navigate } from "react-router"

import { FEATURES } from "@/features/registry"
import { AppLayout } from "@/pages/AppLayout"
import { HomeRedirect } from "@/pages/HomeRedirect"
import { LoginPage, RegisterPage } from "@/pages/AuthPages"

export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  {
    element: <AppLayout />,
    children: [{ index: true, element: <HomeRedirect /> }, ...FEATURES.flatMap((f) => f.routes)],
  },
  { path: "*", element: <Navigate to="/" replace /> },
])
