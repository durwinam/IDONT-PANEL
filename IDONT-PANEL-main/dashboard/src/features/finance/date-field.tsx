import { useMemo, useState } from 'react'
import { CalendarDays, ChevronLeft, ChevronRight, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'

/** Own calendar that follows the panel language: Jalali for Persian, Gregorian otherwise. */
export function DateField({ value, onChange, label, fa }: { value: Date | null; onChange: (date: Date | null) => void; label: string; fa: boolean }) {
  const locale = fa ? 'fa-IR-u-ca-persian' : 'en-US'
  const [open, setOpen] = useState(false)
  const [cursor, setCursor] = useState(() => value ?? new Date())
  const dayOfMonth = useMemo(() => new Intl.DateTimeFormat(fa ? 'en-US-u-ca-persian' : 'en-US', { day: 'numeric' }), [fa])
  const num = (date: Date) => Number.parseInt(dayOfMonth.format(date), 10)
  const shift = (date: Date, days: number) => new Date(date.getFullYear(), date.getMonth(), date.getDate() + days, 12)
  const first = shift(cursor, 1 - num(cursor))
  const days: Date[] = [first]
  for (let next = shift(first, 1); num(next) !== 1; next = shift(next, 1)) days.push(next)
  const weekStart = fa ? 6 : 0
  const offset = (first.getDay() - weekStart + 7) % 7
  const weekdays = Array.from({ length: 7 }, (_, i) => new Intl.DateTimeFormat(fa ? 'fa-IR' : 'en-US', { weekday: 'narrow' }).format(new Date(2026, 0, 4 + ((i + weekStart) % 7))))

  return <Popover open={open} onOpenChange={setOpen}>
    <PopoverTrigger asChild><Button variant="outline" className="min-w-40 justify-start gap-2"><CalendarDays className="h-4 w-4 text-primary" />{value ? value.toLocaleDateString(locale) : label}</Button></PopoverTrigger>
    <PopoverContent className="w-72" dir={fa ? 'rtl' : 'ltr'}>
      <div className="mb-2 flex items-center justify-between">
        <Button size="icon" variant="ghost" onClick={() => setCursor(shift(first, -1))}>{fa ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}</Button>
        <span className="text-sm font-semibold">{first.toLocaleDateString(locale, { month: 'long', year: 'numeric' })}</span>
        <Button size="icon" variant="ghost" onClick={() => setCursor(shift(days[days.length - 1], 1))}>{fa ? <ChevronLeft className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}</Button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center text-xs">
        {weekdays.map((day, i) => <span key={i} className="py-1 text-muted-foreground">{day}</span>)}
        {Array.from({ length: offset }, (_, i) => <span key={`gap-${i}`} />)}
        {days.map(day => <button type="button" key={day.getTime()} onClick={() => { onChange(day); setOpen(false) }}
          className={`h-8 rounded-md transition hover:bg-primary/15 ${value?.toDateString() === day.toDateString() ? 'bg-primary text-primary-foreground' : ''}`}>{num(day).toLocaleString(fa ? 'fa-IR' : 'en-US')}</button>)}
      </div>
      {value ? <Button size="sm" variant="ghost" className="mt-2 w-full" onClick={() => { onChange(null); setOpen(false) }}><X className="me-1 h-4 w-4" />{fa ? 'پاک کردن' : 'Clear'}</Button> : null}
    </PopoverContent>
  </Popover>
}
