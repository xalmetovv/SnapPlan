import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Bell, CalendarDays, House, ImageUp, Images, Inbox, ScanText, Settings } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { Link, NavLink, Outlet } from "react-router"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Popover } from "@/components/ui/overlay"
import { api, isReading, useItems, useNotifications, useScreenshots } from "@/lib/api"
import { ago } from "@/lib/dates"
import { cn } from "@/lib/utils"
import { ItemSheet } from "./item-sheet"
import { useOpenItem } from "./items"
import { UploadButton, useUpload } from "./upload"

export function Logo({ className }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5 font-display text-xl font-bold tracking-tight", className)}>
      <img src="/icon.svg" alt="" className="size-8" />SnapPlan
    </span>
  )
}

/** Screenshots with something left to do: being read, unreadable, or waiting for a yes. */
export const needsReview = (shot) =>
  isReading(shot) || shot.status === "failed" || shot.items.some((i) => i.status === "draft")

function useCounts() {
  const { data: shots = [] } = useScreenshots()
  const { data: inbox = [] } = useItems({ status: "inbox" })
  // A screenshot that was just read may have put new items in the inbox.
  const client = useQueryClient()
  const reading = shots.filter(isReading).length
  useEffect(() => { client.invalidateQueries({ queryKey: ["items"] }) }, [client, reading])
  return { "/review": shots.filter(needsReview).length, "/inbox": inbox.length }
}

const LINKS = [
  ["/", "Home", House],
  ["/review", "Review", ScanText],
  ["/schedule", "Schedule", CalendarDays],
  ["/inbox", "Inbox", Inbox],
  ["/library", "Library", Images],
  ["/settings", "Settings", Settings],
]

function Count({ value, className }) {
  if (!value) return null
  return <span className={cn("grid h-5 min-w-5 place-items-center rounded-full bg-mark px-1.5 text-xs font-semibold text-mark-ink tabular-nums", className)}>{value}</span>
}

function Notifications() {
  const client = useQueryClient()
  const openItem = useOpenItem()
  const [open, setOpen] = useState(false)
  const { data } = useNotifications()
  const newest = useRef(null)
  const read = useMutation({
    mutationFn: () => api("/notifications/read", { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["notifications"] }),
  })

  // Pop up whatever arrived since the last check, but not the history on first load.
  useEffect(() => {
    if (!data) return
    const latest = data.notifications[0]?.id ?? 0
    if (newest.current !== null) {
      for (const n of data.notifications.filter((n) => n.id > newest.current).slice(0, 3).reverse()) {
        toast(n.title, {
          description: n.body, duration: 12_000,
          action: n.item_id ? { label: "Open", onClick: () => openItem(n.item_id) } : undefined,
        })
      }
    }
    newest.current = Math.max(newest.current ?? 0, latest)
  }, [data]) // eslint-disable-line react-hooks/exhaustive-deps

  const unread = data?.unread ?? 0
  return (
    <Popover
      open={open} onOpenChange={(next) => { setOpen(next); if (!next && unread) read.mutate() }}
      className="max-h-[70dvh] w-[min(380px,calc(100vw-24px))] overflow-y-auto p-2"
      trigger={
        <Button variant="ghost" size="icon" className="relative" aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}>
          <Bell /><Count value={unread} className="absolute -top-0.5 -right-0.5" />
        </Button>
      }
    >
      <h2 className="px-3 pt-2 pb-1 font-display font-semibold">Notifications</h2>
      {!data?.notifications.length && <p className="px-3 pb-4 text-sm text-muted-foreground">Your reminders will show up here.</p>}
      <ul>
        {data?.notifications.map((n) => (
          <li key={n.id}>
            <button type="button" disabled={!n.item_id} onClick={() => { setOpen(false); if (unread) read.mutate(); openItem(n.item_id) }}
              className="flex w-full gap-3 rounded-md px-3 py-2.5 text-left enabled:hover:bg-accent">
              <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", n.read_at ? "bg-transparent" : "bg-mark ring-1 ring-mark-ink/30")} />
              <span className="min-w-0 text-sm">
                <span className="block font-medium">{n.title}</span>
                <span className="block text-muted-foreground">{n.body}</span>
                <span className="mt-0.5 block text-xs text-muted-foreground">{ago(n.created_at)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </Popover>
  )
}

function MobileNav({ counts }) {
  const { pick } = useUpload()
  const link = ([to, label, Icon]) => (
    <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) =>
      cn("relative flex flex-1 flex-col items-center gap-1 py-2.5 text-xs", isActive ? "font-semibold" : "text-muted-foreground")}>
      <Icon className="size-5.5" aria-hidden />{label}
      <Count value={counts[to]} className="absolute top-1 left-1/2 ml-1.5 h-4 min-w-4 px-1 text-[10px]" />
    </NavLink>
  )
  return (
    <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-40 flex items-center border-t bg-card pb-[env(safe-area-inset-bottom)] md:hidden">
      {LINKS.slice(0, 2).map(link)}
      <button type="button" onClick={pick} aria-label="Add screenshots" className="mx-1 grid size-13 shrink-0 place-items-center rounded-full bg-mark text-mark-ink active:scale-95">
        <ImageUp className="size-6" />
      </button>
      {LINKS.slice(2, 4).map(link)}
    </nav>
  )
}

export function Shell() {
  const counts = useCounts()
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[236px_1fr]">
      <aside className="sticky top-0 hidden h-dvh flex-col border-r bg-card p-4 md:flex">
        <Link to="/" className="mt-1 mb-6 px-2"><Logo /></Link>
        <UploadButton className="mb-6 w-full" />
        <nav aria-label="Main" className="space-y-1">
          {LINKS.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) =>
              cn("flex h-10 items-center gap-3 rounded-md px-3 text-sm transition-colors", isActive ? "bg-secondary font-semibold" : "text-muted-foreground hover:bg-accent/60 hover:text-foreground")}>
              <Icon className="size-4.5" aria-hidden />{label}<Count value={counts[to]} className="ml-auto" />
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0">
        <div className="flex h-15 items-center justify-between gap-1 px-4 md:justify-end md:px-10">
          <Link to="/" className="md:hidden"><Logo /></Link>
          <div className="flex items-center">
            {LINKS.slice(4).map(([to, label, Icon]) => (
              <Button key={to} asChild variant="ghost" size="icon" className="md:hidden"><Link to={to} aria-label={label}><Icon /></Link></Button>
            ))}
            <Notifications />
          </div>
        </div>
        <main className="mx-auto max-w-6xl px-4 pt-2 pb-32 md:px-10 md:pb-16"><Outlet /></main>
      </div>
      <MobileNav counts={counts} />
      <ItemSheet />
    </div>
  )
}
