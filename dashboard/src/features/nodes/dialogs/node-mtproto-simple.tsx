import { askConfirm } from '@/lib/dialogs'
import { ThemedDateInput } from '@/components/common/themed-date'
import { FancySelect } from '@/components/common/fancy-select'
import i18n from 'i18next'
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, Plus, Power, RefreshCcw, RotateCcw, Save, Trash2, Zap } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { $fetch } from '@/service/http'
import { useMt } from '@/features/nodes/mt-i18n'

type Proxy = {
  id: string
  name: string
  listen_host: string
  public_host: string
  port: number
  domain: string
  enabled: boolean
  client: null | {
    id: string
    name: string
    secret: string
    enabled: boolean
    quota: string | null
    quota_bytes?: number
    quota_reset: string
    expires: string | null
    used_bytes: number
    connections: number
    tg_url: string
    tme_url: string
  }
}

const UNITS = ['MB', 'GB', 'TB'] as const
const fmt = (n = 0) => {
  const u = ['B', 'KB', 'MB', 'GB', 'TB']
  let v = n, i = 0
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++ }
  return `${v.toFixed(i ? 2 : 0)} ${u[i]}`
}
const parseQuota = (q?: string | null): { n: string; u: (typeof UNITS)[number] } => {
  const m = /^\s*([\d.]+)\s*(MB|GB|TB)/i.exec(q || '')
  return m ? { n: m[1], u: m[2].toUpperCase() as (typeof UNITS)[number] } : { n: '', u: 'GB' }
}
const toQuota = (n: string, u: string) => (Number(n) > 0 ? `${Number(n)}${u}` : '')
const daysLeft = (e?: string | null) => {
  if (!e) return null
  const t = new Date(e.length <= 10 ? `${e}T23:59:59` : e).getTime()
  return Number.isNaN(t) ? null : Math.ceil((t - Date.now()) / 86400000)
}

