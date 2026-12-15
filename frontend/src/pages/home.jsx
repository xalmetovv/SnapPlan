import { useMutation, useQueryClient } from "@tanstack/react-query"
import { addDays, format } from "date-fns"
import { ArrowRight, RefreshCw } from "lucide-react"
import { Link } from "react-router"
import { toast } from "sonner"
import { CATEGORIES, Empty, ItemRow, Loading, LoadError, tone } from "@/components/items"
import { SnapImage } from "@/components/screenshots"
import { needsReview } from "@/components/shell"
import { DropZone, SamplesButton } from "@/components/upload"
import { Button } from "@/components/ui/button"
import { api, isReading, useItems, useMe, useScreenshots, useSummary } from "@/lib/api"
import { clock, dayLabel, todayKey, toKey } from "@/lib/dates"

function Summary() {
  const client = useQueryClient()
  const { data: summary, isPending } = useSummary()
  const write = useMutation({
    mutationFn: () => api("/summary", { method: "POST" }),
    onSuccess: (data) => client.setQueryData(["summary"], data),
    onError: (e) => toast.error(e.message),
  })
  if (isPending) return null
  return (
    <section className="rounded-xl bg-[#16202e] p-5 text-white dark:bg-card dark:ring-1 dark:ring-border">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-lg font-semibold">Your day at a glance</h2>
        {summary && (
          <button type="button" onClick={() => write.mutate()} disabled={write.isPending} aria-label="Write the summary again" title="Write again"
            className="grid size-9 place-items-center rounded-md text-white/70 hover:bg-white/10 hover:text-white">
            <RefreshCw className={write.isPending ? "size-4 animate-spin" : "size-4"} />
          </button>
        )}
      </div>
      {summary
        ? <p className="mt-2 leading-relaxed text-white/85">{summary.content}</p>
        : (
          <>
            <p className="mt-2 leading-relaxed text-white/75">A short summary of today and the next few days.</p>
            <Button variant="mark" className="mt-4" disabled={write.isPending} onClick={() => write.mutate()}>{write.isPending ? "Writing…" : "Write today's summary"}</Button>
          </>
        )}
    </section>
  )
}

function Week({ items }) {
  const days = Array.from({ length: 7 }, (_, i) => addDays(new Date(), i))
  return (
    <section className="rounded-xl border bg-card p-5">
      <h2 className="mb-3 font-display text-lg font-semibold">Next seven days</h2>
      <ol className="grid grid-cols-7 gap-1">
        {days.map((day, i) => {
          const key = toKey(day)
          const here = items.filter((item) => item.date === key)
          return (
            <li key={key}>
              <Link to={`/schedule?day=${key}`} aria-label={`${format(day, "EEEE d MMMM")}, ${here.length} planned`}
                className={`flex flex-col items-center rounded-md py-2 hover:bg-accent ${i === 0 ? "bg-secondary" : ""}`}>
                <span className="text-xs text-muted-foreground">{format(day, "EEEEE")}</span>
                <span className="my-1 font-medium">{format(day, "d")}</span>
                <span className="flex h-2 gap-0.5">
                  {here.slice(0, 3).map((item) => <span key={item.id} style={tone(item.category)} className="size-1.5 rounded-full bg-(--tone)" />)}
                </span>
              </Link>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

function ReviewBanner({ shots }) {
  if (!shots.length) return null
  const reading = shots.filter(isReading).length
  return (
    <Link to="/review" className="mb-6 flex items-center gap-6 rounded-xl bg-mark p-4 pl-5 text-mark-ink transition-transform active:scale-[0.995]">
      <span className="hidden gap-4 sm:flex" style={{ "--foreground": "#16202e" }}>
        {shots.slice(0, 3).map((shot) => <SnapImage key={shot.id} shot={shot} small cover className="size-11" />)}
      </span>
      <span className="flex-1">
        <span className="block font-semibold">{shots.length === 1 ? "1 screenshot needs you" : `${shots.length} screenshots need you`}</span>
        <span className="block text-sm">{reading ? `Reading ${reading} of them now` : "Check the details before they go on your schedule"}</span>
      </span>
      <ArrowRight className="size-5 shrink-0" aria-hidden />
    </Link>
  )
}

export function HomePage() {
  const { data: me } = useMe()
  const { data: shots = [] } = useScreenshots()
  const { data: items, error, refetch } = useItems({ status: "scheduled", date_from: todayKey() })
  const { data: inbox = [] } = useItems({ status: "inbox" })
  const hour = new Date().getHours()
  const greeting = hour < 5 ? "Good night" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"
  const isNew = items?.length === 0 && shots.length === 0

  return (
    <>
      <header className="mb-6">
        <p className="text-muted-foreground">{format(new Date(), "EEEE, d MMMM")}</p>
        <h1 className="font-display text-3xl font-bold tracking-tight md:text-4xl">{greeting}, <span className="font-sans tracking-tight">{me.name.split(" ")[0]}</span></h1>
      </header>
      <ReviewBanner shots={shots.filter(needsReview)} />
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_330px]">
        <div className="min-w-0 space-y-8">
          <DropZone />
          <section>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="font-display text-xl font-semibold">Next up</h2>
              {items?.length > 5 && <Link to="/schedule?view=upcoming" className="text-sm font-medium underline-offset-4 hover:underline">See all {items.length}</Link>}
            </div>
            {error ? <LoadError error={error} retry={refetch} />
              : !items ? <Loading />
                : items.length === 0
                  ? <Empty title={isNew ? "Your schedule starts with a screenshot" : "Nothing planned"}>{isNew ? <>No screenshot at hand?<br /><SamplesButton className="mt-2 text-foreground underline underline-offset-4" /></> : "Confirmed items will appear here, soonest first."}</Empty>
                  : (
                    <ul className="space-y-2">
                      {items.slice(0, 5).map((item) => (
                        <ItemRow key={item.id} item={item} aside={
                          <><span className="block font-medium">{dayLabel(item.date).replace(/^\w+, /, "")}</span><span className="block text-muted-foreground">{clock(item.start_time) || "All day"}</span></>
                        } />
                      ))}
                    </ul>
                  )}
          </section>
        </div>
        <aside className="space-y-6">
          <Summary />
          <Week items={items ?? []} />
          {inbox.length > 0 && (
            <section className="rounded-xl border bg-card p-5">
              <h2 className="font-display text-lg font-semibold">Waiting for a date</h2>
              <ul className="mt-2 space-y-1.5 text-sm">
                {inbox.slice(0, 3).map((item) => (
                  <li key={item.id} className="flex items-center gap-2" style={tone(item.category)}>
                    <span className="size-2 shrink-0 rounded-full bg-(--tone)" title={CATEGORIES[item.category].label} /><span className="truncate">{item.title}</span>
                  </li>
                ))}
              </ul>
              <Button asChild variant="outline" size="sm" className="mt-4"><Link to="/inbox">Pick {inbox.length === 1 ? "a date" : "dates"}</Link></Button>
            </section>
          )}
        </aside>
      </div>
    </>
  )
}
