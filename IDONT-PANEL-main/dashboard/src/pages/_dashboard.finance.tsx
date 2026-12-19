import { useMemo, useState } from 'react'
import { useLocation } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Banknote, Download, Plus, RefreshCcw, Trash2, TrendingUp, Wallet, PiggyBank, Receipt, Gauge } from 'lucide-react'
import { Area, AreaChart, Bar, CartesianGrid, Cell, Line, Pie, PieChart, RadialBar, RadialBarChart, XAxis, YAxis, ComposedChart } from 'recharts'
import type { DateRange } from 'react-day-picker'
import { ChartContainer, ChartTooltip, ChartTooltipContent, ChartLegend, ChartLegendContent } from '@/components/ui/chart'
import { toast } from 'sonner'
import { $fetch, fetcher } from '@/service/http'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { DatePicker } from '@/components/common/date-picker'
import { formatDateByLocale, isPersianLocaleLanguage } from '@/utils/datePickerUtils'

type Entry = { id: string; title?: string; category?: string; payment_period?: string; supplier?: string; volume_gb?: string; customer_count?: number; amount: number; unit_price_snapshot?: number; occurred_at?: string; created_at?: string; due_at?: string; paid_amount?: number; note?: string }
type Data = { can_manage_costs: boolean; unit_price: number; orders: Entry[]; costs: Entry[]; summary: { order_count: number; customer_count: number; volume_gb: string; revenue: number; cost: number; net: number; cost_coverage_percent: number | null } }
const PALETTE = ['#a855f7', '#ec4899', '#22d3ee', '#facc15', '#34d399', '#fb923c']
const sel = 'h-10 w-full rounded-md border bg-background px-3 text-sm'