export default function NodeMTProtoSimple({ nodeId }: { nodeId: number }) {
  const m = useMt()
  const qc = useQueryClient()
  const base = `/api/node/${nodeId}/mtproto`
  const key = [`${base}/simple-proxies`]
  const { data = [], isLoading, refetch } = useQuery({ queryKey: key, queryFn: () => $fetch<Proxy[]>(`${base}/simple-proxies`), retry: 1, refetchOnWindowFocus: false, refetchInterval: 30000 })
  const [f, setF] = useState({ name: 'Telegram Proxy', publicHost: '', host: '0.0.0.0', port: '8443', domain: 'storage.googleapis.com', qn: '', qu: 'GB', expires: '', reset: 'none' })
  const [edit, setEdit] = useState<Record<string, { name: string; qn: string; qu: string; expires: string; reset: string }>>({})
  const [busy, setBusy] = useState(false)
  const refresh = () => qc.invalidateQueries({ queryKey: key })
  const err = (e: any, d: string) => toast.error(e?.data?.detail || e?.message || d)
  const set = (k: string, v: string) => setF(s => ({ ...s, [k]: v }))

  const create = async () => {
    const port = Number(f.port)
    if (!f.name.trim() || !f.publicHost.trim() || !f.domain.trim() || !Number.isInteger(port) || port < 1 || port > 65535) return toast.error(i18n.t('hc.s93'))
    setBusy(true)
    try {
      const p = await $fetch<Proxy>(`${base}/simple-proxies`, { method: 'POST', body: { name: f.name.trim(), listen_host: f.host.trim(), public_host: f.publicHost.trim(), port, domain: f.domain.trim(), quota: toQuota(f.qn, f.qu) || null, expires: f.expires || null, quota_reset: f.reset, enabled: true } })
      toast.success(i18n.t('hc.s94'))
      if (p.client?.tg_url) { try { await navigator.clipboard.writeText(p.client.tg_url) } catch { /* optional */ } }
      setF(s => ({ ...s, name: `Telegram Proxy ${data.length + 2}`, port: String(port + 1) }))
      await refresh()
    } catch (e) { err(e, m('Could not create proxy')) } finally { setBusy(false) }
  }

  const toggle = async (p: Proxy) => {
    try {
      await $fetch(`${base}/inbounds/${p.id}`, { method: 'PUT', body: { name: p.name, listen_host: p.listen_host, public_host: p.public_host, port: p.port, domain: p.domain, enabled: !p.enabled } })
      toast.success(p.enabled ? m('Proxy stopped') : m('Proxy started')); await refresh()
    } catch (e) { err(e, m('Could not change state')) }
  }
  const saveLimits = async (p: Proxy) => {
    const e = edit[p.id]; if (!e) return
    try {
      await $fetch(`${base}/simple-proxies/${p.id}/limits`, { method: 'PUT', body: { name: e.name || undefined, quota: toQuota(e.qn, e.qu), expires: e.expires, quota_reset: e.reset } })
      toast.success(i18n.t('hc.s95')); setEdit(v => { const c = { ...v }; delete c[p.id]; return c }); await refresh()
    } catch (x) { err(x, m('Could not save limits')) }
  }
  const resetUsage = async (p: Proxy) => {
    if (!p.client || !await askConfirm('Reset used traffic for this proxy?')) return
    try { await $fetch(`${base}/inbounds/${p.id}/clients/${p.client.id}/reset-quota`, { method: 'POST', body: {} }); toast.success(i18n.t('hc.s96')); await refresh() } catch (x) { err(x, m('Could not reset usage')) }
  }
  const remove = async (p: Proxy) => {
    if (!await askConfirm(m('Delete proxy “{name}”?',{name:p.name}))) return
    try { await $fetch(`${base}/inbounds/${p.id}`, { method: 'DELETE' }); toast.success(i18n.t('hc.s97')); await refresh() } catch (x) { err(x, m('Could not delete proxy')) }
  }
  const copy = async (v: string) => { try { await navigator.clipboard.writeText(v); toast.success('Copied') } catch { toast.error(i18n.t('hc.s88')) } }
  const startEdit = (p: Proxy) => { const q = parseQuota(p.client?.quota); setEdit(v => ({ ...v, [p.id]: { name: p.name, qn: q.n, qu: q.u, expires: p.client?.expires?.slice(0, 10) || '', reset: p.client?.quota_reset || 'none' } })) }

  const sel = 'h-9 rounded-md border bg-background px-2 text-sm'
  return (
    <section className="space-y-3 rounded-xl border p-3">
      <div className="flex items-center justify-between">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><Zap className="h-4 w-4" />{m('Proxies with volume & expiry')}</h3>
        <Button size="sm" variant="outline" onClick={() => refetch()}><RefreshCcw className="mr-1 h-3 w-3" />{m('Refresh')}</Button>
      </div>
      <p className="text-xs text-muted-foreground">{m('Each proxy has its own port, traffic limit and expiry date. The Node cuts the proxy automatically when the volume is used up or the date passes.')}</p>

      <div className="grid gap-2 sm:grid-cols-2">
        <Input value={f.name} onChange={e => set('name', e.target.value)} placeholder={m('Name')} />
        <Input value={f.publicHost} onChange={e => set('publicHost', e.target.value)} placeholder={m('Public host / IP')} />
        <Input value={f.host} onChange={e => set('host', e.target.value)} placeholder={m('Listen IP (0.0.0.0)')} />
        <Input type="number" value={f.port} onChange={e => set('port', e.target.value)} placeholder={m('TCP port')} />
        <Input className="sm:col-span-2" value={f.domain} onChange={e => set('domain', e.target.value)} placeholder={m('FakeTLS fronting domain')} />
        <div className="flex gap-2"><Input type="number" min="0" value={f.qn} onChange={e => set('qn', e.target.value)} placeholder={m('Volume (empty = unlimited)')} /><FancySelect className={sel} value={f.qu} onChange={e => set('qu', e.target.value)}>{UNITS.map(u => <option key={u}>{u}</option>)}</FancySelect></div>
        <ThemedDateInput  value={f.expires} onChange={e => set('expires', e.target.value)} title={m('Expiry date (empty = never)')} />
        <FancySelect className={sel} value={f.reset} onChange={e => set('reset', e.target.value)}><option value="none">{m('No periodic reset')}</option><option value="monthly">{m('Reset usage monthly')}</option></FancySelect>
        <Button size="sm" disabled={busy} onClick={create}><Plus className="mr-1 h-4 w-4" />{busy ? m('Creating…') : m('Create and start')}</Button>
      </div>

      {isLoading ? <p className="text-xs text-muted-foreground">{m('Loading…')}</p> : data.length === 0 ? <p className="text-xs text-muted-foreground">{m('No proxies yet.')}</p> : data.map(p => {
        const c = p.client
        const left = daysLeft(c?.expires)
        const expired = left !== null && left < 0
        const total = c?.quota_bytes || 0
        const exhausted = total > 0 && (c?.used_bytes || 0) >= total
        const pct = total ? Math.min(100, ((c?.used_bytes || 0) / total) * 100) : 0
        const state = !p.enabled ? [m('Stopped'), 'text-muted-foreground'] : expired ? [m('Expired'), 'text-destructive'] : exhausted ? [m('Volume finished'), 'text-destructive'] : !c?.enabled ? [m('Client disabled'), 'text-destructive'] : [m('Active'), 'text-emerald-600']
        const e = edit[p.id]
        return (
          <div key={p.id} className="space-y-2 rounded-lg bg-muted/40 p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="flex items-center gap-2 font-medium">{p.name}<span className={`text-[10px] ${state[1]}`}>{state[0]}</span></div>
                <div className="text-xs text-muted-foreground">{p.public_host}:{p.port} · {p.domain}{c ? ` · ${c.connections} conn.` : ''}</div>
              </div>
              <div className="flex gap-1">
                <Button size="icon" variant="ghost" onClick={() => toggle(p)} aria-label={m('Start/Stop')}><Power className={`h-4 w-4 ${p.enabled ? 'text-emerald-600' : 'text-muted-foreground'}`} /></Button>
                <Button size="icon" variant="ghost" onClick={() => resetUsage(p)} aria-label={m('Reset usage')}><RotateCcw className="h-4 w-4" /></Button>
                <Button size="icon" variant="ghost" onClick={() => remove(p)} aria-label={m('Delete')}><Trash2 className="h-4 w-4 text-destructive" /></Button>
              </div>
            </div>
            {c && (
              <>
                <div className="space-y-1">
                  <div className="flex justify-between text-xs"><span>Used: {fmt(c.used_bytes)}{total ? ` / ${fmt(total)}` : ' / Unlimited'}</span><span>{c.expires ? (expired ? m('Expired') : `${left} day(s) left · ${c.expires.slice(0, 10)}`) : m('No expiry')}</span></div>
                  <div className="h-2 overflow-hidden rounded-full bg-border"><div className={`h-full ${pct >= 90 ? 'bg-destructive' : 'bg-primary'}`} style={{ width: `${total ? pct : 0}%` }} /></div>
                </div>
                <div className="flex flex-wrap items-start gap-3">
                  <div className="rounded-md bg-white p-1.5"><QRCodeSVG value={c.tg_url} size={110} /></div>
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="break-all font-mono text-[10px] text-muted-foreground">{c.tme_url}</div>
                    <div className="flex flex-wrap gap-1.5">
                      <Button size="sm" variant="outline" onClick={() => copy(c.tme_url)}><Copy className="mr-1 h-3 w-3" />{m('t.me link')}</Button>
                      <Button size="sm" variant="outline" onClick={() => copy(c.tg_url)}><Copy className="mr-1 h-3 w-3" />{m('tg:// link')}</Button>
                    </div>
                  </div>
                </div>
                {e ? (
                  <div className="grid gap-2 sm:grid-cols-2">
                    <Input value={e.name} onChange={x => setEdit(v => ({ ...v, [p.id]: { ...e, name: x.target.value } }))} placeholder={m('Name')} />
                    <div className="flex gap-2"><Input type="number" min="0" value={e.qn} onChange={x => setEdit(v => ({ ...v, [p.id]: { ...e, qn: x.target.value } }))} placeholder={m('Volume (empty = unlimited)')} /><FancySelect className={sel} value={e.qu} onChange={x => setEdit(v => ({ ...v, [p.id]: { ...e, qu: x.target.value } }))}>{UNITS.map(u => <option key={u}>{u}</option>)}</FancySelect></div>
                    <ThemedDateInput  value={e.expires} onChange={x => setEdit(v => ({ ...v, [p.id]: { ...e, expires: x.target.value } }))} />
                    <FancySelect className={sel} value={e.reset} onChange={x => setEdit(v => ({ ...v, [p.id]: { ...e, reset: x.target.value } }))}><option value="none">{m('No periodic reset')}</option><option value="monthly">{m('Reset usage monthly')}</option></FancySelect>
                    <div className="flex gap-2 sm:col-span-2"><Button size="sm" onClick={() => saveLimits(p)}><Save className="mr-1 h-3 w-3" />{m('Save')}</Button><Button size="sm" variant="ghost" onClick={() => setEdit(v => { const n = { ...v }; delete n[p.id]; return n })}>{m('Cancel')}</Button></div>
                  </div>
                ) : <Button size="sm" variant="outline" onClick={() => startEdit(p)}>{m('Edit volume / expiry')}</Button>}
              </>
            )}
          </div>
        )
      })}
    </section>
  )
}
