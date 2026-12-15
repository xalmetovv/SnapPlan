import { ImageUp, Loader2 } from "lucide-react"
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react"
import { useNavigate } from "react-router"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { api, useAction } from "@/lib/api"

const UploadContext = createContext(null)
export const useUpload = () => useContext(UploadContext)

const MAX_FILES = 20

/** Lets the user add screenshots from anywhere: the picker, a drop, or Ctrl+V. */
export function UploadProvider({ children }) {
  const navigate = useNavigate()
  const input = useRef(null)
  const [dragging, setDragging] = useState(false)

  const { mutate, isPending } = useAction(
    (files) => {
      const form = new FormData()
      for (const file of files) form.append("files", file)
      return api("/screenshots", { method: "POST", body: form })
    },
    {
      onSuccess: ({ accepted, rejected }) => {
        for (const { name, reason } of rejected) toast.error(`${name}: ${reason}`)
        if (accepted.length) navigate("/review")
      },
      onError: (e) => toast.error(e.message),
    },
  )

  const upload = useCallback((list) => {
    const files = [...list]
    if (!files.length) return
    if (files.length > MAX_FILES) toast.error(`Upload at most ${MAX_FILES} screenshots at a time.`)
    else mutate(files)
  }, [mutate])

  useEffect(() => {
    const hasFiles = (e) => e.dataTransfer?.types.includes("Files")
    const onDrag = (e) => { if (hasFiles(e)) { e.preventDefault(); setDragging(true) } }
    const onLeave = (e) => { if (!e.relatedTarget) setDragging(false) }
    const onDrop = (e) => { if (hasFiles(e)) { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files) } }
    const onPaste = (e) => { if (e.clipboardData?.files.length) { e.preventDefault(); upload(e.clipboardData.files) } }
    const events = { dragenter: onDrag, dragover: onDrag, dragleave: onLeave, drop: onDrop, paste: onPaste }
    for (const [name, handler] of Object.entries(events)) window.addEventListener(name, handler)
    return () => { for (const [name, handler] of Object.entries(events)) window.removeEventListener(name, handler) }
  }, [upload])

  return (
    <UploadContext.Provider value={{ upload, pick: () => input.current.click(), uploading: isPending }}>
      {children}
      <input ref={input} type="file" accept="image/png,image/jpeg" multiple hidden
        onChange={(e) => { upload(e.target.files); e.target.value = "" }} />
      {dragging && (
        <div className="pointer-events-none fixed inset-0 z-[60] grid place-items-center bg-background/85 p-10">
          <div className="snap-frame px-16 py-12 text-center">
            <p className="font-display text-3xl font-bold">Drop your screenshots</p>
          </div>
        </div>
      )}
    </UploadContext.Provider>
  )
}

export function UploadButton({ children = "Add screenshots", ...props }) {
  const { pick, uploading } = useUpload()
  return (
    <Button variant="mark" onClick={pick} disabled={uploading} {...props}>
      {uploading ? <Loader2 className="animate-spin" /> : <ImageUp />}{uploading ? "Uploading…" : children}
    </Button>
  )
}

/** Five made-up screenshots with dates in the coming days, for a first try. */
export function SamplesButton({ className }) {
  const { upload, uploading } = useUpload()
  const [loading, setLoading] = useState(false)
  async function load() {
    setLoading(true)
    try {
      const names = await api("/screenshots/samples")
      upload(await Promise.all(names.map(async (name) => {
        const response = await fetch(`/api/screenshots/samples/${name}`)
        if (!response.ok) throw new Error("The examples could not be loaded.")
        return new File([await response.blob()], `${name}.png`, { type: "image/png" })
      })))
    } catch (e) {
      toast.error(e.message)
    } finally {
      setLoading(false)
    }
  }
  return <Button variant="ghost" className={className} onClick={load} disabled={loading || uploading}>Try it with example screenshots</Button>
}

export function DropZone() {
  return (
    <section className="rounded-xl border bg-card p-8 md:p-11">
      <div className="snap-frame mx-auto max-w-xl px-4 py-9 text-center md:px-10">
        <h2 className="font-display text-2xl font-bold tracking-tight md:text-3xl">Got something to remember?</h2>
        <p className="mx-auto mt-2 max-w-sm text-muted-foreground">
          Add a screenshot of a poster, exam date or deadline and we will put it on your calendar.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2"><UploadButton size="lg" /></div>
        <p className="mt-4 text-sm text-balance text-muted-foreground">
          <span className="hidden md:inline">You can also drop files anywhere or paste with Ctrl+V. </span>PNG or JPG, up to 15 MB each.
        </p>
      </div>
    </section>
  )
}
