import { FancySelect } from '@/components/common/fancy-select'
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Banknote, Download, Plus, Trash2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, XAxis, YAxis } from 'recharts'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ChartContainer, ChartTooltip, ChartTooltipContent } from '@/components/ui/chart'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { DateField } from '@/features/finance/date-field'
import { $fetch, fetcher } from '@/service/http'

type Entry = { id: string; title?: string; category?: string; volume_gb?: string; customer_count?: number; amount: number; occurred_at?: string; created_at?: string; paid_amount?: number; note?: string }
type Finance = { can_manage_costs: boolean; unit_price: number; orders: Entry[]; costs: Entry[]; summary: { order_count: number; customer_count: number; volume_gb: string; revenue: number; cost: number; net: number } }

const TEXT = {
  en: { title: 'Accounting', overview: 'Overview', sales: 'Sales', costs: 'Costs', reports: 'Reports', from: 'From date', to: 'To date', revenue: 'Revenue', cost: 'Costs', net: 'Net profit', volume: 'Volume (GB)', trend: 'Revenue and costs', byCategory: 'Costs by category', volumeChart: 'Volume sold (GB)', newSale: 'New sale', customers: 'Customers', amount: 'Amount', paid: 'Paid amount', note: 'Note', record: 'Save', price: 'Price per GB', name: 'Title', category: 'Category', server: 'Server', traffic: 'Traffic', other: 'Other', empty: 'Nothing recorded yet.', saved: 'Saved.', failed: 'The operation failed.', excel: 'Excel report', csv: 'CSV report', exportHelp: 'Exports follow the selected date range.' },
  fa: { title: 'حسابداری', overview: 'داشبورد مالی', sales: 'فروش‌ها', costs: 'هزینه‌ها', reports: 'گزارش‌ها', from: 'از تاریخ', to: 'تا تاریخ', revenue: 'درآمد', cost: 'هزینه', net: 'سود خالص', volume: 'حجم (گیگابایت)', trend: 'روند درآمد و هزینه', byCategory: 'هزینه‌ها بر اساس دسته', volumeChart: 'حجم فروخته‌شده (گیگابایت)', newSale: 'ثبت فروش', customers: 'تعداد مشتری', amount: 'مبلغ', paid: 'مبلغ پرداخت‌شده', note: 'توضیحات', record: 'ذخیره', price: 'قیمت هر گیگ', name: 'عنوان', category: 'دسته', server: 'سرور', traffic: 'ترافیک', other: 'سایر', empty: 'هنوز موردی ثبت نشده است.', saved: 'ذخیره شد.', failed: 'عملیات انجام نشد.', excel: 'گزارش اکسل', csv: 'گزارش CSV', exportHelp: 'خروجی بر اساس بازه‌ی تاریخ انتخاب‌شده است.' },
}
const COLORS = ['hsl(var(--chart-1))', 'hsl(var(--chart-2))', 'hsl(var(--chart-3))']
const TABS = ['overview', 'sales', 'costs', 'reports'] as const