export default function FinancePage() {
  const { t, i18n } = useTranslation()
  const tr = (k: string, d: string) => t(`finance.${k}`, { defaultValue: d })
  const fa = isPersianLocaleLanguage(i18n.resolvedLanguage ?? i18n.language)
  const nf = useMemo(() => new Intl.NumberFormat(fa ? 'fa-IR' : undefined, { maximumFractionDigits: 0 }), [fa])
  const money = (v: number) => nf.format(v || 0)
  const fmtDate = (raw?: string, time = false) => (raw ? formatDateByLocale(new Date(raw), fa, time) : '')
  const path = useLocation().pathname.replace(/\/$/, '')
  const section = path.endsWith('/sales') ? 'sales' : path.endsWith('/costs') ? 'costs' : path.endsWith('/pricing') ? 'pricing' : 'overview'

  const qc = useQueryClient()
  const [range, setRange] = useState<DateRange | undefined>()
  const [unitPrice, setUnitPrice] = useState('')
  const [f, setF] = useState({ volume: '', customers: '1', amount: '', note: '' })
  const [c, setC] = useState({ title: '', amount: '', paid: '0', period: 'one_time', supplier: '', qty: '', unit: '', category: 'server' })
  const params = useMemo(() => {
    const p = new URLSearchParams()
    if (range?.from) p.set('start', new Date(range.from.setHours(0, 0, 0, 0)).toISOString())
    if (range?.to) p.set('end', new Date(new Date(range.to).setHours(23, 59, 59, 999)).toISOString())
    return p.toString()
  }, [range])
  const query = useQuery({ queryKey: ['/api/finance', params], queryFn: () => fetcher<Data>(`/api/finance${params ? `?${params}` : ''}`) })
  const refresh = () => qc.invalidateQueries({ queryKey: ['/api/finance'] })
  const err = (m: string) => () => toast.error(m)
  const priceM = useMutation({ mutationFn: () => fetcher('/api/finance/unit-price', { method: 'PUT', body: { unit_price: Number(unitPrice) } }), onSuccess: () => { toast.success(tr('priceSaved', 'Pricing saved')); setUnitPrice(''); refresh() }, onError: err(tr('priceFail', 'Could not save pricing')) })
  const orderM = useMutation({ mutationFn: () => fetcher('/api/finance/orders', { method: 'POST', body: { volume_gb: f.volume, customer_count: Number(f.customers), amount: Number(f.amount), note: f.note || null } }), onSuccess: () => { toast.success(tr('saleSaved', 'Sale recorded')); setF({ ...f, volume: '', amount: '', note: '' }); refresh() }, onError: err(tr('saleFail', 'Could not record sale')) })
  const costM = useMutation({ mutationFn: () => fetcher('/api/finance/costs', { method: 'POST', body: { category: c.category, title: c.title, amount: Number(c.amount), paid_amount: Number(c.paid || 0), payment_period: c.period, supplier: c.supplier || null, quantity_gb: c.qty || null, unit_price: c.unit ? Number(c.unit) : null } }), onSuccess: () => { toast.success(tr('costSaved', 'Cost recorded')); setC({ ...c, title: '', amount: '', paid: '0', supplier: '', qty: '', unit: '' }); refresh() }, onError: err(tr('costFail', 'Could not record cost')) })
  const delM = useMutation({ mutationFn: ({ kind, id }: { kind: 'orders' | 'costs'; id: string }) => fetcher(`/api/finance/${kind}/${id}`, { method: 'DELETE' }), onSuccess: refresh, onError: err(tr('deleteFail', 'Could not delete entry')) })
  const data = query.data
  const manage = !!data?.can_manage_costs

  const daily = useMemo(() => {
    const m = new Map<string, { key: string; day: string; revenue: number; costs: number; net: number; cum: number }>()
    const row = (raw: string) => {
      const key = new Date(raw).toISOString().slice(0, 10)
      if (!m.has(key)) m.set(key, { key, day: formatDateByLocale(new Date(`${key}T12:00:00`), fa).replace(/\/\d{4}$/, ''), revenue: 0, costs: 0, net: 0, cum: 0 })
      return m.get(key)!
    }
    for (const o of data?.orders ?? []) { const r = o.occurred_at || o.created_at; if (r) row(r).revenue += Number(o.amount || 0) }
    for (const x of data?.costs ?? []) { const r = x.created_at || x.due_at; if (r) row(r).costs += Number(x.amount || 0) }
    let cum = 0
    return [...m.values()].sort((a, b) => a.key.localeCompare(b.key)).slice(-60).map(r => { r.net = r.revenue - r.costs; cum += r.net; return { ...r, cum } })
  }, [data?.orders, data?.costs, fa])
  const byCat = useMemo(() => {
    const m = new Map<string, number>()
    for (const x of data?.costs ?? []) m.set(x.category || 'other', (m.get(x.category || 'other') || 0) + Number(x.amount || 0))
    return [...m.entries()].map(([name, value], i) => ({ name: tr(`cat.${name}`, name), value, fill: PALETTE[i % PALETTE.length] }))
  }, [data?.costs, fa])
  const volDay = useMemo(() => {
    const m = new Map<string, number>()
    for (const o of data?.orders ?? []) { const r = o.occurred_at || o.created_at; if (r) { const k = new Date(r).toISOString().slice(0, 10); m.set(k, (m.get(k) || 0) + Number(o.volume_gb || 0)) } }
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0])).slice(-30).map(([k, gb]) => ({ day: formatDateByLocale(new Date(`${k}T12:00:00`), fa).replace(/\/\d{4}$/, ''), gb: Math.round(gb * 100) / 100 }))
  }, [data?.orders, fa])
  const paid = (data?.costs ?? []).reduce((s, x) => s + Number(x.paid_amount || 0), 0)
  const total = data?.summary.cost || 0
  const coverage = Math.min(100, Math.round(data?.summary.cost_coverage_percent ?? (data?.summary.revenue ? 100 : 0)))

  const download = async (kind: 'csv' | 'xlsx') => {
    try {
      const url0 = `/api/finance/export.${kind}${params ? `?${params}` : ''}`
      const blob = kind === 'csv' ? new Blob([await fetcher<string>(url0)], { type: 'text/csv;charset=utf-8' }) : await $fetch<Blob>(url0, { responseType: 'blob' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a'); a.href = url; a.download = `idont-finance.${kind}`; a.click(); URL.revokeObjectURL(url)
    } catch { toast.error(tr('exportFail', 'Could not export finance report')) }
  }
  const field = (label: string, el: React.ReactNode) => <div className="space-y-1"><Label>{label}</Label>{el}</div>
  const stat = (label: string, value: string, Icon: any, tone: string) => (
    <Card key={label} className="relative overflow-hidden"><div className={`absolute inset-x-0 top-0 h-1 ${tone}`} /><CardHeader className="pb-2"><CardDescription className="flex items-center gap-2"><Icon className="h-4 w-4" />{label}</CardDescription><CardTitle className="text-2xl" dir="ltr">{value}</CardTitle></CardHeader></Card>
  )
  const empty = (txt: string) => <p className="py-6 text-center text-sm text-muted-foreground">{txt}</p>

  const header = (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><h1 className="flex items-center gap-2 text-2xl font-semibold"><Banknote className="h-6 w-6" />{tr(`title.${section}`, 'Finance')}</h1><p className="text-sm text-muted-foreground">{tr('subtitle', 'Private ledger for the signed-in account. Sale prices are kept as snapshots.')}</p></div>
      <div className="flex flex-wrap gap-2">
        <DatePicker mode="range" range={range} onRangeChange={setRange} placeholder={tr('range', 'Date range')} />
        <Button variant="outline" size="sm" onClick={() => download('csv')} disabled={!data}><Download className="me-2 h-4 w-4" />CSV</Button>
        <Button variant="outline" size="sm" onClick={() => download('xlsx')} disabled={!data}><Download className="me-2 h-4 w-4" />Excel</Button>
        <Button variant="outline" size="sm" onClick={() => query.refetch()} disabled={query.isFetching}><RefreshCcw className="me-2 h-4 w-4" />{tr('refresh', 'Refresh')}</Button>
      </div>
    </div>
  )

  const overview = <>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {stat(tr('revenue', 'Revenue'), data ? money(data.summary.revenue) : '—', TrendingUp, 'bg-gradient-to-r from-purple-500 to-pink-500')}
      {manage && stat(tr('costs', 'Costs'), data ? money(data.summary.cost) : '—', Wallet, 'bg-gradient-to-r from-pink-500 to-orange-400')}
      {manage && stat(tr('net', 'Net profit'), data ? money(data.summary.net) : '—', PiggyBank, 'bg-gradient-to-r from-emerald-400 to-cyan-400')}
      {stat(tr('volume', 'Volume (GB)'), data ? nf.format(Number(data.summary.volume_gb)) : '—', Receipt, 'bg-gradient-to-r from-cyan-400 to-blue-500')}
    </div>
    <div className="grid gap-4 xl:grid-cols-3">
      <Card className="xl:col-span-2"><CardHeader><CardTitle>{tr('chart.trend', 'Revenue, costs and cumulative profit')}</CardTitle><CardDescription>{tr('chart.trendDesc', 'Daily totals in the selected range')}</CardDescription></CardHeader><CardContent>
        {daily.length ? <ChartContainer config={{ revenue: { label: tr('revenue', 'Revenue'), color: PALETTE[0] }, costs: { label: tr('costs', 'Costs'), color: PALETTE[1] }, cum: { label: tr('cumNet', 'Cumulative profit'), color: PALETTE[4] } }} className="h-[300px] w-full">
          <ComposedChart data={daily} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <defs><linearGradient id="gRev" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor={PALETTE[0]} stopOpacity={0.7} /><stop offset="95%" stopColor={PALETTE[0]} stopOpacity={0.05} /></linearGradient></defs>
            <CartesianGrid vertical={false} strokeOpacity={0.2} /><XAxis dataKey="day" tickLine={false} axisLine={false} minTickGap={24} /><YAxis tickLine={false} axisLine={false} width={70} orientation={fa ? 'right' : 'left'} tickFormatter={v => money(Number(v))} />
            <ChartTooltip content={<ChartTooltipContent />} /><ChartLegend content={<ChartLegendContent />} />
            <Area type="monotone" dataKey="revenue" stroke={PALETTE[0]} fill="url(#gRev)" strokeWidth={2} />
            {manage && <Bar dataKey="costs" fill={PALETTE[1]} radius={[4, 4, 0, 0]} barSize={10} />}
            {manage && <Line type="monotone" dataKey="cum" stroke={PALETTE[4]} strokeWidth={2.5} dot={false} />}
          </ComposedChart></ChartContainer> : empty(tr('noData', 'No data in this period.'))}
      </CardContent></Card>
      {manage && <Card><CardHeader><CardTitle>{tr('chart.cats', 'Costs by category')}</CardTitle></CardHeader><CardContent>
        {byCat.length ? <ChartContainer config={{}} className="mx-auto h-[300px] w-full"><PieChart><ChartTooltip content={<ChartTooltipContent hideLabel />} /><Pie data={byCat} dataKey="value" nameKey="name" innerRadius={62} outerRadius={105} paddingAngle={3} strokeWidth={0}>{byCat.map((e, i) => <Cell key={i} fill={e.fill} />)}</Pie><ChartLegend content={<ChartLegendContent nameKey="name" />} /></PieChart></ChartContainer> : empty(tr('noData', 'No data in this period.'))}
      </CardContent></Card>}
    </div>
    <div className="grid gap-4 xl:grid-cols-3">
      <Card className="xl:col-span-2"><CardHeader><CardTitle>{tr('chart.volume', 'Sold volume per day (GB)')}</CardTitle></CardHeader><CardContent>
        {volDay.length ? <ChartContainer config={{ gb: { label: 'GB', color: PALETTE[2] } }} className="h-[220px] w-full"><AreaChart data={volDay}><defs><linearGradient id="gVol" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor={PALETTE[2]} stopOpacity={0.6} /><stop offset="95%" stopColor={PALETTE[2]} stopOpacity={0} /></linearGradient></defs><CartesianGrid vertical={false} strokeOpacity={0.2} /><XAxis dataKey="day" tickLine={false} axisLine={false} minTickGap={24} /><YAxis tickLine={false} axisLine={false} width={50} orientation={fa ? 'right' : 'left'} /><ChartTooltip content={<ChartTooltipContent />} /><Area type="monotone" dataKey="gb" stroke={PALETTE[2]} fill="url(#gVol)" strokeWidth={2} /></AreaChart></ChartContainer> : empty(tr('noData', 'No data in this period.'))}
      </CardContent></Card>
      {manage && <Card><CardHeader><CardTitle className="flex items-center gap-2"><Gauge className="h-5 w-5" />{tr('chart.coverage', 'Cost coverage')}</CardTitle><CardDescription>{tr('paidOf', 'Paid')}: {money(paid)} / {money(total)}</CardDescription></CardHeader><CardContent>
        <ChartContainer config={{}} className="mx-auto h-[220px] w-full"><RadialBarChart data={[{ name: 'c', v: coverage, fill: coverage >= 100 ? '#34d399' : PALETTE[1] }]} startAngle={90} endAngle={-270} innerRadius={70} outerRadius={105}><RadialBar dataKey="v" background cornerRadius={12} /><text x="50%" y="50%" textAnchor="middle" dominantBaseline="middle" className="fill-foreground text-3xl font-bold">{coverage}%</text></RadialBarChart></ChartContainer>
      </CardContent></Card>}
    </div>
  </>

  const salesForm = <Card><CardHeader><CardTitle className="flex items-center gap-2"><TrendingUp className="h-5 w-5" />{tr('saleEntry', 'Sale entry')}</CardTitle><CardDescription>{tr('saleEntryDesc', 'Each sale stores the unit price at the time of recording.')} ({tr('currentPrice', 'Current price')}: {money(data?.unit_price ?? 0)})</CardDescription></CardHeader><CardContent className="space-y-3">
    <div className="grid gap-2 sm:grid-cols-2">{field(tr('volumeGb', 'Volume (GB)'), <Input type="number" min="0.001" step="0.001" value={f.volume} onChange={e => setF({ ...f, volume: e.target.value, amount: e.target.value && data?.unit_price ? String(Math.round(Number(e.target.value) * data.unit_price)) : f.amount })} />)}{field(tr('customers', 'Customers'), <Input type="number" min="0" value={f.customers} onChange={e => setF({ ...f, customers: e.target.value })} />)}{field(tr('received', 'Received amount'), <Input type="number" min="0" value={f.amount} onChange={e => setF({ ...f, amount: e.target.value })} />)}{field(tr('note', 'Note (optional)'), <Input value={f.note} onChange={e => setF({ ...f, note: e.target.value })} />)}</div>
    <Button className="w-full" disabled={!f.volume || Number(f.volume) <= 0 || !f.amount || Number(f.amount) < 0 || orderM.isPending} onClick={() => orderM.mutate()}><Plus className="me-2 h-4 w-4" />{tr('recordSale', 'Record sale')}</Button></CardContent></Card>
  const salesList = <Card><CardHeader><CardTitle>{tr('recentSales', 'Sales')}</CardTitle><CardDescription>{data?.summary.order_count ?? 0} · {data?.summary.customer_count ?? 0} {tr('customers', 'Customers')}</CardDescription></CardHeader><CardContent className="space-y-2">
    {(data?.orders || []).slice().reverse().map(i => <div key={i.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"><div><div className="font-medium">{i.volume_gb} GB · {i.customer_count} {tr('customers', 'Customers')}</div><div className="text-xs text-muted-foreground">{fmtDate(i.occurred_at, true)} · {tr('unitSnap', 'unit price')} {money(i.unit_price_snapshot || 0)}</div>{i.note && <div className="text-xs text-muted-foreground">{i.note}</div>}</div><div className="flex items-center gap-2"><Badge>{money(i.amount)}</Badge><Button size="icon" variant="ghost" onClick={() => delM.mutate({ kind: 'orders', id: i.id })}><Trash2 className="h-4 w-4" /></Button></div></div>)}
    {!data?.orders?.length && empty(tr('noSales', 'No sales recorded in this period.'))}</CardContent></Card>

  const costForm = <Card><CardHeader><CardTitle className="flex items-center gap-2"><Wallet className="h-5 w-5" />{tr('costEntry', 'Cost entry')}</CardTitle></CardHeader><CardContent className="space-y-3"><div className="grid gap-2 sm:grid-cols-2">
    {field(tr('category', 'Category'), <select className={sel} value={c.category} onChange={e => setC({ ...c, category: e.target.value })}><option value="server">{tr('cat.server', 'Server')}</option><option value="traffic">{tr('cat.traffic', 'Traffic')}</option><option value="other">{tr('cat.other', 'Other')}</option></select>)}
    {field(tr('titleF', 'Title'), <Input value={c.title} onChange={e => setC({ ...c, title: e.target.value })} />)}
    {field(tr('totalAmount', 'Total amount'), <Input type="number" min="0" value={c.amount} onChange={e => setC({ ...c, amount: e.target.value })} />)}
    {field(tr('paidAmount', 'Paid amount'), <Input type="number" min="0" value={c.paid} onChange={e => setC({ ...c, paid: e.target.value })} />)}
    {field(tr('period', 'Payment period'), <select className={sel} value={c.period} onChange={e => setC({ ...c, period: e.target.value })}>{['one_time', 'monthly', 'quarterly', 'yearly'].map(p => <option key={p} value={p}>{tr(`per.${p}`, p)}</option>)}</select>)}
    {field(tr('supplier', 'Supplier (optional)'), <Input value={c.supplier} onChange={e => setC({ ...c, supplier: e.target.value })} />)}
    {field(tr('qty', 'Traffic GB (optional)'), <Input type="number" min="0.001" step="0.001" value={c.qty} onChange={e => setC({ ...c, qty: e.target.value })} />)}
    {field(tr('unitPrice', 'Unit price (optional)'), <Input type="number" min="0" value={c.unit} onChange={e => setC({ ...c, unit: e.target.value })} />)}</div>
    <Button className="w-full" variant="secondary" disabled={!c.title.trim() || !c.amount || Number(c.amount) < 0 || costM.isPending} onClick={() => costM.mutate()}><Plus className="me-2 h-4 w-4" />{tr('recordCost', 'Record cost')}</Button></CardContent></Card>
  const costList = <Card><CardHeader><CardTitle>{tr('recentCosts', 'Costs')}</CardTitle></CardHeader><CardContent className="space-y-2">
    {(data?.costs || []).slice().reverse().map(i => <div key={i.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"><div><div className="font-medium">{i.title}</div><div className="text-xs text-muted-foreground">{tr(`cat.${i.category}`, i.category || '')} · {tr(`per.${i.payment_period || 'one_time'}`, i.payment_period || '')} · {tr('paidOf', 'Paid')} {money(i.paid_amount || 0)} / {money(i.amount)} · {fmtDate(i.created_at, true)}</div></div><div className="flex items-center gap-2"><Badge variant="secondary">{money(i.amount)}</Badge><Button size="icon" variant="ghost" onClick={() => delM.mutate({ kind: 'costs', id: i.id })}><Trash2 className="h-4 w-4" /></Button></div></div>)}
    {!data?.costs?.length && empty(tr('noCosts', 'No costs recorded in this period.'))}</CardContent></Card>
  const pricing = <Card className="max-w-xl"><CardHeader><CardTitle>{tr('title.pricing', 'Pricing')}</CardTitle><CardDescription>{tr('currentPrice', 'Current price')}: {money(data?.unit_price ?? 0)}</CardDescription></CardHeader><CardContent className="flex gap-2"><Input type="number" min="0" value={unitPrice} placeholder={tr('pricePerGb', 'Price per GB')} onChange={e => setUnitPrice(e.target.value)} /><Button disabled={!unitPrice || priceM.isPending} onClick={() => priceM.mutate()}>{tr('savePrice', 'Save price')}</Button></CardContent></Card>

  return <div className="w-full space-y-4 p-4 pb-8">
    {header}
    {query.isError && <Card><CardContent className="p-4 text-sm text-destructive">{tr('loadFail', 'Could not load finance data. Check account permissions and API availability.')}</CardContent></Card>}
    {section === 'overview' && overview}
    {section === 'sales' && <div className="grid gap-4 xl:grid-cols-2">{salesForm}{salesList}</div>}
    {section === 'costs' && (manage ? <div className="grid gap-4 xl:grid-cols-2">{costForm}{costList}</div> : empty(tr('noAccess', 'You do not have access to costs.')))}
    {section === 'pricing' && pricing}
  </div>
}
