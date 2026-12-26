import i18n from 'i18next'
import { DateField } from '@/features/finance/date-field'
import { FancySelect } from '@/components/common/fancy-select'

type Props = { value?: string | number | readonly string[]; onChange?: (event: any) => void; withTime?: boolean; className?: string; 'aria-label'?: string; [key: string]: any }
const pad = (n: number) => String(n).padStart(2, '0')

export function ThemedTimeInput({ value, onChange, disabled, className }: Props) {
  const [hour = '00', minute = '00'] = String(value || '').split(':')
  const emit = (h: string, m: string) => onChange?.({ target: { value: `${h}:${m}` }, currentTarget: { value: `${h}:${m}` } })
  return <div dir="ltr" className={`flex items-center gap-1 ${className || ''}`}>
    <FancySelect className="w-20" disabled={disabled} value={hour} onChange={e => emit(e.target.value, minute)}>{Array.from({ length: 24 }, (_, i) => <option key={i} value={pad(i)}>{pad(i)}</option>)}</FancySelect>
    <span>:</span>
    <FancySelect className="w-20" disabled={disabled} value={minute} onChange={e => emit(hour, e.target.value)}>{Array.from({ length: 60 }, (_, i) => <option key={i} value={pad(i)}>{pad(i)}</option>)}</FancySelect>
  </div>
}

/** Themed date (and optional time) field: Jalali calendar in Persian. Value format matches native inputs. */
export function ThemedDateInput({ value, onChange, withTime, className, ...rest }: Props) {
  const [day = '', time = '00:00'] = String(value || '').split('T')
  const emit = (d: string, t: string) => { const next = d ? (withTime ? `${d}T${t}` : d) : ''; onChange?.({ target: { value: next }, currentTarget: { value: next } }) }
  const date = day ? new Date(`${day}T12:00:00`) : null
  return <div className={`flex flex-wrap items-center gap-2 ${className || ''}`}>
    <DateField fa={i18n.language?.startsWith('fa')} label={rest['aria-label'] || (i18n.language?.startsWith('fa') ? 'انتخاب تاریخ' : 'Pick a date')} value={date} onChange={d => emit(d ? `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}` : '', time)} />
    {withTime ? <ThemedTimeInput value={time.slice(0, 5)} onChange={e => emit(day, e.target.value)} /> : null}
  </div>
}
