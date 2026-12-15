import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Download, LogOut } from "lucide-react"
import { useEffect, useState } from "react"
import { toast } from "sonner"
import { LeadPicker } from "@/components/item-form"
import { PageTitle } from "@/components/items"
import { Button } from "@/components/ui/button"
import { Choices, Input, Label, Select, Switch } from "@/components/ui/form"
import { api, setAccount, useMe } from "@/lib/api"
import { disablePush, enablePush, pushSubscription, pushSupported } from "@/lib/push"

const ZONES = Intl.supportedValuesOf("timeZone")
const HOURS = Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00`)

function Section({ title, children }) {
  return (
    <section className="grid gap-4 border-t py-7 md:grid-cols-[220px_1fr] md:gap-8">
      <h2 className="font-display text-lg font-semibold">{title}</h2>
      <div className="space-y-5">{children}</div>
    </section>
  )
}

function Row({ title, children, control }) {
  return (
    <div className="flex items-center justify-between gap-6">
      <div><p className="font-medium">{title}</p>{children && <p className="mt-0.5 text-sm text-muted-foreground">{children}</p>}</div>
      {control}
    </div>
  )
}

function PushSettings() {
  const client = useQueryClient()
  const [on, setOn] = useState(false)
  useEffect(() => { pushSubscription().then((s) => setOn(Boolean(s))) }, [])
  const toggle = useMutation({
    mutationFn: (next) => (next ? enablePush() : disablePush()),
    onSuccess: (_, next) => setOn(next),
    onError: (e) => toast.error(e.message),
  })
  const test = useMutation({
    mutationFn: () => api("/push/test", { method: "POST" }),
    onSuccess: ({ devices }) => {
      client.invalidateQueries({ queryKey: ["notifications"] })
      toast.success(devices ? `Test sent to ${devices} ${devices === 1 ? "device" : "devices"}` : "Test sent inside SnapPlan only. Turn on notifications to get it on this device.")
    },
    onError: (e) => toast.error(e.message),
  })
  return (
    <>
      <Row title="Notifications on this device"
        control={<Switch checked={on} disabled={!pushSupported || toggle.isPending} onCheckedChange={(v) => toggle.mutate(v)} aria-label="Notifications on this device" />}>
        {pushSupported ? "Get reminders even when SnapPlan is closed. Inside the app they always appear." : "This browser does not support them. On an iPhone, add SnapPlan to your home screen first."}
      </Row>
      <Button variant="outline" size="sm" disabled={test.isPending} onClick={() => test.mutate()}>Send a test</Button>
    </>
  )
}

export function SettingsPage() {
  const client = useQueryClient()
  const { data: me } = useMe()
  const [name, setName] = useState(me.name)
  const [theme, setTheme] = useState(localStorage.getItem("theme") ?? "system")
  const save = useMutation({
    mutationFn: (body) => api("/auth/me", { method: "PATCH", body }),
    onSuccess: (data) => {
      client.setQueryData(["me"], data)
      client.invalidateQueries({ queryKey: ["items"] })
      toast.success("Saved", { id: "saved" })
    },
    onError: (e) => toast.error(e.message),
  })
  const logout = useMutation({
    mutationFn: async () => {
      // The next person on this device must not get these reminders.
      await disablePush().catch(() => {})
      await api("/auth/logout", { method: "POST" })
    },
    onSuccess: () => setAccount(client, null),
    onError: (e) => toast.error(e.message),
  })

  function changeTheme(value) {
    localStorage.setItem("theme", value)
    window.applyTheme()
    setTheme(value)
  }

  return (
    <div className="max-w-4xl">
      <PageTitle title="Settings" />
      <Section title="Reminders">
        <PushSettings />
        <div>
          <p className="font-medium">Remind me before an item</p>
          <p className="mt-0.5 mb-3 text-sm text-muted-foreground">Used for new items. You can change it for each one.</p>
          <LeadPicker value={me.default_leads} onChange={(default_leads) => save.mutate({ default_leads })} />
        </div>
      </Section>
      <Section title="Daily summary">
        <Row title="Send me a morning summary" control={<Switch checked={me.summary_enabled} onCheckedChange={(v) => save.mutate({ summary_enabled: v })} aria-label="Send me a morning summary" />}>
          Today's items and what is coming up in the next three days.
        </Row>
        {me.summary_enabled && (
          <div><Label htmlFor="hour">Send it at</Label>
            <Select id="hour" className="w-32" value={me.summary_hour} onChange={(e) => save.mutate({ summary_hour: Number(e.target.value) })}>
              {HOURS.map((label, h) => <option key={h} value={h}>{label}</option>)}
            </Select>
          </div>
        )}
      </Section>
      <Section title="Calendar">
        <Row title="Export your schedule" control={<Button variant="outline" asChild><a href="/api/items/export.ics" download><Download />Export .ics</a></Button>}>
          Opens in Apple Calendar and Outlook. In Google Calendar, go to Settings, then Import.
        </Row>
        <div><Label htmlFor="zone">Timezone</Label>
          <Select id="zone" className="max-w-xs" value={me.timezone} onChange={(e) => save.mutate({ timezone: e.target.value })}>
            {[...new Set([me.timezone, ...ZONES])].map((z) => <option key={z}>{z}</option>)}
          </Select>
        </div>
      </Section>
      <Section title="Appearance">
        <Choices label="Theme" value={theme} onChange={changeTheme} options={[{ value: "light", label: "Light" }, { value: "dark", label: "Dark" }, { value: "system", label: "Same as device" }]} />
      </Section>
      <Section title="Account">
        <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); save.mutate({ name }) }}>
          <div className="min-w-56"><Label htmlFor="name">Name</Label><Input id="name" required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></div>
          <Button type="submit" variant="outline" disabled={!name.trim() || name === me.name || save.isPending}>Save name</Button>
        </form>
        <Row title="Logged in as" control={<Button variant="outline" disabled={logout.isPending} onClick={() => logout.mutate()}><LogOut />Log out</Button>}>{me.email}</Row>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Screenshots are stored on the SnapPlan server and, when Gemini is switched on, sent to Google to be read. Deleting a screenshot removes it and everything made from it.
        </p>
      </Section>
    </div>
  )
}
