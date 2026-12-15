import { addDays, addMonths, endOfMonth, format, isSameMonth, startOfMonth, startOfWeek } from "date-fns"
import { CalendarCheck, ChevronLeft, ChevronRight, Download, Plus } from "lucide-react"
import { useState } from "react"
import { useSearchParams } from "react-router"
import { toast } from "sonner"
import { ItemForm } from "@/components/item-form"
import { CATEGORIES, Empty, ItemRow, Loading, LoadError, PageTitle, tone, useOpenItem } from "@/components/items"
import { Button } from "@/components/ui/button"
import { Dialog } from "@/components/ui/overlay"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { api, useAction, useItems } from "@/lib/api"
import { clock, dayLabel, fromKey, todayKey, toKey } from "@/lib/dates"
import { cn } from "@/lib/utils"

function AddDialog({ date, onClose }) {
  const create = useAction((body) => api("/items", { method: "POST", body }), {
    onSuccess: (item) => { toast.success(item.status === "inbox" ? "Saved in your inbox" : "Added to your schedule"); onClose() },
  })
  return (
    <Dialog open onOpenChange={onClose} title="Add an item" className="max-w-xl">
      <ItemForm item={{ date }} busy={create.isPending} error={create.error} onSubmit={(body) => create.mutate(body)}
        submitLabel={(v) => (v.date ? "Add to schedule" : "Save in inbox")} />
    </Dialog>
  )
}

function Calendar({ day, setDay, onAdd }) {
  const open = useOpenItem()
  const [month, setMonth] = useState(() => startOfMonth(fromKey(day)))
  const first = startOfWeek(month, { weekStartsOn: 1 })
  const weeks = Math.ceil((Math.round((endOfMonth(month) - first) / 86_400_000)) / 7)
  const days = Array.from({ length: weeks * 7 }, (_, i) => addDays(first, i))
  const { data: items = [], error, refetch } = useItems({
    status: ["scheduled", "done"], date_from: toKey(days[0]), date_to: toKey(days.at(-1)),
  })
  const byDay = Map.groupBy(items, (item) => item.date)
  const today = todayKey()

  function go(target) {
    setMonth(startOfMonth(target))
    setDay(toKey(target))
  }

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_330px]">
      <section className="min-w-0 rounded-xl border bg-card p-3 md:p-5">
        <div className="mb-3 flex items-center gap-1 pl-2">
          <h2 className="mr-auto font-display text-xl font-semibold" aria-live="polite">{format(month, "MMMM yyyy")}</h2>
          <Button variant="outline" size="sm" onClick={() => go(new Date())}>Today</Button>
          <Button variant="ghost" size="icon" aria-label="Previous month" onClick={() => go(addMonths(month, -1))}><ChevronLeft /></Button>
          <Button variant="ghost" size="icon" aria-label="Next month" onClick={() => go(addMonths(month, 1))}><ChevronRight /></Button>
        </div>
        {error && <LoadError error={error} retry={refetch} />}
        <div className="grid grid-cols-7 text-center text-xs text-muted-foreground">
          {days.slice(0, 7).map((d) => <span key={d} className="py-2">{format(d, "EEE")}</span>)}
        </div>
        <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg border bg-border">
          {days.map((d) => {
            const key = toKey(d)
            const here = byDay.get(key) ?? []
            return (
              <div key={key} className={cn("relative min-h-14 bg-card md:min-h-27", !isSameMonth(d, month) && "bg-background text-muted-foreground", key === day && "bg-secondary")}>
                <button type="button" onClick={() => setDay(key)} aria-pressed={key === day} aria-label={`${format(d, "EEEE d MMMM")}, ${here.length} ${here.length === 1 ? "item" : "items"}`}
                  className="absolute inset-0 focus-visible:-outline-offset-2" />
                <span className={cn("m-1 grid size-7 place-items-center rounded-full text-sm", key === today && "bg-mark font-semibold text-mark-ink")}>{format(d, "d")}</span>
                <span className="flex flex-wrap gap-0.5 px-1.5 md:hidden">
                  {here.slice(0, 4).map((i) => <span key={i.id} style={tone(i.category)} className={cn("size-1.5 rounded-full bg-(--tone)", i.status === "done" && "opacity-40")} />)}
                </span>
                <span className="hidden space-y-0.5 px-1 pb-1 md:block">
                  {here.slice(0, here.length > 3 ? 2 : 3).map((i) => (
                    <button key={i.id} type="button" onClick={() => { setDay(key); open(i.id) }} style={tone(i.category)}
                      className={cn("tint relative block w-full truncate rounded-xs border-l-2 border-(--tone) px-1.5 py-0.5 text-left text-xs hover:brightness-95", i.status === "done" && "line-through opacity-60")}>
                      {i.start_time && `${clock(i.start_time)} `}{i.title}
                    </button>
                  ))}
                  {here.length > 3 && <span className="block px-1.5 text-xs text-muted-foreground">{here.length - 2} more</span>}
                </span>
              </div>
            )
          })}
        </div>
        <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1 px-2 text-xs text-muted-foreground">
          {Object.entries(CATEGORIES).map(([key, { label }]) => (
            <li key={key} style={tone(key)} className="flex items-center gap-1.5"><span className="size-2 rounded-full bg-(--tone)" />{label}</li>
          ))}
        </ul>
      </section>

      <section aria-live="polite">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-display text-xl font-semibold">{dayLabel(day)}</h2>
          <Button variant="ghost" size="sm" onClick={() => onAdd(day)}><Plus />Add</Button>
        </div>
        {byDay.get(day)
          ? <ul className="space-y-2">{byDay.get(day).map((item) => <ItemRow key={item.id} item={item} aside={clock(item.start_time) || "All day"} />)}</ul>
          : <p className="rounded-lg border border-dashed border-input px-4 py-8 text-center text-sm text-muted-foreground">Nothing planned</p>}
      </section>
    </div>
  )
}

