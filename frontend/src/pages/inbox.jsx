import { CalendarPlus, Inbox, Pencil, Sparkles, Trash2 } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { CategoryTag, Empty, Loading, LoadError, PageTitle, UrgentTag, useOpenItem } from "@/components/items"
import { SnapImage } from "@/components/screenshots"
import { UploadButton } from "@/components/upload"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/form"
import { Confirm } from "@/components/ui/overlay"
import { api, useAction, useItems } from "@/lib/api"
import { countdown, dayLabel, daysUntil, todayKey } from "@/lib/dates"

function InboxCard({ item }) {
  const open = useOpenItem()
  const [date, setDate] = useState("")
  const [deleting, setDeleting] = useState(false)
  const onError = (e) => toast.error(e.message)
  const { title, category, urgency, description, location } = item

  const plan = useAction((day) => api(`/items/${item.id}/confirm`, {
    method: "POST", body: { title, category, urgency, description, location, date: day },
  }), { onError, onSuccess: (saved) => toast.success(`${saved.title} is planned for ${dayLabel(saved.date).replace(/^To/, "to")}`) })
  const suggest = useAction(() => api(`/items/${item.id}/suggest`, { method: "POST" }), { onError })
  const remove = useAction(() => api(`/items/${item.id}`, { method: "DELETE" }), { onError, onSuccess: () => toast.success("Item deleted") })
  const busy = plan.isPending || suggest.isPending
  const fresh = item.suggested_date && daysUntil(item.suggested_date) >= 0

  return (
    <li className="flex flex-col gap-5 rounded-xl border bg-card p-5 sm:flex-row sm:gap-7 md:p-6">
      {item.screenshot_id && <SnapImage shot={{ id: item.screenshot_id, original_name: "" }} small cover className="m-1 h-28 w-24 shrink-0" />}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2"><CategoryTag category={item.category} /><UrgentTag item={item} /></div>
        <h2 className="mt-2 text-lg leading-snug font-semibold break-words">{item.title}</h2>
        {item.description && <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{item.description}</p>}

        {fresh && (
          <div className="mt-4 rounded-lg bg-mark-soft p-4">
            <p className="font-medium"><Sparkles className="mr-1.5 inline size-4 align-[-2px]" aria-hidden />How about {dayLabel(item.suggested_date).replace(/^To/, "to")}?{daysUntil(item.suggested_date) > 1 && <span className="font-normal text-muted-foreground"> {countdown(item.suggested_date)}</span>}</p>
            <p className="mt-0.5 text-sm text-muted-foreground">{item.suggestion_reason}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" disabled={busy} onClick={() => plan.mutate(item.suggested_date)}><CalendarPlus />Plan it then</Button>
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => suggest.mutate()}>{suggest.isPending ? "Thinking…" : "Suggest another day"}</Button>
            </div>
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); plan.mutate(date) }}>
            <Input type="date" required min={todayKey()} value={date} onChange={(e) => setDate(e.target.value)} aria-label={`Pick a date for ${item.title}`} className="h-8.5 w-40" />
            <Button type="submit" size="sm" variant="outline" disabled={!date || busy}>Use this date</Button>
          </form>
          {!fresh && <Button size="sm" variant="outline" disabled={busy} onClick={() => suggest.mutate()}><Sparkles />Suggest a day</Button>}
          <span className="ml-auto flex">
            <Button size="sm" variant="ghost" onClick={() => open(item.id)}><Pencil />Edit</Button>
            <Button size="sm" variant="ghost-destructive" aria-label={`Delete ${item.title}`} onClick={() => setDeleting(true)}><Trash2 /></Button>
          </span>
        </div>
      </div>
      <Confirm open={deleting} onOpenChange={setDeleting} title="Delete this item?" action="Delete"
        description={item.screenshot_id ? "The item will be deleted. Its screenshot stays in your library." : "This cannot be undone."} onConfirm={() => remove.mutate()} />
    </li>
  )
}

export function InboxPage() {
  const { data: items, error, refetch } = useItems({ status: "inbox" })
  return (
    <>
      <PageTitle title="Inbox">These have no clear date. They stay here until you decide when to deal with them.</PageTitle>
      {error ? <LoadError error={error} retry={refetch} />
        : !items ? <Loading />
          : items.length === 0
            ? <Empty icon={Inbox} title="Your inbox is empty">Screenshots without a date land here, each with a suggested day.<div className="mt-5"><UploadButton /></div></Empty>
            : <ul className="max-w-3xl space-y-4">{items.map((item) => <InboxCard key={item.id} item={item} />)}</ul>}
    </>
  )
}
