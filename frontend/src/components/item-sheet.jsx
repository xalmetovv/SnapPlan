import { useQuery } from "@tanstack/react-query"
import { Bell, BellOff, CalendarPlus, Check, Clock, ImageIcon, MapPin, Pencil, RotateCcw, Sparkles, Trash2 } from "lucide-react"
import { addDays, differenceInMinutes, set as setDate } from "date-fns"
import { useState } from "react"
import { useSearchParams } from "react-router"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Choices, Input, Label } from "@/components/ui/form"
import { Confirm, Dialog, Menu, Sheet } from "@/components/ui/overlay"
import { api, useAction, useItems, useMe } from "@/lib/api"
import { countdown, dayLabel, daysUntil, googleCalendarUrl, leadLabel, stamp, timeLabel } from "@/lib/dates"
import { ItemForm } from "./item-form"
import { CategoryTag, DoneButton, Empty, STATUSES, UrgentTag, useOpenItem, useToggleDone } from "./items"
import { ScreenshotDialog, SnapImage } from "./screenshots"

const tomorrowMorning = () => differenceInMinutes(setDate(addDays(new Date(), 1), { hours: 9, minutes: 0, seconds: 0 }), new Date())
const SNOOZES = [["10 minutes", () => 10], ["1 hour", () => 60], ["3 hours", () => 180], ["Tomorrow at 09:00", tomorrowMorning]]

function Reminders({ item }) {
  const visible = item.reminders.filter((r) => r.status !== "skipped")
  if (!visible.length) {
    return <p className="flex items-center gap-2 text-sm text-muted-foreground"><BellOff className="size-4" aria-hidden />No reminders ahead</p>
  }
  return (
    <ul className="space-y-1.5 text-sm">
      {visible.map((r) => (
        <li key={r.id} className="flex items-center gap-2">
          <Bell className="size-4 text-muted-foreground" aria-hidden />
          {r.kind === "snooze" ? "Snoozed" : r.lead_minutes ? `${leadLabel(r.lead_minutes)} before` : leadLabel(0)}
          <span className="ml-auto text-muted-foreground">{r.status === "sent" ? "Sent" : stamp(r.due_at)}</span>
        </li>
      ))}
    </ul>
  )
}

function PlanDialog({ exam, open, onOpenChange, replacing }) {
  const [topics, setTopics] = useState("")
  const [minutes, setMinutes] = useState(60)
  const [time, setTime] = useState("18:00")
  const make = useAction(
    () => api(`/items/${exam.id}/plan`, {
      method: "POST",
      body: {
        topics: topics.split(/[,\n]/).map((t) => t.trim().slice(0, 80)).filter(Boolean).slice(0, 10),
        session_minutes: minutes, preferred_time: time || "18:00",
      },
    }),
    { onSuccess: (plan) => { toast.success(`${plan.sessions.length} study sessions added to your schedule`); onOpenChange(false) } },
  )
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Plan your preparation"
      description={`Splits the work into sessions between today and ${dayLabel(exam.date)}, around what you already have planned.`}>
      <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); make.mutate() }}>
        <div>
          <Label htmlFor="topics">Topics to cover</Label>
          <Input id="topics" value={topics} onChange={(e) => setTopics(e.target.value)} placeholder="Integrals, Series, Parametric curves" />
          <p className="mt-1.5 text-sm text-muted-foreground">Separate them with commas. You can also leave this empty.</p>
        </div>
        <div>
          <Label as="span">Length of a session</Label>
          <Choices label="Length of a session" value={minutes} onChange={setMinutes}
            options={[30, 45, 60, 90, 120].map((value) => ({ value, label: `${value} min` }))} />
        </div>
        <div>
          <Label htmlFor="study-time">Best time to study</Label>
          <Input id="study-time" type="time" required value={time} onChange={(e) => setTime(e.target.value)} className="w-36" />
        </div>
        {replacing && <p className="text-sm text-muted-foreground">Sessions you have not done yet will be replaced.</p>}
        {make.error && <p className="text-sm text-destructive" role="alert">{make.error.message}</p>}
        <Button type="submit" size="lg" className="w-full" disabled={make.isPending}>
          <Sparkles />{make.isPending ? "Making your plan…" : "Make the plan"}
        </Button>
      </form>
    </Dialog>
  )
}

