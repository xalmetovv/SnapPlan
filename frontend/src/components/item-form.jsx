import { Plus, TriangleAlert, X } from "lucide-react"
import { useId, useState } from "react"
import { Button } from "@/components/ui/button"
import { Choices, Input, Label, Select, Textarea } from "@/components/ui/form"
import { useMe } from "@/lib/api"
import { clock, leadLabel, LEADS, todayKey } from "@/lib/dates"
import { cn } from "@/lib/utils"
import { CATEGORIES, URGENCIES } from "./items"

const categoryOptions = Object.entries(CATEGORIES)
  .filter(([key]) => key !== "study")
  .map(([value, { label, icon, tone }]) => ({ value, label, icon, tone }))
const urgencyOptions = Object.entries(URGENCIES).map(([value, label]) => ({ value, label }))
const UNITS = { minutes: 1, hours: 60, days: 1440 }

const toValues = (item) => ({
  title: item?.title ?? "", category: item?.category ?? "event", urgency: item?.urgency ?? "medium",
  date: item?.date ?? "", start_time: clock(item?.start_time), end_time: clock(item?.end_time),
  location: item?.location ?? "", description: item?.description ?? "",
})

/** Picks how long before the item its reminders are sent. */
export function LeadPicker({ value, onChange }) {
  const [amount, setAmount] = useState("")
  const [unit, setUnit] = useState("hours")
  const custom = value.filter((v) => !LEADS.some(([m]) => m === v))
  const minutes = Math.round(Number(amount) * UNITS[unit])
  const valid = minutes > 0 && minutes <= 43200 && value.length < 6

  return (
    <div className="space-y-2">
      <Choices
        label="Reminders" multiple value={value} onChange={(v) => v.length <= 6 && onChange(v)}
        options={LEADS.map(([m, label]) => ({ value: m, label }))}
      />
      <div className="flex flex-wrap items-center gap-1.5">
        {custom.map((m) => (
          <button key={m} type="button" onClick={() => onChange(value.filter((v) => v !== m))} aria-label={`Remove ${leadLabel(m)}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground">
            {leadLabel(m)}<X className="size-3.5" />
          </button>
        ))}
        <Input type="number" min="1" inputMode="numeric" placeholder="Other" aria-label="Other lead time" className="w-22"
          value={amount} onChange={(e) => setAmount(e.target.value)} />
        <Select aria-label="Unit" className="w-30" value={unit} onChange={(e) => setUnit(e.target.value)}>
          {Object.keys(UNITS).map((u) => <option key={u}>{u}</option>)}
        </Select>
        <Button variant="outline" size="icon" aria-label="Add this lead time" disabled={!valid}
          onClick={() => { onChange([...new Set([...value, minutes])]); setAmount("") }}><Plus /></Button>
      </div>
    </div>
  )
}

/**
 * Every item is edited here. With `extracted`, values read from the screenshot
 * stay highlighted until the user changes them.
 */
export function ItemForm({ item, extracted = false, submitLabel, busy, error, onSubmit, secondary }) {
  const { data: me } = useMe()
  const id = useId()
  const [original] = useState(() => toValues(item))
  const [values, setValues] = useState(original)
  const existing = item?.reminders?.filter((r) => r.kind === "lead").map((r) => r.lead_minutes)
  const [leads, setLeads] = useState(item?.status === "scheduled" ? existing : me.default_leads)

  const set = (field) => (e) => setValues((v) => ({ ...v, [field]: e.target?.value ?? e }))
  const mark = (field) => extracted && values[field] && values[field] === original[field] && "highlighted"
  const input = (field) => ({ id: id + field, value: values[field], onChange: set(field), className: cn(mark(field)) })

  let problem = null
  if (values.start_time && !values.date) problem = "Pick a date before setting a time."
  else if (values.end_time && !values.start_time) problem = "Set a start time before an end time."
  else if (values.end_time && values.end_time <= values.start_time) problem = "The end time must be after the start time."
  const past = values.date && values.date < todayKey()

  function submit(event) {
    event.preventDefault()
    if (problem) return
    const { category, ...rest } = values
    onSubmit({
      ...rest,
      // The server keeps the category of a study session.
      category: category === "study" ? "other" : category,
      date: values.date || null, start_time: values.start_time || null, end_time: values.end_time || null,
      leads,
    })
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <div>
        <Label htmlFor={id + "title"}>Title</Label>
        <Input {...input("title")} required maxLength={200} className={cn("h-12 font-medium md:text-base", mark("title"))} />
      </div>

      {values.category !== "study" && (
        <div>
          <Label as="span">Category</Label>
          <Choices label="Category" options={categoryOptions} value={values.category} onChange={set("category")} />
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-[1.5fr_1fr_1fr]">
        <div className="col-span-2 sm:col-span-1">
          <Label htmlFor={id + "date"}>Date</Label>
          <Input type="date" {...input("date")} />
        </div>
        <div>
          <Label htmlFor={id + "start_time"}>Starts</Label>
          <Input type="time" {...input("start_time")} />
        </div>
        <div>
          <Label htmlFor={id + "end_time"}>Ends</Label>
          <Input type="time" {...input("end_time")} />
        </div>
        {(problem || past) && (
          <p className={cn("col-span-full flex items-center gap-2 text-sm", problem ? "text-destructive" : "text-(--deadline)")} role="alert">
            <TriangleAlert className="size-4 shrink-0" aria-hidden />{problem ?? "This date has already passed. Check the year."}
          </p>
        )}
      </div>

      <div>
        <Label htmlFor={id + "location"}>Place</Label>
        <Input {...input("location")} maxLength={200} placeholder="Room, address or link" />
      </div>
      <div>
        <Label htmlFor={id + "description"}>Description</Label>
        <Textarea {...input("description")} maxLength={4000} rows={3} />
      </div>

      <div>
        <Label as="span">Urgency</Label>
        <Choices label="Urgency" options={urgencyOptions} value={values.urgency} onChange={set("urgency")} />
      </div>
      <div>
        <Label as="span">Remind me before it</Label>
        <LeadPicker value={leads} onChange={setLeads} />
        {!values.start_time && leads.length > 0 && (
          <p className="mt-2 text-sm text-muted-foreground">Without a start time, reminders count back from 09:00 that day.</p>
        )}
      </div>

      {error && <p className="text-sm text-destructive" role="alert">{error.message}</p>}
      <div className="flex flex-wrap gap-2 pt-1">
        <Button type="submit" disabled={busy || Boolean(problem)} size="lg" className="flex-1 sm:flex-none">
          {typeof submitLabel === "function" ? submitLabel(values) : submitLabel}
        </Button>
        {secondary}
      </div>
    </form>
  )
}
