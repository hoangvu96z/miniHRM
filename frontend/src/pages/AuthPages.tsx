import { CoinsIcon, QuoteIcon, ShieldCheckIcon, SparklesIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router"

import { useLogin, useRegister } from "@/api/hooks"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { t } from "@/lib/strings"

const POINTS = [
  { icon: SparklesIcon, text: "AI đọc CV tiếng Việt, tiếng Anh, PDF, Word" },
  { icon: QuoteIcon, text: "Mỗi điểm số kèm câu trích dẫn từ CV" },
  { icon: ShieldCheckIcon, text: "Thông tin cá nhân được che trước khi gửi AI" },
  { icon: CoinsIcon, text: "Trả theo CV, không thuê bao tháng" },
]

function AuthShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-svh lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-primary p-10 text-primary-foreground lg:flex">
        <div className="flex items-center gap-2 text-lg font-semibold">
          <div className="flex size-8 items-center justify-center rounded-lg bg-primary-foreground text-primary">
            <SparklesIcon />
          </div>
          {t.appName}
        </div>
        <div className="flex flex-col gap-6">
          <h2 className="text-3xl font-semibold leading-tight">Lọc 300 CV trong vài phút, có bằng chứng cho từng điểm số.</h2>
          <ul className="flex flex-col gap-3">
            {POINTS.map((p) => (
              <li key={p.text} className="flex items-center gap-3 opacity-90">
                <p.icon />
                {p.text}
              </li>
            ))}
          </ul>
        </div>
        <p className="text-sm opacity-70">Dữ liệu lưu tại Việt Nam.</p>
      </div>
      <div className="flex flex-col items-center justify-center gap-6 p-6">
        <div className="text-center lg:hidden">
          <div className="text-2xl font-semibold">{t.appName}</div>
          <div className="text-sm text-muted-foreground">{t.tagline}</div>
        </div>
        <div className="w-full max-w-sm">{children}</div>
      </div>
    </div>
  )
}

export function LoginPage() {
  const login = useLogin()
  const navigate = useNavigate()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")

  const submit = (e: FormEvent) => {
    e.preventDefault()
    login.mutate({ email, password }, { onSuccess: () => navigate("/jobs") })
  }

  return (
    <AuthShell>
      <Card>
        <CardHeader>
          <CardTitle>{t.login}</CardTitle>
        </CardHeader>
        <form onSubmit={submit}>
          <CardContent>
            <FieldGroup>
              {login.isError && (
                <Alert variant="destructive">
                  <AlertDescription>{login.error.message}</AlertDescription>
                </Alert>
              )}
              <Field>
                <FieldLabel htmlFor="email">{t.email}</FieldLabel>
                <Input id="email" type="email" autoComplete="email" required value={email}
                  onChange={(e) => setEmail(e.target.value)} />
              </Field>
              <Field>
                <FieldLabel htmlFor="password">{t.password}</FieldLabel>
                <Input id="password" type="password" autoComplete="current-password" required value={password}
                  onChange={(e) => setPassword(e.target.value)} />
              </Field>
            </FieldGroup>
          </CardContent>
          <CardFooter className="mt-6 flex-col gap-3">
            <Button type="submit" className="w-full" disabled={login.isPending}>
              {login.isPending && <Spinner data-icon="inline-start" />}
              {t.login}
            </Button>
            <p className="text-sm text-muted-foreground">
              {t.noAccount} <Link to="/register" className="text-primary underline-offset-4 hover:underline">{t.register}</Link>
            </p>
          </CardFooter>
        </form>
      </Card>
    </AuthShell>
  )
}

export function RegisterPage() {
  const reg = useRegister()
  const navigate = useNavigate()
  const [form, setForm] = useState({ company_name: "", full_name: "", email: "", password: "" })
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm({ ...form, [k]: e.target.value })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    reg.mutate(form, { onSuccess: () => navigate("/jobs") })
  }

  return (
    <AuthShell>
      <Card>
        <CardHeader>
          <CardTitle>{t.register}</CardTitle>
          <CardDescription>{t.registerHint}</CardDescription>
        </CardHeader>
        <form onSubmit={submit}>
          <CardContent>
            <FieldGroup>
              {reg.isError && (
                <Alert variant="destructive">
                  <AlertDescription>{reg.error.message}</AlertDescription>
                </Alert>
              )}
              <Field>
                <FieldLabel htmlFor="company">{t.companyName}</FieldLabel>
                <Input id="company" required value={form.company_name} onChange={set("company_name")} />
              </Field>
              <Field>
                <FieldLabel htmlFor="fullname">{t.fullName}</FieldLabel>
                <Input id="fullname" value={form.full_name} onChange={set("full_name")} />
              </Field>
              <Field>
                <FieldLabel htmlFor="email">{t.email}</FieldLabel>
                <Input id="email" type="email" autoComplete="email" required value={form.email} onChange={set("email")} />
              </Field>
              <Field>
                <FieldLabel htmlFor="password">{t.password}</FieldLabel>
                <Input id="password" type="password" autoComplete="new-password" required minLength={8}
                  value={form.password} onChange={set("password")} />
                <FieldDescription>{t.passwordHint}</FieldDescription>
              </Field>
            </FieldGroup>
          </CardContent>
          <CardFooter className="mt-6 flex-col gap-3">
            <Button type="submit" className="w-full" disabled={reg.isPending}>
              {reg.isPending && <Spinner data-icon="inline-start" />}
              {t.register}
            </Button>
            <p className="text-sm text-muted-foreground">
              {t.haveAccount} <Link to="/login" className="text-primary underline-offset-4 hover:underline">{t.login}</Link>
            </p>
          </CardFooter>
        </form>
      </Card>
    </AuthShell>
  )
}
