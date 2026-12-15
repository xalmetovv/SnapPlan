import * as SwitchPrimitive from "@radix-ui/react-switch"
import { ChevronDown } from "lucide-react"
import { cn } from "@/lib/utils"

const field =
  "w-full rounded-md border border-input bg-card px-3 text-base outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/25 disabled:opacity-50 md:text-sm"

export function Input({ className, ...props }) {
  return <input className={cn(field, "h-10", className)} {...props} />
}

export function Textarea({ className, ...props }) {
  return <textarea className={cn(field, "min-h-20 py-2 leading-relaxed", className)} {...props} />
}

/** The native select: best on phones, and it matches the other fields. */
export function Select({ className, children, ...props }) {
  return (
    <span className={cn("relative block", className)}>
      <select className={cn(field, "h-10 appearance-none pr-9")} {...props}>{children}</select>
      <ChevronDown className="pointer-events-none absolute top-3 right-3 size-4 text-muted-foreground" aria-hidden />
    </span>
  )
}

export function Label({ as: Comp = "label", className, ...props }) {
  return <Comp className={cn("mb-1.5 block text-sm font-medium", className)} {...props} />
}

export function Switch({ className, ...props }) {
  return (
    <SwitchPrimitive.Root
      className={cn("inline-flex h-6 w-11 shrink-0 items-center rounded-full border-2 border-transparent bg-input transition-colors data-[state=checked]:bg-primary disabled:opacity-50", className)}
      {...props}
    >
      <SwitchPrimitive.Thumb className="block size-5 rounded-full bg-white transition-transform data-[state=checked]:translate-x-5 dark:data-[state=checked]:bg-mark-ink" />
    </SwitchPrimitive.Root>
  )
}

/** One choice out of a few, or several with `multiple`. */
export function Choices({ label, options, value, onChange, multiple = false, className }) {
  const isOn = (v) => (multiple ? value.includes(v) : value === v)
  const pick = (v) => onChange(multiple ? (isOn(v) ? value.filter((x) => x !== v) : [...value, v]) : v)
  return (
    <div role="group" aria-label={label} className={cn("flex flex-wrap gap-1.5", className)}>
      {options.map(({ value: v, label: text, icon: Icon, tone }) => (
        <button
          key={v} type="button" aria-pressed={isOn(v)} onClick={() => pick(v)} style={tone && { "--tone": tone }}
          className={cn(
            "inline-flex h-9 items-center gap-1.5 rounded-md border px-3 text-sm transition-colors",
            isOn(v)
              ? tone ? "tint border-(--tone) font-medium" : "border-primary bg-primary font-medium text-primary-foreground"
              : "border-input bg-card text-muted-foreground hover:border-foreground/40 hover:text-foreground",
          )}
        >
          {Icon && <Icon className="size-4" aria-hidden />}
          {text}
        </button>
      ))}
    </div>
  )
}
