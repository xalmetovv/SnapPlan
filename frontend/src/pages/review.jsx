import { CircleAlert, RotateCw, ScanText, Trash2, X } from "lucide-react"
import { useState } from "react"
import { Link } from "react-router"
import { toast } from "sonner"
import { ItemForm } from "@/components/item-form"
import { Empty, Loading, LoadError, PageTitle } from "@/components/items"
import { DeleteScreenshot, READ_BY, SnapImage, useScreenshotActions } from "@/components/screenshots"
import { needsReview } from "@/components/shell"
import { UploadButton } from "@/components/upload"
import { Button } from "@/components/ui/button"
import { api, isReading, useAction, useItems, useScreenshots } from "@/lib/api"
import { cn } from "@/lib/utils"

function DraftForm({ shot, item, position, total }) {
  const confirm = useAction((body) => api(`/items/${item.id}/confirm`, { method: "POST", body }), {
    onSuccess: (saved) => toast.success(saved.status === "inbox" ? "Moved to your inbox until it has a date" : `${saved.title} is on your schedule`),
  })
  const reject = useAction(() => api(`/items/${item.id}/reject`, { method: "POST" }), {
    onSuccess: () => toast("Rejected. You can still find it in your library."), onError: (e) => toast.error(e.message),
  })
  return (
    <>
      <p className="mb-5 text-sm text-muted-foreground">
        {total > 1 && <strong className="font-semibold text-foreground">{position} of {total} found here. </strong>}
        {READ_BY[shot.provider]}. <span className="rounded-xs bg-mark-soft px-1 text-foreground">Highlighted</span> details come from the screenshot, so check them before you save.
      </p>
      <ItemForm item={item} extracted busy={confirm.isPending || reject.isPending} error={confirm.error}
        onSubmit={(body) => confirm.mutate(body)} submitLabel={(v) => (v.date ? "Add to schedule" : "Move to inbox")}
        secondary={<Button variant="ghost" size="lg" disabled={reject.isPending || confirm.isPending} onClick={() => reject.mutate()}><X />Reject</Button>} />
    </>
  )
}

function Unreadable({ shot }) {
  const [manual, setManual] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const { retry } = useScreenshotActions()
  const create = useAction((body) => api("/items", { method: "POST", body: { ...body, screenshot_id: shot.id } }), {
    onSuccess: () => toast.success("Saved"),
  })
  if (manual) {
    return <ItemForm item={null} busy={create.isPending} error={create.error} onSubmit={(body) => create.mutate(body)}
      submitLabel={(v) => (v.date ? "Add to schedule" : "Move to inbox")}
      secondary={<Button variant="ghost" size="lg" onClick={() => setManual(false)}>Cancel</Button>} />
  }
  return (
    <div>
      <p className="flex items-start gap-3 font-medium"><CircleAlert className="mt-0.5 size-5 shrink-0 text-(--deadline)" aria-hidden />{shot.error}</p>
      <p className="mt-2 ml-8 text-sm text-muted-foreground">Type in the details yourself, or try reading it once more.</p>
      <div className="mt-5 ml-8 flex flex-wrap gap-2">
        <Button onClick={() => setManual(true)}>Enter details</Button>
        <Button variant="outline" disabled={retry.isPending} onClick={() => retry.mutate(shot.id)}><RotateCw />Read again</Button>
        <Button variant="ghost-destructive" onClick={() => setDeleting(true)}><Trash2 />Delete</Button>
      </div>
      <DeleteScreenshot shot={shot} open={deleting} onOpenChange={setDeleting} />
    </div>
  )
}

export function ReviewPage() {
  const { data: shots, error, refetch } = useScreenshots()
  const { data: inbox = [] } = useItems({ status: "inbox" })
  const [chosen, setChosen] = useState(null)
  if (error) return <LoadError error={error} retry={refetch} />
  if (!shots) return <Loading />

  // Oldest first, so the list does not jump while new ones arrive.
  const queue = shots.filter(needsReview).reverse()
  const shot = queue.find((s) => s.id === chosen) ?? queue.find((s) => !isReading(s)) ?? queue[0]

  if (!shot) {
    return (
      <>
        <PageTitle title="Review" />
        <Empty icon={ScanText} title="Nothing left to review">
          {inbox.length > 0
            ? <><Link to="/inbox" className="font-medium text-foreground underline underline-offset-4">{inbox.length === 1 ? "One item in your inbox" : `${inbox.length} items in your inbox`}</Link> still {inbox.length === 1 ? "needs" : "need"} a date.</>
            : "New screenshots wait here until you confirm what was read from them."}
          <div className="mt-5 flex justify-center gap-2">
            <UploadButton />
            <Button variant="outline" asChild><Link to="/schedule">See your schedule</Link></Button>
          </div>
        </Empty>
      </>
    )
  }

  const drafts = shot.items.filter((i) => i.status === "draft")
  const position = shot.items.length - drafts.length + 1
  return (
    <>
      <PageTitle title="Review">Check what was read from each screenshot. Nothing is saved to your schedule until you say so.</PageTitle>
      {queue.length > 1 && (
        <nav aria-label="Screenshots to review" className="mb-7 flex gap-5 overflow-x-auto p-2">
          {queue.map((s) => (
            <button key={s.id} type="button" onClick={() => setChosen(s.id)} aria-current={s.id === shot.id} aria-label={s.original_name}
              className={cn("shrink-0 transition-opacity", s.id === shot.id ? "" : "opacity-55 hover:opacity-100 [&_.snap-frame]:before:opacity-0")}>
              <SnapImage shot={s} small cover className="size-16" />
            </button>
          ))}
        </nav>
      )}
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <div className="max-h-[46dvh] overflow-y-auto p-2 lg:sticky lg:top-4 lg:max-h-[calc(100dvh-8rem)]">
          <SnapImage key={shot.id} shot={shot} />
        </div>
        <section className="rounded-xl border bg-card p-5 md:p-7" aria-live="polite">
          {isReading(shot)
            ? <div className="py-10 text-center"><p className="font-display text-xl font-semibold">Reading your screenshot…</p><p className="mt-1 text-sm text-muted-foreground">Looking for what, when and where. You can leave this page.</p></div>
            : shot.status === "failed" ? <Unreadable key={shot.id} shot={shot} />
              : <DraftForm key={drafts[0].id} shot={shot} item={drafts[0]} position={position} total={shot.items.length} />}
        </section>
      </div>
    </>
  )
}
