import { ImageOff, RotateCw, Trash2 } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Confirm, Dialog } from "@/components/ui/overlay"
import { api, isReading, useAction } from "@/lib/api"
import { ago, countdown } from "@/lib/dates"
import { cn } from "@/lib/utils"
import { CategoryTag, STATUSES, useOpenItem } from "./items"

/** A screenshot inside crop marks; a highlighter sweeps over it while it is being read. */
export function SnapImage({ shot, small, cover, className }) {
  const [missing, setMissing] = useState(false)
  return (
    <span className={cn("snap-frame block", small && "is-small", className)}>
      <span className={cn("relative block size-full overflow-hidden rounded-sm bg-secondary", isReading(shot) && "reading")}>
        {missing
          ? <span className="grid size-full min-h-24 place-items-center text-muted-foreground"><ImageOff aria-label="Image is missing" /></span>
          : <img src={`/api/screenshots/${shot.id}/image`} alt={small ? "" : `Screenshot ${shot.original_name}`} loading="lazy"
              onError={() => setMissing(true)} className={cn("block w-full", cover ? "size-full object-cover object-top" : "h-auto")} />}
      </span>
    </span>
  )
}

export const READ_BY = { gemini: "Read by Gemini", tesseract: "Read by offline OCR" }

export function useScreenshotActions({ onDeleted } = {}) {
  const onError = (e) => toast.error(e.message)
  const retry = useAction((id) => api(`/screenshots/${id}/retry`, { method: "POST" }), { onError })
  const remove = useAction((id) => api(`/screenshots/${id}`, { method: "DELETE" }), {
    onError,
    onSuccess: () => { toast.success("Screenshot and its data deleted"); onDeleted?.() },
  })
  return { retry, remove }
}

export function DeleteScreenshot({ shot, open, onOpenChange, onDeleted }) {
  const { remove } = useScreenshotActions({ onDeleted })
  const count = shot?.items.length ?? 0
  return (
    <Confirm
      open={open} onOpenChange={onOpenChange} title="Delete this screenshot?" action="Delete permanently"
      description={`The image${count ? ` and the ${count === 1 ? "item" : `${count} items`} made from it, including reminders and study plans,` : ""} will be deleted. This cannot be undone.`}
      onConfirm={() => remove.mutate(shot.id)}
    />
  )
}

export function ScreenshotDialog({ shot, onClose }) {
  const [deleting, setDeleting] = useState(false)
  const { retry } = useScreenshotActions()
  const openItem = useOpenItem()
  if (!shot) return null
  return (
    <>
      <Dialog open onOpenChange={onClose} title={shot.original_name} className="max-w-3xl"
        description={[`Uploaded ${ago(shot.created_at)}`, READ_BY[shot.provider]].filter(Boolean).join(" · ")}>
        <div className="grid gap-7 md:grid-cols-[1fr_1.1fr]">
          <div className="max-h-[60dvh] overflow-y-auto p-2"><SnapImage shot={shot} /></div>
          <div className="flex flex-col">
            <h3 className="mb-2 text-sm font-medium">What we found</h3>
            {shot.items.length === 0 && <p className="text-sm text-muted-foreground">{shot.error ?? "Still reading…"}</p>}
            <ul className="space-y-2">
              {shot.items.map((item) => (
                <li key={item.id}>
                  <button type="button" onClick={() => { onClose(); openItem(item.id) }} className="w-full rounded-md border p-3 text-left hover:border-input hover:bg-accent/50">
                    <span className="block font-medium">{item.title}</span>
                    <span className="mt-1.5 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                      <CategoryTag category={item.category} />{STATUSES[item.status]}{item.date && ` · ${countdown(item.date)}`}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <div className="mt-6 flex flex-wrap gap-2 md:mt-auto md:pt-6">
              <Button variant="outline" disabled={isReading(shot) || retry.isPending} onClick={() => retry.mutate(shot.id)}><RotateCw />Read again</Button>
              <Button variant="ghost-destructive" onClick={() => setDeleting(true)}><Trash2 />Delete</Button>
            </div>
          </div>
        </div>
      </Dialog>
      <DeleteScreenshot shot={shot} open={deleting} onOpenChange={setDeleting} onDeleted={onClose} />
    </>
  )
}
