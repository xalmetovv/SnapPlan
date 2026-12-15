import { BookOpen, CalendarDays, Check, CircleDashed, GraduationCap, Hourglass, ListChecks, MapPin } from "lucide-react"
import { useSearchParams } from "react-router"
import { toast } from "sonner"
import { api, useAction } from "@/lib/api"
import { timeLabel } from "@/lib/dates"
import { cn } from "@/lib/utils"

export const CATEGORIES = {
  exam: { label: "Exam", icon: GraduationCap, tone: "var(--exam)" },
  deadline: { label: "Deadline", icon: Hourglass, tone: "var(--deadline)" },
  event: { label: "Event", icon: CalendarDays, tone: "var(--event)" },
  task: { label: "Task", icon: ListChecks, tone: "var(--task)" },
  other: { label: "Other", icon: CircleDashed, tone: "var(--other)" },
  study: { label: "Study session", icon: BookOpen, tone: "var(--study)" },
}
export const STATUSES = {
  draft: "To review", inbox: "In inbox", scheduled: "Scheduled", done: "Done", rejected: "Rejected",
}
export const URGENCIES = { low: "Low", medium: "Medium", high: "High" }

export const tone = (category) => ({ "--tone": CATEGORIES[category].tone })

export function CategoryTag({ category, className }) {
  const { label, icon: Icon } = CATEGORIES[category]
  return (
    <span style={tone(category)} className={cn("tint inline-flex items-center gap-1.5 rounded-sm px-2 py-0.5 text-xs font-medium", className)}>
      <Icon className="size-3.5" aria-hidden />{label}
    </span>
  )
}

export function UrgentTag({ item }) {
  if (item.urgency !== "high" || item.status === "done") return null
  return <span className="rounded-sm bg-destructive/12 px-2 py-0.5 text-xs font-medium text-destructive">Urgent</span>
}

/** Opens an item's panel through the address, so reminders can link to it. */
export function useOpenItem() {
  const [, setParams] = useSearchParams()
  return (id) => setParams((params) => { if (id) params.set("item", id); else params.delete("item"); return params })
}

export function useToggleDone() {
  const reopen = useAction((item) => api(`/items/${item.id}/reopen`, { method: "POST" }), { onError: (e) => toast.error(e.message) })
  const finish = useAction((item) => api(`/items/${item.id}/done`, { method: "POST" }), {
    onSuccess: (_, item) => toast.success("Marked as done", { action: { label: "Undo", onClick: () => reopen.mutate(item) } }),
    onError: (e) => toast.error(e.message),
  })
  return (item) => (item.status === "done" ? reopen : finish).mutate(item)
}

export function DoneButton({ item, className }) {
  const toggle = useToggleDone()
  const done = item.status === "done"
  return (
    <button
      type="button" onClick={() => toggle(item)} style={tone(item.category)}
      aria-label={done ? `Mark ${item.title} as not done` : `Mark ${item.title} as done`}
      className={cn("group/done grid size-11 shrink-0 place-items-center rounded-full", className)}
    >
      <span className={cn("grid size-6 place-items-center rounded-full border-2 border-(--tone) transition-colors", done ? "bg-(--tone)" : "group-hover/done:bg-(--tone)/20")}>
        <Check className={cn("size-3.5 transition-opacity", done ? "text-card" : "text-(--tone) opacity-0 group-hover/done:opacity-100")} strokeWidth={3} />
      </span>
    </button>
  )
}

/** One line of the schedule. */
export function ItemRow({ item, aside }) {
  const open = useOpenItem()
  const done = item.status === "done"
  const actionable = item.status === "scheduled" || done
  return (
    <li className="flex items-center gap-1 rounded-lg border bg-card pr-4 transition-colors hover:border-input">
      {actionable ? <DoneButton item={item} /> : <span className="w-4" />}
      <button type="button" onClick={() => open(item.id)} className="flex min-w-0 flex-1 items-center gap-4 rounded-md py-3 text-left">
        <span className="min-w-0 flex-1">
          <span className={cn("block truncate font-medium", done && "text-muted-foreground line-through")}>{item.title}</span>
          <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
            <CategoryTag category={item.category} />
            <UrgentTag item={item} />
            {item.location && <span className="inline-flex min-w-0 items-center gap-1"><MapPin className="size-3.5 shrink-0" aria-hidden /><span className="truncate">{item.location}</span></span>}
          </span>
        </span>
        <span className="shrink-0 text-right text-sm">{aside ?? timeLabel(item)}</span>
      </button>
    </li>
  )
}

export function Empty({ icon: Icon, title, children }) {
  return (
    <div className="rounded-xl border border-dashed border-input px-6 py-14 text-center">
      {Icon && <Icon className="mx-auto mb-3 size-7 text-muted-foreground" aria-hidden />}
      <p className="font-display text-lg font-semibold">{title}</p>
      <div className="mx-auto mt-1.5 max-w-md text-sm leading-relaxed text-muted-foreground">{children}</div>
    </div>
  )
}

export function PageTitle({ title, children, actions }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="font-display text-3xl font-bold tracking-tight md:text-4xl">{title}</h1>
        {children && <p className="mt-1.5 max-w-2xl text-muted-foreground">{children}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  )
}

export function LoadError({ error, retry }) {
  return (
    <div className="rounded-lg border border-destructive/40 bg-destructive/8 p-4 text-sm" role="alert">
      {error.message}{" "}
      <button type="button" onClick={retry} className="font-medium underline underline-offset-4">Try again</button>
    </div>
  )
}

export const Loading = ({ rows = 3 }) => (
  <div aria-label="Loading" className="space-y-2">
    {Array.from({ length: rows }, (_, i) => <div key={i} className="h-17 animate-pulse rounded-lg bg-secondary/70" />)}
  </div>
)