function StudyPlan({ exam }) {
  const open = useOpenItem()
  const [planning, setPlanning] = useState(false)
  const { data: sessions = [] } = useItems({ exam_id: exam.id })
  const done = sessions.filter((s) => s.status === "done").length
  const canPlan = exam.status === "scheduled" && daysUntil(exam.date) > 0
  if (!sessions.length && !canPlan) return null
  return (
    <section className="border-t pt-5">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="font-medium">Preparation plan</h3>
        {sessions.length > 0 && <span className="text-sm text-muted-foreground">{done} of {sessions.length} done</span>}
      </div>
      {sessions.length === 0
        ? <Button variant="mark" className="w-full" onClick={() => setPlanning(true)}><Sparkles />Make a preparation plan</Button>
        : (
          <>
            <div className="mb-3 h-1.5 overflow-hidden rounded-full bg-secondary">
              <div className="h-full rounded-full bg-(--study) transition-[width]" style={{ width: `${(done / sessions.length) * 100}%` }} />
            </div>
            <ul className="-mx-2">
              {sessions.map((s) => (
                <li key={s.id} className="flex items-center rounded-md hover:bg-accent/60">
                  <DoneButton item={s} className="size-10" />
                  <button type="button" onClick={() => open(s.id)} className="min-w-0 flex-1 py-2 pr-2 text-left text-sm">
                    <span className={s.status === "done" ? "text-muted-foreground line-through" : "font-medium"}>{s.title}</span>
                    <span className="block text-muted-foreground">{dayLabel(s.date)}, {timeLabel(s)}</span>
                  </button>
                </li>
              ))}
            </ul>
            {canPlan && <Button variant="outline" size="sm" className="mt-3" onClick={() => setPlanning(true)}><RotateCcw />Plan again</Button>}
          </>
        )}
      {planning && <PlanDialog exam={exam} open onOpenChange={setPlanning} replacing={sessions.length > 0} />}
    </section>
  )
}

function SourceScreenshot({ id }) {
  const [open, setOpen] = useState(false)
  const { data: shot } = useQuery({ queryKey: ["screenshots", "one", id], queryFn: () => api(`/screenshots/${id}`) })
  if (!shot) return null
  return (
    <section className="border-t pt-5">
      <button type="button" onClick={() => setOpen(true)} className="flex w-full items-center gap-5 rounded-md p-1 text-left">
        <SnapImage shot={shot} small cover className="size-16 shrink-0" />
        <span className="min-w-0 text-sm">
          <span className="flex items-center gap-1.5 font-medium"><ImageIcon className="size-4" aria-hidden />From your screenshot</span>
          <span className="block truncate text-muted-foreground">{shot.original_name}</span>
        </span>
      </button>
      {open && <ScreenshotDialog shot={shot} onClose={() => setOpen(false)} />}
    </section>
  )
}

