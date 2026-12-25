import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Banknote, Download, Plus, RefreshCcw, Trash2, TrendingUp, Wallet } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from 'recharts'
import { ChartContainer, ChartTooltip } from '@/components/ui/chart'
import { toast } from 'sonner'
import { $fetch, fetcher } from '@/service/http'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'

type FinanceEntry = { id: string; title?: string; category?: string; volume_gb?: string; customer_count?: number; amount: number; unit_price_snapshot?: number; occurred_at?: string; created_at?: string; due_at?: string; paid_amount?: number; note?: string }
type FinanceData = { can_manage_costs: boolean; unit_price: number; orders: FinanceEntry[]; costs: FinanceEntry[]; summary: { order_count: number; customer_count: number; volume_gb: string; revenue: number; cost: number; net: number; cost_coverage_percent: number | null } }
const money = (value: number) => new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value)

export default function FinancePage() {
  const qc = useQueryClient()
  const [unitPrice, setUnitPrice] = useState('')
  const [volume, setVolume] = useState('')
  const [customers, setCustomers] = useState('1')
  const [amount, setAmount] = useState('')
  const [note, setNote] = useState('')
  const [costTitle, setCostTitle] = useState('')
  const [costAmount, setCostAmount] = useState('')
  const [costPaidAmount, setCostPaidAmount] = useState('0')
  const [costPeriod, setCostPeriod] = useState<'one_time' | 'monthly' | 'quarterly' | 'yearly'>('one_time')
  const [costSupplier, setCostSupplier] = useState('')
  const [costQuantityGb, setCostQuantityGb] = useState('')
  const [costUnitPrice, setCostUnitPrice] = useState('')
  const [costCategory, setCostCategory] = useState<'server' | 'traffic' | 'other'>('server')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const params = useMemo(() => { const p = new URLSearchParams(); if (start) p.set('start', new Date(start).toISOString()); if (end) p.set('end', new Date(end).toISOString()); return p.toString() }, [start, end])
  const query = useQuery({ queryKey: ['/api/finance', params], queryFn: () => fetcher<FinanceData>(`/api/finance${params ? `?${params}` : ''}`) })
  const refresh = () => qc.invalidateQueries({ queryKey: ['/api/finance'] })
  const priceMutation = useMutation({ mutationFn: () => fetcher('/api/finance/unit-price', { method: 'PUT', body: { unit_price: Number(unitPrice) } }), onSuccess: () => { toast.success('Pricing saved'); refresh() }, onError: () => toast.error('Could not save pricing') })
  const orderMutation = useMutation({ mutationFn: () => fetcher('/api/finance/orders', { method: 'POST', body: { volume_gb: volume, customer_count: Number(customers), amount: Number(amount), note: note || null } }), onSuccess: () => { toast.success('Sale recorded'); setVolume(''); setAmount(''); setNote(''); refresh() }, onError: () => toast.error('Could not record sale') })
  const costMutation = useMutation({ mutationFn: () => fetcher('/api/finance/costs', { method: 'POST', body: { category: costCategory, title: costTitle, amount: Number(costAmount), paid_amount: Number(costPaidAmount || 0), payment_period: costPeriod, supplier: costSupplier || null, quantity_gb: costQuantityGb ? costQuantityGb : null, unit_price: costUnitPrice ? Number(costUnitPrice) : null } }), onSuccess: () => { toast.success('Cost recorded'); setCostTitle(''); setCostAmount(''); setCostPaidAmount('0'); setCostSupplier(''); setCostQuantityGb(''); setCostUnitPrice(''); refresh() }, onError: () => toast.error('Could not record cost') })
  const deleteMutation = useMutation({ mutationFn: ({ kind, id }: { kind: 'orders' | 'costs'; id: string }) => fetcher(`/api/finance/${kind}/${id}`, { method: 'DELETE' }), onSuccess: refresh, onError: () => toast.error('Could not delete entry') })
  const data = query.data
  const dailyAnalytics = useMemo(() => {
    const days = new Map<string, { day: string; key: string; revenue: number; costs: number }>()
    for (const item of data?.orders ?? []) {
      const raw = item.occurred_at || item.created_at
      if (!raw) continue
      const key = new Date(raw).toISOString().slice(0, 10)
      const row = days.get(key) ?? { key, day: new Date(`${key}T00:00:00`).toLocaleDateString(), revenue: 0, costs: 0 }
      row.revenue += Number(item.amount || 0)
      days.set(key, row)
    }
    for (const item of data?.costs ?? []) {
      const raw = item.created_at || item.due_at
      if (!raw) continue
      const key = new Date(raw).toISOString().slice(0, 10)
      const row = days.get(key) ?? { key, day: new Date(`${key}T00:00:00`).toLocaleDateString(), revenue: 0, costs: 0 }
      row.costs += Number(item.amount || 0)
      days.set(key, row)
    }
    return [...days.values()].sort((a, b) => a.key.localeCompare(b.key)).slice(-31)
  }, [data?.orders, data?.costs])
  const exportCsv = async () => {
    try {
      const csv = await fetcher<string>(`/api/finance/export.csv${params ? `?${params}` : ''}`)
      const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = 'idont-finance.csv'
      anchor.click()
      URL.revokeObjectURL(url)
    } catch { toast.error('Could not export finance report') }
  }
  const exportXlsx = async () => {
    try {
      const blob = await $fetch<Blob>(`/api/finance/export.xlsx${params ? `?${params}` : ''}`, { responseType: 'blob' })
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = 'idont-finance.xlsx'
      anchor.click()
      URL.revokeObjectURL(url)
    } catch { toast.error('Could not export finance report') }
  }
  return <div className="w-full space-y-4 p-4 pb-8">
    <div className="flex flex-wrap items-center justify-between gap-3"><div><h1 className="text-2xl font-semibold flex items-center gap-2"><Banknote className="h-6 w-6"/>Finance & Revenue</h1><p className="text-sm text-muted-foreground">Private ledger for the signed-in account. Historical sale prices are kept as snapshots.</p></div><div className="flex gap-2"><Button variant="outline" size="sm" onClick={exportCsv} disabled={!data}><Download className="mr-2 h-4 w-4"/>Export CSV</Button><Button variant="outline" size="sm" onClick={exportXlsx} disabled={!data}><Download className="mr-2 h-4 w-4"/>Export Excel</Button><Button variant="outline" size="sm" onClick={() => query.refetch()} disabled={query.isFetching}><RefreshCcw className="mr-2 h-4 w-4"/>Refresh</Button></div></div>
    <div className="flex flex-wrap gap-2 items-end"><div className="space-y-1"><Label>From</Label><Input type="datetime-local" value={start} onChange={e => setStart(e.target.value)}/></div><div className="space-y-1"><Label>To</Label><Input type="datetime-local" value={end} onChange={e => setEnd(e.target.value)}/></div></div>
    {query.isError && <Card><CardContent className="p-4 text-sm text-destructive">Could not load finance data. Check account permissions and API availability.</CardContent></Card>}
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[['Revenue',data?.summary.revenue],...(data?.can_manage_costs ? [['Costs',data?.summary.cost],['Net',data?.summary.net]] : []),['Volume (GB)',data?.summary.volume_gb]].map(([label,value]) => <Card key={String(label)}><CardHeader className="pb-2"><CardDescription>{label}</CardDescription><CardTitle>{value === undefined ? '—' : typeof value === 'number' ? money(value) : value}</CardTitle></CardHeader></Card>)}</div>
    {dailyAnalytics.length > 0 && <Card><CardHeader><CardTitle>Daily revenue {data?.can_manage_costs ? '& costs' : ''}</CardTitle><CardDescription>Daily totals in the selected date range. Only this account's ledger is included.</CardDescription></CardHeader><CardContent><ChartContainer config={{ revenue: { label: 'Revenue', color: 'hsl(var(--chart-1))' }, costs: { label: 'Costs', color: 'hsl(var(--chart-2))' } }} className="h-[260px] w-full"><BarChart data={dailyAnalytics} margin={{ top: 8, right: 12, left: 4, bottom: 4 }}><CartesianGrid vertical={false}/><XAxis dataKey="day" tickLine={false} axisLine={false} minTickGap={24}/><YAxis tickLine={false} axisLine={false} width={72} tickFormatter={value => money(Number(value))}/><ChartTooltip cursor={false}/><Bar dataKey="revenue" fill="var(--color-revenue)" radius={[4,4,0,0]} isAnimationActive={dailyAnalytics.length < 60}/>{data?.can_manage_costs && <Bar dataKey="costs" fill="var(--color-costs)" radius={[4,4,0,0]} isAnimationActive={dailyAnalytics.length < 60}/>}</BarChart></ChartContainer></CardContent></Card>}
    <div className="grid gap-4 xl:grid-cols-2">
      <Card><CardHeader><CardTitle className="flex items-center gap-2"><TrendingUp className="h-5 w-5"/>Pricing & Sale Entry</CardTitle><CardDescription>Each sale stores the unit price used at the time of recording.</CardDescription></CardHeader><CardContent className="space-y-4">
        <div className="flex gap-2"><Input type="number" min="0" value={unitPrice} placeholder={`Current price: ${data?.unit_price ?? 0}`} onChange={e => setUnitPrice(e.target.value)}/><Button disabled={!unitPrice || priceMutation.isPending} onClick={() => priceMutation.mutate()}>Save price</Button></div>
        <div className="grid gap-2 sm:grid-cols-2"><div className="space-y-1"><Label>Volume (GB)</Label><Input type="number" min="0.001" step="0.001" value={volume} onChange={e => setVolume(e.target.value)}/></div><div className="space-y-1"><Label>Customers</Label><Input type="number" min="0" value={customers} onChange={e => setCustomers(e.target.value)}/></div><div className="space-y-1"><Label>Received amount</Label><Input type="number" min="0" value={amount} onChange={e => setAmount(e.target.value)}/></div><div className="space-y-1"><Label>Note (optional)</Label><Input value={note} onChange={e => setNote(e.target.value)}/></div></div>
        <Button className="w-full" disabled={!volume || Number(volume) <= 0 || !amount || Number(amount) < 0 || orderMutation.isPending} onClick={() => orderMutation.mutate()}><Plus className="mr-2 h-4 w-4"/>Record sale</Button>
      </CardContent></Card>
      {data?.can_manage_costs && <Card><CardHeader><CardTitle className="flex items-center gap-2"><Wallet className="h-5 w-5"/>Costs</CardTitle><CardDescription>Server, traffic and miscellaneous costs. Access is controlled by the account's permissions.</CardDescription></CardHeader><CardContent className="space-y-3"><div className="grid gap-2 sm:grid-cols-2"><div className="space-y-1"><Label>Category</Label><select className="h-10 w-full rounded-md border bg-background px-3 text-sm" value={costCategory} onChange={e => setCostCategory(e.target.value as any)}><option value="server">Server</option><option value="traffic">Traffic</option><option value="other">Other</option></select></div><div className="space-y-1"><Label>Title</Label><Input value={costTitle} onChange={e => setCostTitle(e.target.value)}/></div><div className="space-y-1"><Label>Total amount</Label><Input type="number" min="0" value={costAmount} onChange={e => setCostAmount(e.target.value)}/></div><div className="space-y-1"><Label>Paid amount</Label><Input type="number" min="0" value={costPaidAmount} onChange={e => setCostPaidAmount(e.target.value)}/></div><div className="space-y-1"><Label>Payment period</Label><select className="h-10 w-full rounded-md border bg-background px-3 text-sm" value={costPeriod} onChange={e => setCostPeriod(e.target.value as any)}><option value="one_time">One time</option><option value="monthly">Monthly</option><option value="quarterly">Quarterly</option><option value="yearly">Yearly</option></select></div><div className="space-y-1"><Label>Supplier (optional)</Label><Input value={costSupplier} onChange={e => setCostSupplier(e.target.value)}/></div><div className="space-y-1"><Label>Traffic volume GB (optional)</Label><Input type="number" min="0.001" step="0.001" value={costQuantityGb} onChange={e => setCostQuantityGb(e.target.value)}/></div><div className="space-y-1"><Label>Unit price (optional)</Label><Input type="number" min="0" value={costUnitPrice} onChange={e => setCostUnitPrice(e.target.value)}/></div></div><Button className="w-full" variant="secondary" disabled={!costTitle.trim() || !costAmount || Number(costAmount) < 0 || costMutation.isPending} onClick={() => costMutation.mutate()}><Plus className="mr-2 h-4 w-4"/>Record cost</Button></CardContent></Card>}
    </div>
    <Card><CardHeader><CardTitle>Recent sales</CardTitle><CardDescription>{data?.summary.order_count ?? 0} sales · {data?.summary.customer_count ?? 0} customers</CardDescription></CardHeader><CardContent className="space-y-2">{(data?.orders || []).slice().reverse().map(item => <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"><div><div className="font-medium">{item.volume_gb} GB · {item.customer_count} customers</div><div className="text-xs text-muted-foreground">{item.occurred_at ? new Date(item.occurred_at).toLocaleString() : ''} · unit price snapshot {money(item.unit_price_snapshot || 0)}</div>{item.note && <div className="text-xs text-muted-foreground">{item.note}</div>}</div><div className="flex items-center gap-2"><Badge>{money(item.amount)}</Badge><Button size="icon" variant="ghost" onClick={() => deleteMutation.mutate({ kind: 'orders', id: item.id })}><Trash2 className="h-4 w-4"/></Button></div></div>)}{!data?.orders?.length && <p className="py-4 text-center text-sm text-muted-foreground">No sales recorded in this period.</p>}</CardContent></Card>
    {data?.can_manage_costs && <Card><CardHeader><CardTitle>Recent costs</CardTitle></CardHeader><CardContent className="space-y-2">{(data?.costs || []).slice().reverse().map(item => <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"><div><div className="font-medium">{item.title}</div><div className="text-xs text-muted-foreground">{item.category} · {item.payment_period || 'one_time'} · paid {money(item.paid_amount || 0)} / {money(item.amount)} · {item.created_at ? new Date(item.created_at).toLocaleString() : ''}</div></div><div className="flex items-center gap-2"><Badge variant="secondary">{money(item.amount)}</Badge><Button size="icon" variant="ghost" onClick={() => deleteMutation.mutate({ kind: 'costs', id: item.id })}><Trash2 className="h-4 w-4"/></Button></div></div>)}{!data?.costs?.length && <p className="py-4 text-center text-sm text-muted-foreground">No costs recorded in this period.</p>}</CardContent></Card>}
  </div>
}
