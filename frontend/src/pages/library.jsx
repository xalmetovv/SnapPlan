import { Images, Search, SearchX, X } from "lucide-react"
import { useDeferredValue, useState } from "react"
import { useSearchParams } from "react-router"
import { CATEGORIES, Empty, ItemRow, Loading, LoadError, PageTitle, STATUSES } from "@/components/items"
import { ScreenshotDialog, SnapImage } from "@/components/screenshots"
import { UploadButton } from "@/components/upload"
import { Button } from "@/components/ui/button"
import { Input, Select } from "@/components/ui/form"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { isReading, useItems, useScreenshots } from "@/lib/api"
import { ago, dayLabel } from "@/lib/dates"

const NONE = { q: "", category: "", status: "", date_from: "", date_to: "" }

function Items({ filters, filtered, reset }) {
  const { data: items, error, refetch } = useItems(filters)
  if (error) return <LoadError error={error} retry={refetch} />
  if (!items) return <Loading rows={5} />
  if (!items.length) return <Nothing filtered={filtered} reset={reset} />
  return (
    <>
      <p className="mb-3 text-sm text-muted-foreground" role="status">{items.length} {items.length === 1 ? "item" : "items"}</p>
      <ul className="max-w-4xl space-y-2">
        {items.map((item) => (
          <ItemRow key={item.id} item={item} aside={
            <><span className="block">{item.date ? dayLabel(item.date).replace(/^\w+, /, "") : "No date"}</span><span className="block text-muted-foreground">{STATUSES[item.status]}</span></>
          } />
        ))}
      </ul>
    </>
  )
}

function Screenshots({ filters, filtered, reset }) {
  const [open, setOpen] = useState(null)
  const { data: shots, error, refetch } = useScreenshots(filters)
  if (error) return <LoadError error={error} retry={refetch} />
  if (!shots) return <Loading rows={4} />
  if (!shots.length) return <Nothing filtered={filtered} reset={reset} />
  return (
    <>
      <p className="mb-5 text-sm text-muted-foreground" role="status">{shots.length} {shots.length === 1 ? "screenshot" : "screenshots"}</p>
      <ul className="grid grid-cols-2 gap-x-7 gap-y-8 p-2 sm:grid-cols-3 xl:grid-cols-4">
        {shots.map((shot) => (
          <li key={shot.id}>
            <button type="button" onClick={() => setOpen(shot.id)} className="block w-full text-left">
              <SnapImage shot={shot} cover className="aspect-[4/5] w-full" />
              <span className="mt-4 block truncate text-sm font-medium">{shot.items[0]?.title ?? shot.original_name}</span>
              <span className="block text-sm text-muted-foreground">
                {isReading(shot) ? "Reading…" : shot.status === "failed" ? "Could not be read" : shot.items.length > 1 ? `${shot.items.length} items` : STATUSES[shot.items[0]?.status] ?? "No items"} · {ago(shot.created_at)}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <ScreenshotDialog shot={shots.find((s) => s.id === open)} onClose={() => setOpen(null)} />
    </>
  )
}

function Nothing({ filtered, reset }) {
  return filtered
    ? <Empty icon={SearchX} title="No matches">Try fewer filters or another word.<div className="mt-4"><Button variant="outline" onClick={reset}>Clear filters</Button></div></Empty>
    : <Empty icon={Images} title="Nothing saved yet">Everything you upload is kept here, so you can find it again.<div className="mt-5"><UploadButton /></div></Empty>
}

export function LibraryPage() {
  const [params, setParams] = useSearchParams()
  const view = params.get("view") === "screenshots" ? "screenshots" : "items"
  const [filters, setFilters] = useState(NONE)
  const set = (key) => (e) => setFilters((f) => ({ ...f, [key]: e.target.value }))
  const applied = useDeferredValue(filters)
  const filtered = Object.values(filters).some(Boolean)
  const shared = { filters: applied, filtered, reset: () => setFilters(NONE) }
  const categories = Object.entries(CATEGORIES).filter(([key]) => view === "items" || key !== "study")

  return (
    <>
      <PageTitle title="Library">Search everything you have saved.</PageTitle>
      <Tabs value={view} onValueChange={(v) => {
        setParams((p) => { p.set("view", v); return p }, { replace: true })
        if (v === "screenshots" && filters.category === "study") setFilters((f) => ({ ...f, category: "" }))
      }}>
        <div className="mb-6 space-y-3">
          <div className="flex flex-wrap gap-3">
            <TabsList><TabsTrigger value="items">Items</TabsTrigger><TabsTrigger value="screenshots">Screenshots</TabsTrigger></TabsList>
            <div className="relative min-w-60 flex-1">
              <Search className="pointer-events-none absolute top-3 left-3 size-4 text-muted-foreground" aria-hidden />
              <Input type="search" value={filters.q} onChange={set("q")} maxLength={100} placeholder="Search by title, place or text" aria-label="Search" className="pl-9" />
            </div>
          </div>
          <div className="grid grid-cols-2 items-end gap-3 md:flex md:flex-wrap">
            <Select value={filters.category} onChange={set("category")} aria-label="Category" className="md:w-44">
              <option value="">All categories</option>
              {categories.map(([key, { label }]) => <option key={key} value={key}>{label}</option>)}
            </Select>
            <Select value={filters.status} onChange={set("status")} aria-label="Status" className="md:w-40">
              <option value="">Any status</option>
              {Object.entries(STATUSES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </Select>
            <label className="text-sm text-muted-foreground md:flex md:items-center md:gap-2">{view === "items" ? "From" : "Uploaded from"}<Input type="date" value={filters.date_from} max={filters.date_to || undefined} onChange={set("date_from")} className="text-foreground md:w-40" /></label>
            <label className="text-sm text-muted-foreground md:flex md:items-center md:gap-2">to<Input type="date" value={filters.date_to} min={filters.date_from || undefined} onChange={set("date_to")} className="text-foreground md:w-40" /></label>
            {filtered && <Button variant="ghost" onClick={shared.reset}><X />Clear</Button>}
          </div>
        </div>
        <TabsContent value="items"><Items {...shared} /></TabsContent>
        <TabsContent value="screenshots"><Screenshots {...shared} /></TabsContent>
      </Tabs>
    </>
  )
}