function Upcoming() {
  const { data: items, error, refetch } = useItems({ status: "scheduled" })
  if (error) return <LoadError error={error} retry={refetch} />
  if (!items) return <Loading rows={5} />
  const today = todayKey()
  // A past event is simply over; unfinished work is overdue.
  const overdue = items.filter((i) => i.date < today && i.category !== "event" && i.category !== "exam")
  const ahead = Map.groupBy(items.filter((i) => i.date >= today), (i) => i.date)
  if (!overdue.length && !ahead.size) {
    return <Empty icon={CalendarCheck} title="Nothing coming up">Add a screenshot and confirm it, and it will be listed here by date.</Empty>
  }
  const group = (title, list, className, aside) => (
    <section key={title} className="grid gap-2 md:grid-cols-[170px_1fr] md:gap-6">
      <h2 className={cn("font-display font-semibold md:pt-4", className)}>{title}</h2>
      <ul className="min-w-0 space-y-2">{list.map((item) => <ItemRow key={item.id} item={item} aside={aside?.(item)} />)}</ul>
    </section>
  )
  return (
    <div className="max-w-4xl space-y-7">
      {overdue.length > 0 && group("Overdue", overdue, "text-destructive", (i) => dayLabel(i.date).replace(/^\w+, /, ""))}
      {[...ahead].map(([key, list]) => group(dayLabel(key), list))}
    </div>
  )
}

export function SchedulePage() {
  const [params, setParams] = useSearchParams()
  const [adding, setAdding] = useState(null)
  const view = params.get("view") === "upcoming" ? "upcoming" : "calendar"
  const wanted = params.get("day")
  const day = /^\d{4}-\d{2}-\d{2}$/.test(wanted ?? "") && !isNaN(fromKey(wanted)) ? wanted : todayKey()
  const set = (key, value) => setParams((p) => { p.set(key, value); return p }, { replace: true })

  return (
    <>
      <PageTitle title="Schedule" actions={
        <>
          <Button variant="outline" asChild><a href="/api/items/export.ics" download><Download />Export .ics</a></Button>
          <Button onClick={() => setAdding({ date: view === "calendar" ? day : null })}><Plus />Add by hand</Button>
        </>
      } />
      <Tabs value={view} onValueChange={(v) => set("view", v)}>
        <TabsList className="mb-5"><TabsTrigger value="calendar">Calendar</TabsTrigger><TabsTrigger value="upcoming">Upcoming</TabsTrigger></TabsList>
        <TabsContent value="calendar"><Calendar day={day} setDay={(d) => set("day", d)} onAdd={(date) => setAdding({ date })} /></TabsContent>
        <TabsContent value="upcoming"><Upcoming /></TabsContent>
      </Tabs>
      {adding && <AddDialog date={adding.date} onClose={() => setAdding(null)} />}
    </>
  )
}
