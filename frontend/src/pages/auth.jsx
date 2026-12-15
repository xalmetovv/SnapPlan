import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowDown, ArrowRight, Eye, EyeOff } from "lucide-react"
import { useState } from "react"
import { addDays, format } from "date-fns"
import { CategoryTag } from "@/components/items"
import { Logo } from "@/components/shell"
import { Button } from "@/components/ui/button"
import { Input, Label } from "@/components/ui/form"
import { api, setAccount } from "@/lib/api"

/** The whole product in one picture: a messy announcement becomes a clean entry. */
function Demo() {
  const day = addDays(new Date(), 9)
  return (
    <div className="flex flex-col items-center gap-9 lg:flex-row lg:gap-7" aria-hidden>
      <div className="snap-frame w-68 -rotate-2 bg-white p-5 text-[13px] leading-relaxed text-[#3b4656]" style={{ "--foreground": "#fff" }}>
        <p className="font-semibold text-[#16202e]">MATH-202 announcements</p>
        <p className="mt-2">
          Dear students, the <mark className="marker bg-transparent font-medium text-[#16202e]" style={{ "--delay": ".5s" }}>linear algebra midterm</mark> will
          be held on <mark className="marker bg-transparent font-medium text-[#16202e]" style={{ "--delay": ".9s" }}>{format(day, "d MMMM")} at 10:00</mark> in{" "}
          <mark className="marker bg-transparent font-medium text-[#16202e]" style={{ "--delay": "1.3s" }}>room B 204</mark>. Phones must be switched off. See
          the syllabus for what is covered.
        </p>
        <p className="mt-2 text-xs text-[#7a8798]">Seen by 48</p>
      </div>
      <ArrowRight className="hidden size-7 shrink-0 text-mark lg:block" />
      <ArrowDown className="size-7 shrink-0 text-mark lg:hidden" />
      <div className="w-64 animate-in rounded-lg bg-white p-4 text-[#16202e] shadow-2xl duration-500 fade-in-0 slide-in-from-left-4 [animation-delay:1.7s] [animation-fill-mode:both]">
        <div className="flex gap-4">
          <div className="text-center">
            <p className="text-xs text-[#56637a]">{format(day, "MMM")}</p>
            <p className="font-display text-3xl leading-none font-bold tabular-nums">{format(day, "d")}</p>
          </div>
          <div>
            <p className="font-semibold">Linear algebra midterm</p>
            <p className="text-sm text-[#56637a]">10:00, B 204</p>
            <span style={{ "--exam": "#c2255c" }}><CategoryTag category="exam" className="mt-2" /></span>
          </div>
        </div>
      </div>
    </div>
  )
}

export function AuthPage() {
  const client = useQueryClient()
  const [joining, setJoining] = useState(false)
  const [shown, setShown] = useState(false)
  const submit = useMutation({
    mutationFn: (body) => api(joining ? "/auth/register" : "/auth/login", { method: "POST", body }),
    onSuccess: (me) => setAccount(client, me),
  })

  function onSubmit(event) {
    event.preventDefault()
    const { name, email, password } = Object.fromEntries(new FormData(event.currentTarget))
    submit.mutate(joining
      ? { name, email, password, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone }
      : { email, password })
  }

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.25fr_1fr]">
      <section className="order-last flex flex-col justify-center gap-14 bg-[#16202e] px-6 py-16 text-white lg:order-first lg:px-14">
        <div className="mx-auto w-full max-w-2xl text-center lg:text-left">
          <p className="font-display text-4xl leading-[1.05] font-bold tracking-tight text-balance md:text-6xl">Screenshot it once. Never miss it again.</p>
          <p className="mx-auto mt-5 max-w-md text-lg text-white/70 lg:mx-0">SnapPlan reads the posters, deadlines and exam dates in your gallery and plans them for you.</p>
        </div>
        <div className="mx-auto"><Demo /></div>
      </section>

      <main className="flex flex-col justify-center px-6 py-12">
        <div className="mx-auto w-full max-w-sm">
          <Logo className="mb-10" />
          <h1 className="font-display text-3xl font-bold tracking-tight">{joining ? "Create your account" : "Welcome back"}</h1>
          <form onSubmit={onSubmit} className="mt-7 space-y-4">
            {joining && (
              <div><Label htmlFor="name">Your name</Label><Input id="name" name="name" autoComplete="given-name" required maxLength={80} className="h-11" /></div>
            )}
            <div><Label htmlFor="email">Email</Label><Input id="email" name="email" type="email" autoComplete="email" required className="h-11" /></div>
            <div>
              <Label htmlFor="password">Password</Label>
              <div className="relative">
                <Input id="password" name="password" type={shown ? "text" : "password"} required minLength={joining ? 8 : undefined} maxLength={72}
                  autoComplete={joining ? "new-password" : "current-password"} className="h-11 pr-12" />
                <Button variant="ghost" size="icon" className="absolute top-0.5 right-0.5" aria-label={shown ? "Hide password" : "Show password"} onClick={() => setShown(!shown)}>
                  {shown ? <EyeOff /> : <Eye />}
                </Button>
              </div>
              {joining && <p className="mt-1.5 text-sm text-muted-foreground">At least 8 characters.</p>}
            </div>
            {submit.error && <p className="text-sm text-destructive" role="alert">{submit.error.message}</p>}
            <Button type="submit" size="lg" className="w-full" disabled={submit.isPending}>{joining ? "Create account" : "Log in"}</Button>
          </form>
          <p className="mt-6 text-sm text-muted-foreground">
            {joining ? "Already have an account?" : "New to SnapPlan?"}{" "}
            <button type="button" onClick={() => { setJoining(!joining); submit.reset() }} className="font-medium text-foreground underline underline-offset-4">
              {joining ? "Log in" : "Create an account"}
            </button>
          </p>
        </div>
      </main>
    </div>
  )
}