export default function FinancePage() {
  const { i18n } = useTranslation()
  const fa = i18n.language.startsWith('fa')
  const tx = TEXT[fa ? 'fa' : 'en']
  const locale = fa ? 'fa-IR-u-ca-persian' : 'en-US'
  const money = (value: number | string | undefined) => Number(value || 0).toLocaleString(fa ? 'fa-IR' : 'en-US', { maximumFractionDigits: 2 })
  const [search, setSearch] = useSearchParams()
  const qc = useQueryClient()
  const [start, setStart] = useState<Date | null>(null)
  const [end, setEnd] = useState<Date | null>(null)
  const [sale, setSale] = useState({ volume: '', customers: '1', amount: '', note: '' })
  const [cost, setCost] = useState({ title: '', amount: '', paid: '', category: 'server' })
  const [price, setPrice] = useState('')

  const params = useMemo(() => {
    const p = new URLSearchParams()
    if (start) p.set('start', new Date(start.setHours(0, 0, 0, 0)).toISOString())
    if (end) p.set('end', new Date(end.setHours(23, 59, 59, 999)).toISOString())
    return p.toString() ? `?${p}` : ''
  }, [start, end])
  const { data, isError } = useQuery({ queryKey: ['/api/finance', params], queryFn: () => fetcher<Finance>(`/api/finance${params}`) })
  const done = () => { toast.success(tx.saved); qc.invalidateQueries({ queryKey: ['/api/finance'] }) }
  const fail = () => toast.error(tx.failed)
  const addSale = useMutation({ mutationFn: () => fetcher('/api/finance/orders', { method: 'POST', body: { volume_gb: sale.volume, customer_count: Number(sale.customers), amount: Number(sale.amount), note: sale.note || null } }), onSuccess: () => { setSale({ volume: '', customers: '1', amount: '', note: '' }); done() }, onError: fail })
  const addCost = useMutation({ mutationFn: () => fetcher('/api/finance/costs', { method: 'POST', body: { category: cost.category, title: cost.title, amount: Number(cost.amount), paid_amount: Number(cost.paid || 0), payment_period: 'one_time', supplier: null, quantity_gb: null, unit_price: null } }), onSuccess: () => { setCost({ title: '', amount: '', paid: '', category: 'server' }); done() }, onError: fail })
  const savePrice = useMutation({ mutationFn: () => fetcher('/api/finance/unit-price', { method: 'PUT', body: { unit_price: Number(price) } }), onSuccess: () => { setPrice(''); done() }, onError: fail })
  const remove = useMutation({ mutationFn: (path: string) => fetcher(`/api/finance/${path}`, { method: 'DELETE' }), onSuccess: done, onError: fail })

  const canCosts = Boolean(data?.can_manage_costs)
  const requested = search.get('tab') as (typeof TABS)[number]
  const tabs = TABS.filter(key => key !== 'costs' || canCosts)
  const tab = tabs.includes(requested) ? requested : 'overview'

  const daily = useMemo(() => {
    const days = new Map<string, { key: string; day: string; revenue: number; cost: number; volume: number }>()
    const add = (item: Entry, field: 'revenue' | 'cost') => {
      const raw = item.occurred_at || item.created_at
      if (!raw) return
      const key = new Date(raw).toISOString().slice(0, 10)
      const row = days.get(key) ?? { key, day: new Date(`${key}T12:00:00`).toLocaleDateString(locale, { month: 'short', day: 'numeric' }), revenue: 0, cost: 0, volume: 0 }
      row[field] += Number(item.amount || 0)
      row.volume += Number(item.volume_gb || 0)
      days.set(key, row)
    }
    data?.orders.forEach(item => add(item, 'revenue'))
    data?.costs.forEach(item => add(item, 'cost'))
    return [...days.values()].sort((a, b) => a.key.localeCompare(b.key)).slice(-31)
  }, [data, locale])
  const categories = (['server', 'traffic', 'other'] as const).map(key => ({ name: tx[key], value: (data?.costs ?? []).filter(c => c.category === key).reduce((sum, c) => sum + Number(c.amount || 0), 0) })).filter(c => c.value > 0)

  const download = async (kind: 'csv' | 'xlsx') => {
    try {
      const blob = await $fetch<Blob>(`/api/finance/export.${kind}${params}`, { responseType: 'blob' })
      const url = URL.createObjectURL(blob)
      const link = Object.assign(document.createElement('a'), { href: url, download: `idont-finance.${kind}` })
      link.click()
      URL.revokeObjectURL(url)
    } catch { fail() }
  }
  const field = (label: string, value: string, onChange: (v: string) => void, type = 'number') => <div className="grid gap-1.5"><Label>{label}</Label><Input type={type} min="0" value={value} onChange={e => onChange(e.target.value)} /></div>
  const chart = (title: string, body: React.ReactElement, className = '') => <Card className={`overflow-hidden ${className}`}><CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader><CardContent>
    {daily.length === 0 ? <p className="py-16 text-center text-sm text-muted-foreground">{tx.empty}</p> : <div dir="ltr"><ChartContainer config={{ revenue: { label: tx.revenue, color: COLORS[0] }, cost: { label: tx.cost, color: COLORS[1] }, volume: { label: tx.volume, color: COLORS[2] } }} className="h-64 w-full">{body}</ChartContainer></div>}</CardContent></Card>
  const list = (kind: 'orders' | 'costs', items: Entry[]) => <Card><CardContent className="grid gap-2 p-3">
    {items.length === 0 ? <p className="py-8 text-center text-sm text-muted-foreground">{tx.empty}</p> : items.slice().reverse().map(item => <div key={item.id} className="flex items-center justify-between gap-3 rounded-xl border p-3">
      <div className="min-w-0"><p className="truncate font-medium">{kind === 'orders' ? `${money(item.volume_gb)} GB · ${money(item.customer_count)} ${tx.customers}` : item.title}</p>
        <p className="text-xs text-muted-foreground">{new Date(item.occurred_at || item.created_at || Date.now()).toLocaleDateString(locale)}{item.note ? ` · ${item.note}` : ''}</p></div>
      <div className="flex items-center gap-2"><b className="text-primary">{money(item.amount)}</b><Button size="icon" variant="ghost" onClick={() => remove.mutate(`${kind}/${item.id}`)}><Trash2 className="h-4 w-4" /></Button></div>
    </div>)}</CardContent></Card>

  const stats = [[tx.revenue, data?.summary.revenue], ...(canCosts ? [[tx.cost, data?.summary.cost], [tx.net, data?.summary.net]] : []), [tx.volume, data?.summary.volume_gb]] as [string, number | string | undefined][]

  return <div dir={fa ? 'rtl' : 'ltr'} className="w-full space-y-4 p-4 pb-8">
    <div className="flex flex-wrap items-center justify-between gap-3"><h1 className="flex items-center gap-2 text-2xl font-bold"><Banknote className="h-6 w-6 text-primary" />{tx.title}</h1>
      <div className="flex flex-wrap gap-2"><DateField fa={fa} label={tx.from} value={start} onChange={setStart} /><DateField fa={fa} label={tx.to} value={end} onChange={setEnd} /></div></div>
    <div className="flex gap-1 overflow-x-auto rounded-xl border bg-muted/40 p-1">{tabs.map(key => <button type="button" key={key} onClick={() => setSearch({ tab: key })} className={`whitespace-nowrap rounded-lg px-4 py-2 text-sm font-medium transition ${tab === key ? 'bg-primary text-primary-foreground shadow' : 'text-muted-foreground hover:bg-muted'}`}>{tx[key]}</button>)}</div>
    {isError ? <p className="text-sm text-destructive">{tx.failed}</p> : null}

    {tab === 'overview' ? <>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{stats.map(([label, value], i) => <Card key={label} className="relative overflow-hidden"><div className="absolute inset-x-0 top-0 h-1" style={{ background: COLORS[i % 3] }} /><CardContent className="p-4"><p className="text-sm text-muted-foreground">{label}</p><p className="mt-1 text-3xl font-bold tabular-nums">{money(value)}</p></CardContent></Card>)}</div>
      <div className="grid gap-4 xl:grid-cols-3">
        {chart(tx.trend, <AreaChart data={daily}><defs><linearGradient id="fin-rev" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={COLORS[0]} stopOpacity={0.5} /><stop offset="1" stopColor={COLORS[0]} stopOpacity={0} /></linearGradient></defs><CartesianGrid vertical={false} /><XAxis dataKey="day" tickLine={false} axisLine={false} /><YAxis width={55} tickLine={false} axisLine={false} tickFormatter={money} /><ChartTooltip content={<ChartTooltipContent />} /><Area type="monotone" dataKey="revenue" stroke={COLORS[0]} strokeWidth={3} fill="url(#fin-rev)" />{canCosts ? <Area type="monotone" dataKey="cost" stroke={COLORS[1]} strokeWidth={2} fill="transparent" /> : null}</AreaChart>, 'xl:col-span-2')}
        {canCosts && categories.length ? chart(tx.byCategory, <PieChart><ChartTooltip /><Pie data={categories} dataKey="value" nameKey="name" innerRadius={55} outerRadius={95} paddingAngle={4}>{categories.map((c, i) => <Cell key={c.name} fill={COLORS[i % 3]} />)}</Pie></PieChart>) : null}
      </div>
      {chart(tx.volumeChart, <BarChart data={daily}><CartesianGrid vertical={false} /><XAxis dataKey="day" tickLine={false} axisLine={false} /><YAxis width={45} tickLine={false} axisLine={false} /><ChartTooltip content={<ChartTooltipContent />} /><Bar dataKey="volume" fill={COLORS[2]} radius={[8, 8, 0, 0]} /></BarChart>)}
    </> : null}

    {tab === 'sales' ? <>
      <Card><CardHeader><CardTitle className="text-base">{tx.newSale}</CardTitle></CardHeader><CardContent className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {field(tx.volume, sale.volume, v => setSale({ ...sale, volume: v, amount: data?.unit_price ? String(Number(v) * data.unit_price) : sale.amount }))}
        {field(tx.customers, sale.customers, v => setSale({ ...sale, customers: v }))}{field(tx.amount, sale.amount, v => setSale({ ...sale, amount: v }))}{field(tx.note, sale.note, v => setSale({ ...sale, note: v }), 'text')}
        <Button className="sm:col-span-2 xl:col-span-4" disabled={!(Number(sale.volume) > 0) || !sale.amount || addSale.isPending} onClick={() => addSale.mutate()}><Plus className="me-1 h-4 w-4" />{tx.record}</Button>
        <div className="flex items-end gap-2 sm:col-span-2">{field(`${tx.price} (${money(data?.unit_price)})`, price, setPrice)}<Button variant="outline" disabled={!price} onClick={() => savePrice.mutate()}>{tx.record}</Button></div>
      </CardContent></Card>
      {list('orders', data?.orders ?? [])}
    </> : null}

    {tab === 'costs' ? <>
      <Card><CardContent className="grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-4">
        {field(tx.name, cost.title, v => setCost({ ...cost, title: v }), 'text')}
        <div className="grid gap-1.5"><Label>{tx.category}</Label><FancySelect className="h-10 rounded-md border bg-background px-3 text-sm" value={cost.category} onChange={e => setCost({ ...cost, category: e.target.value })}>{(['server', 'traffic', 'other'] as const).map(key => <option key={key} value={key}>{tx[key]}</option>)}</FancySelect></div>
        {field(tx.amount, cost.amount, v => setCost({ ...cost, amount: v }))}{field(tx.paid, cost.paid, v => setCost({ ...cost, paid: v }))}
        <Button className="sm:col-span-2 xl:col-span-4" disabled={!cost.title || !cost.amount || addCost.isPending} onClick={() => addCost.mutate()}><Plus className="me-1 h-4 w-4" />{tx.record}</Button>
      </CardContent></Card>
      {list('costs', data?.costs ?? [])}
    </> : null}

    {tab === 'reports' ? <Card><CardContent className="space-y-3 p-4"><p className="text-sm text-muted-foreground">{tx.exportHelp}</p><div className="flex flex-wrap gap-2">
      <Button onClick={() => download('xlsx')}><Download className="me-1 h-4 w-4" />{tx.excel}</Button><Button variant="outline" onClick={() => download('csv')}><Download className="me-1 h-4 w-4" />{tx.csv}</Button></div></CardContent></Card> : null}
  </div>
}