function Details({ item, close }) {
  const { data: me } = useMe()
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const toggleDone = useToggleDone()
  const open = useOpenItem()
  const onError = (e) => toast.error(e.message)
  const waiting = ["draft", "inbox", "rejected"].includes(item.status)

  const save = useAction(
    (body) => api(`/items/${item.id}${waiting ? "/confirm" : ""}`, { method: waiting ? "POST" : "PUT", body }),
    { onSuccess: (saved) => { toast.success(saved.status === "inbox" ? "Kept in your inbox" : waiting ? "Added to your schedule" : "Changes saved"); setEditing(false) } },
  )
  const snooze = useAction((minutes) => api(`/items/${item.id}/snooze`, { method: "POST", body: { minutes } }), {
    onError, onSuccess: () => toast.success("Reminder snoozed"),
  })
  const remove = useAction(() => api(`/items/${item.id}`, { method: "DELETE" }), {
    onError, onSuccess: () => { toast.success("Item deleted"); close() },
  })

  if (editing) {
    return (
      <>
        <h2 className="mb-5 pr-10 font-display text-xl font-semibold">Edit details</h2>
        <ItemForm item={item} busy={save.isPending} error={save.error} onSubmit={(v) => save.mutate(v)}
          submitLabel={waiting ? (v) => (v.date ? "Add to schedule" : "Keep in inbox") : "Save changes"}
          secondary={<Button variant="ghost" size="lg" onClick={() => setEditing(false)}>Cancel</Button>} />
      </>
    )
  }

  return (
    <div className="space-y-5">
      <header className="pr-10">
        <div className="flex flex-wrap items-center gap-2">
          <CategoryTag category={item.category} /><UrgentTag item={item} />
          {item.status !== "scheduled" && <span className="text-xs text-muted-foreground">{STATUSES[item.status]}</span>}
        </div>
        <h2 className="mt-3 text-2xl leading-tight font-semibold tracking-tight break-words">{item.title}</h2>
      </header>

      <dl className="space-y-2.5">
        <div className="flex items-start gap-3">
          <dt><Clock className="mt-0.5 size-5 text-muted-foreground" aria-label="When" /></dt>
          <dd>
            {item.date
              ? <>{dayLabel(item.date)}, {timeLabel(item).toLowerCase()}{Math.abs(daysUntil(item.date)) > 1 && <span className="text-muted-foreground"> · {countdown(item.date)}</span>}</>
              : "No date yet"}
          </dd>
        </div>
        {item.location && (
          <div className="flex items-start gap-3">
            <dt><MapPin className="mt-0.5 size-5 text-muted-foreground" aria-label="Place" /></dt>
            <dd className="min-w-0 break-words">{/^https:\/\//.test(item.location)
              ? <a href={item.location} target="_blank" rel="noreferrer" className="underline underline-offset-4">{item.location}</a> : item.location}</dd>
          </div>
        )}
      </dl>
      {item.description && <p className="leading-relaxed break-words whitespace-pre-line text-muted-foreground">{item.description}</p>}
      {item.exam_id && <Button variant="outline" size="sm" onClick={() => open(item.exam_id)}>See the exam and full plan</Button>}

      <div className="flex flex-wrap gap-2">
        {item.status === "scheduled" && (
          <>
            <Button onClick={() => toggleDone(item)}><Check />Mark as done</Button>
            <Menu align="start" trigger={<Button variant="outline"><Bell />Snooze</Button>}
              items={SNOOZES.map(([label, minutes]) => ({ label, onSelect: () => snooze.mutate(minutes()) }))} />
          </>
        )}
        {item.status === "done" && <Button variant="outline" onClick={() => toggleDone(item)}><RotateCcw />Not done yet</Button>}
        {waiting
          ? <Button onClick={() => setEditing(true)}><CalendarPlus />Review and schedule</Button>
          : item.status !== "done" && <Button variant="outline" onClick={() => setEditing(true)}><Pencil />Edit</Button>}
      </div>

      {item.status === "scheduled" && (
        <section className="border-t pt-5">
          <h3 className="mb-3 font-medium">Reminders</h3>
          <Reminders item={item} />
        </section>
      )}
      {item.category === "exam" && <StudyPlan exam={item} />}
      {item.screenshot_id && <SourceScreenshot id={item.screenshot_id} />}

      <footer className="flex flex-wrap justify-between gap-2 border-t pt-5">
        {item.status === "scheduled" && (
          <Button variant="ghost" size="sm" asChild>
            <a href={googleCalendarUrl(item, me.timezone)} target="_blank" rel="noreferrer"><CalendarPlus />Add to Google Calendar</a>
          </Button>
        )}
        <Button variant="ghost-destructive" size="sm" onClick={() => setDeleting(true)}><Trash2 />Delete</Button>
      </footer>
      <Confirm open={deleting} onOpenChange={setDeleting} title="Delete this item?" action="Delete"
        description={item.category === "exam" ? "Its reminders and study plan will be deleted too. This cannot be undone." : "Its reminders will be deleted too. This cannot be undone."}
        onConfirm={() => remove.mutate()} />
    </div>
  )
}

/** The panel behind `?item=…`, available on every page. */
export function ItemSheet() {
  const [params] = useSearchParams()
  const openItem = useOpenItem()
  const id = params.get("item")
  const { data: item, error } = useQuery({
    queryKey: ["item", id], queryFn: () => api(`/items/${id}`), enabled: Boolean(id), retry: false,
  })
  const close = () => openItem(null)
  return (
    <Sheet open={Boolean(id)} onOpenChange={(open) => !open && close()} title={item?.title ?? "Item"}>
      {error ? <div className="pt-10"><Empty title="This item is gone">It may have been deleted.</Empty></div>
        : item ? <Details key={item.id} item={item} close={close} />
          : <div className="h-40 animate-pulse rounded-lg bg-secondary/60" />}
    </Sheet>
  )
}
