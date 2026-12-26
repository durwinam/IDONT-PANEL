import { askConfirm } from '@/lib/dialogs'
import { ThemedDateInput } from '@/components/common/themed-date'
import i18n from 'i18next'
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, CalendarClock, Plus, RefreshCw, Send, ShieldCheck, Trash2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { CopyButton } from '@/components/common/copy-button'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ProxySettingsCard } from '@/features/nodes/mtproto-proxy-settings'
import { AdTagDialog, ConnectionDialog, TunnelFields, TunnelsCard, TUNNELS_KEY, emptyTunnel, tunnelBody, tunnelReady, type TunnelValue } from '@/features/nodes/mtproto-tunnel-dialogs'
import { isOwner as isOwnerAdmin } from '@/utils/rbac'
import { fetcher } from '@/service/http'
import { useAdmin } from '@/hooks/use-admin'
import { formatBytes } from '@/utils/formatByte'

type ProxyItem = { id: number; name: string; node_id: number; public_host: string; port: number; secret: string; enabled: boolean; data_limit: number | null; expire_at: string | null; used_bytes: number; connections: number; connection?: 'direct' | 'tunnel'; forward_name?: string | null; ad_tag?: string | null }
type ProxyForm = { name: string; port: string; mode: 'direct' | 'tunnel'; tunnel: TunnelValue; quota: string; expires: string }
const emptyForm: ProxyForm = { name: '', port: '', mode: 'direct', tunnel: emptyTunnel, quota: '', expires: '' }

export default function MyMTProtoProxiesPage() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const { admin } = useAdmin()
  const isOwner = isOwnerAdmin(admin as any)
  const [addressProxy, setAddressProxy] = useState<ProxyItem | null>(null)
  const [connProxy, setConnProxy] = useState<ProxyItem | null>(null)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<'all' | 'active' | 'disabled' | 'tunnel'>('all')
  const [adTagProxy, setAdTagProxy] = useState<ProxyItem | null>(null)
  const [publicAddress, setPublicAddress] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [editProxy, setEditProxy] = useState<ProxyItem | null>(null)
  const [form, setForm] = useState<ProxyForm>(emptyForm)
  const [editQuota, setEditQuota] = useState('')
  const [editExpiry, setEditExpiry] = useState('')
  const { data = [], isLoading, isError, isFetching, refetch } = useQuery({
    queryKey: ['my-mtproto-proxies'],
    queryFn: () => fetcher<ProxyItem[]>('/api/my-mtproto-proxies'),
  })
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: TUNNELS_KEY })
    return queryClient.invalidateQueries({ queryKey: ['my-mtproto-proxies'] })
  }
  const createMutation = useMutation({
    mutationFn: () => fetcher<ProxyItem>('/api/my-mtproto-proxies', { method: 'POST', body: { name: form.name, port: Number(form.port), mode: form.mode, ...(form.mode === 'tunnel' ? tunnelBody(form.tunnel) : {}), quota: form.quota.trim() ? (/^[0-9.]+$/.test(form.quota.trim()) ? `${form.quota.trim()}GB` : form.quota.trim()) : null, expires: form.expires || null } }),
    onSuccess: async () => { setCreateOpen(false); setForm(emptyForm); await refresh(); toast.success(t('nodes.mtproto.created', { defaultValue: 'MTProto proxy created.' })) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const limitsMutation = useMutation({
    mutationFn: () => fetcher(`/api/my-mtproto-proxies/${editProxy!.id}/limits`, { method: 'PUT', body: { quota: editQuota, expires: editExpiry, name: editProxy!.name } }),
    onSuccess: async () => { setEditProxy(null); await refresh(); toast.success(t('nodes.mtproto.updated', { defaultValue: 'Proxy limits updated.' })) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const addressMutation = useMutation({
    mutationFn: () => fetcher(`/api/my-mtproto-proxies/${addressProxy!.id}/public-address`, { method: 'PATCH', body: { public_address: publicAddress.trim() } }),
    onSuccess: async () => { setAddressProxy(null); setPublicAddress(''); await refresh(); toast.success(i18n.t('hc.s143')) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) => fetcher(`/api/my-mtproto-proxies/${id}/enabled`, { method: 'PUT', body: { enabled } }),
    onSuccess: refresh,
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const resetMutation = useMutation({
    mutationFn: (id: number) => fetcher(`/api/my-mtproto-proxies/${id}/reset-quota`, { method: 'POST' }),
    onSuccess: async () => { await refresh(); toast.success(t('nodes.mtproto.quotaReset', { defaultValue: 'Traffic usage reset.' })) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const deleteMutation = useMutation({
    mutationFn: (id: number) => fetcher(`/api/my-mtproto-proxies/${id}`, { method: 'DELETE' }),
    onSuccess: async () => { await refresh(); toast.success(t('deleteSuccess', { defaultValue: 'Deleted successfully.' })) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const visible = useMemo(() => {
    const q = search.trim().toLowerCase()
    return data.filter(item => (!q || `${item.name} ${item.public_host}`.toLowerCase().includes(q)) && (filter === 'all' || (filter === 'active' && item.enabled) || (filter === 'disabled' && !item.enabled) || (filter === 'tunnel' && item.connection === 'tunnel')))
  }, [data, search, filter])
  const stats = useMemo(() => ({ used: data.reduce((sum, item) => sum + (item.used_bytes || 0), 0), active: data.filter(item => item.enabled).length }), [data])

  const startEdit = (item: ProxyItem) => { setEditProxy(item); setEditQuota(item.data_limit ? String((item.data_limit / 1024 ** 3).toFixed(2)) + 'GB' : ''); setEditExpiry(item.expire_at ? item.expire_at.slice(0, 10) : '') }

  return <div className="w-full space-y-5 p-4 pb-8">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="space-y-1"><h1 className="flex items-center gap-2 text-2xl font-semibold"><Send className="h-6 w-6 text-primary" />{t('nodes.myMtprotoProxies', { defaultValue: 'My MT Proxies' })}</h1><p className="text-sm text-muted-foreground">{t('nodes.mtproto.ownDescription', { defaultValue: 'Create and manage your own MTProto proxies. Node, domain and FakeTLS are set automatically.' })}</p></div>
      <div className="flex gap-2"><Button variant="outline" onClick={() => refetch()} disabled={isFetching}><RefreshCw className={`mr-2 h-4 w-4 ${isFetching ? 'animate-spin' : ''}`} />{t('refresh')}</Button><Button onClick={() => setCreateOpen(true)}><Plus className="mr-2 h-4 w-4" />{t('nodes.mtproto.create', { defaultValue: 'Create proxy' })}</Button></div>
    </div>
    <Tabs defaultValue="proxies" className="space-y-5">
    {isOwner ? <TabsList><TabsTrigger value="proxies">{t('nodes.proxyTabs.proxies', { defaultValue: 'Proxies' })}</TabsTrigger><TabsTrigger value="tunnels">{t('nodes.proxyTabs.tunnels', { defaultValue: 'Tunnels' })}</TabsTrigger><TabsTrigger value="settings">{t('nodes.proxyTabs.settings', { defaultValue: 'Domain and Node' })}</TabsTrigger></TabsList> : null}
    {isOwner ? <TabsContent value="tunnels"><TunnelsCard /></TabsContent> : null}
    {isOwner ? <TabsContent value="settings"><ProxySettingsCard /></TabsContent> : null}
    <TabsContent value="proxies" className="space-y-5">
    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
      <Input value={search} onChange={event => setSearch(event.target.value)} placeholder={t('nodes.tunnel.search', { defaultValue: 'Search proxies...' })} className="sm:max-w-xs" />
      <div className="flex flex-wrap gap-1.5">{(['all', 'active', 'disabled', 'tunnel'] as const).map(key => <Button key={key} size="sm" variant={filter === key ? 'default' : 'outline'} onClick={() => setFilter(key)}>{t(`nodes.tunnel.filter.${key}`, { defaultValue: { all: 'All', active: 'Active', disabled: 'Disabled', tunnel: 'Tunnel' }[key] })}</Button>)}</div>
    </div>
    <div className="grid gap-3 sm:grid-cols-2"><Card><CardContent className="flex items-center justify-between p-4"><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.totalUsed', { defaultValue: 'Total used traffic' })}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{formatBytes(stats.used)}</p></div><Activity className="h-6 w-6 text-primary" /></CardContent></Card><Card><CardContent className="flex items-center justify-between p-4"><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.proxyCount', { defaultValue: 'Proxies' })}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{data.length} <span className="text-sm font-normal text-muted-foreground">· {stats.active} {t('active')}</span></p></div><ShieldCheck className="h-6 w-6 text-primary" /></CardContent></Card></div>
    {isLoading ? <div className="grid gap-3 md:grid-cols-2">{[1,2].map(n => <Skeleton key={n} className="h-48 rounded-xl" />)}</div> : null}
    {isError ? <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('pasarguardPro.loadError', { defaultValue: 'Could not load proxies.' })}</CardContent></Card> : null}
    {!isLoading && !isError && data.length === 0 ? <Card><CardContent className="p-10 text-center"><Send className="mx-auto mb-3 h-8 w-8 text-muted-foreground" /><p className="font-medium">{t('nodes.mtproto.empty', { defaultValue: 'No MTProto proxies yet' })}</p><p className="mt-1 text-sm text-muted-foreground">{t('nodes.mtproto.emptyAuto', { defaultValue: 'Create your first proxy. Node, domain and FakeTLS are set automatically.' })}</p><Button className="mt-4" onClick={() => setCreateOpen(true)}><Plus className="mr-2 h-4 w-4" />{t('nodes.mtproto.create', { defaultValue: 'Create proxy' })}</Button></CardContent></Card> : null}
    <div className="grid gap-3 md:grid-cols-2">{visible.map(item => <Card key={item.id}>
      <CardHeader className="pb-3"><div className="flex items-start justify-between gap-2"><div className="min-w-0"><CardTitle className="truncate text-base">{item.name}</CardTitle><CardDescription className="mt-1 break-all">{item.public_host}:{item.port} <Badge variant="outline" className="ml-1">{item.connection === 'tunnel' ? t('nodes.tunnel.viaTunnel', { defaultValue: 'Via tunnel' }) : t('nodes.tunnel.direct', { defaultValue: 'Direct' })}</Badge></CardDescription></div><Badge variant={item.enabled ? 'default' : 'secondary'}>{item.enabled ? t('active') : t('disabled')}</Badge></div></CardHeader>
      <CardContent className="space-y-3"><div className="grid grid-cols-2 gap-3 text-sm"><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.usage', { defaultValue: 'Usage' })}</p><p className="font-medium tabular-nums">{formatBytes(item.used_bytes || 0)}</p></div><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.connections', { defaultValue: 'Connections' })}</p><p className="font-medium tabular-nums">{item.connections || 0}</p></div><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.node', { defaultValue: 'Assigned Node' })}</p><p className="font-medium">#{item.node_id}</p></div><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.expiry', { defaultValue: 'Expiry' })}</p><p className="font-medium">{item.expire_at ? new Date(item.expire_at).toLocaleDateString() : t('unlimited', { defaultValue: 'Unlimited' })}</p></div></div><div className="flex flex-wrap items-center gap-2"><CopyButton value={`tg://proxy?server=${encodeURIComponent(item.public_host)}&port=${item.port}&secret=${encodeURIComponent(item.secret)}`} className="h-8" copiedMessage="copied" defaultMessage={t('nodes.mtproto.copyLink', { defaultValue: 'Copy Telegram proxy link' })} showToast />{isOwner && <Button size="sm" variant="outline" onClick={() => { setAddressProxy(item); setPublicAddress(item.public_host) }}>{i18n.t('hc.s139')}</Button>}<Button size="sm" variant="outline" onClick={() => startEdit(item)}><CalendarClock className="mr-1.5 h-4 w-4" />{t('edit')}</Button><Button size="sm" variant="outline" onClick={() => toggleMutation.mutate({ id: item.id, enabled: !item.enabled })} disabled={toggleMutation.isPending}>{item.enabled ? t('disable') : t('enable')}</Button><Button size="sm" variant="outline" onClick={async () => { if (await askConfirm(t('nodes.mtproto.resetConfirm', { defaultValue: 'Reset traffic usage for this proxy?' }))) resetMutation.mutate(item.id) }} disabled={resetMutation.isPending}>{t('nodes.mtproto.resetUsage', { defaultValue: 'Reset usage' })}</Button><Button size="sm" variant="ghost" className="text-destructive" onClick={async () => { if (await askConfirm(t('confirmDelete', { defaultValue: 'Delete this proxy?' }))) deleteMutation.mutate(item.id) }} disabled={deleteMutation.isPending}><Trash2 className="mr-1.5 h-4 w-4" />{t('delete')}</Button></div><div className="flex flex-wrap gap-2 pt-1"><Button size="sm" variant="outline" onClick={() => setConnProxy(item)}>{t('nodes.tunnel.connection', { defaultValue: 'Connection mode' })}</Button><Button size="sm" variant="outline" onClick={() => setAdTagProxy(item)}>{t('nodes.tunnel.sponsor', { defaultValue: 'Sponsor channel' })}{item.ad_tag ? ' ✓' : ''}</Button></div></CardContent>
    </Card>)}</div>

    </TabsContent></Tabs>

    <Dialog open={createOpen} onOpenChange={setCreateOpen}><DialogContent className="max-h-[90vh] overflow-y-auto"><DialogHeader><DialogTitle>{t('nodes.mtproto.create', { defaultValue: 'Create proxy' })}</DialogTitle><DialogDescription>{t('nodes.mtproto.autoAll', { defaultValue: 'The Node, domain and FakeTLS are set automatically.' })}</DialogDescription></DialogHeader><div className="grid gap-3"><div className="grid gap-1.5"><Label>{t('name')}</Label><Input value={form.name} onChange={e => setForm(v => ({ ...v, name: e.target.value }))} /></div><div className="grid gap-1.5"><Label>{t('nodes.mtproto.port', { defaultValue: 'Port' })}</Label><Input type="number" min="1" max="65535" value={form.port} onChange={e => setForm(v => ({ ...v, port: e.target.value }))} /></div><div className="grid grid-cols-2 gap-2">{(['direct', 'tunnel'] as const).map(mode => <Button key={mode} type="button" variant={form.mode === mode ? 'default' : 'outline'} onClick={() => setForm(v => ({ ...v, mode }))}>{mode === 'direct' ? t('nodes.tunnel.direct', { defaultValue: 'Direct' }) : t('nodes.tunnel.viaTunnel', { defaultValue: 'Via tunnel' })}</Button>)}</div>{form.mode === 'tunnel' ? <TunnelFields value={form.tunnel} onChange={tunnel => setForm(v => ({ ...v, tunnel }))} port={Number(form.port)} isOwner={isOwner} /> : null}<div className="grid gap-1.5"><Label>{t('nodes.mtproto.quota', { defaultValue: 'Traffic quota (e.g. 10GB)' })}</Label><Input placeholder="10GB" value={form.quota} onChange={e => setForm(v => ({ ...v, quota: e.target.value }))} /></div><div className="grid gap-1.5"><Label>{t('nodes.mtproto.expiry', { defaultValue: 'Expiry (YYYY-MM-DD)' })}</Label><ThemedDateInput  value={form.expires} onChange={e => setForm(v => ({ ...v, expires: e.target.value }))} /></div></div><DialogFooter><Button variant="outline" onClick={() => setCreateOpen(false)}>{t('cancel')}</Button><Button disabled={!form.name.trim() || !form.port || (form.mode === 'tunnel' && !tunnelReady(form.tunnel)) || createMutation.isPending} onClick={() => createMutation.mutate()}>{createMutation.isPending ? t('loading') : t('create')}</Button></DialogFooter></DialogContent></Dialog>
    <Dialog open={Boolean(addressProxy)} onOpenChange={open => !open && setAddressProxy(null)}><DialogContent><DialogHeader><DialogTitle>{i18n.t('hc.s140')}</DialogTitle><DialogDescription>{i18n.t('hc.s141')}</DialogDescription></DialogHeader><div className="grid gap-1.5"><Label>{i18n.t('hc.s142')}</Label><Input value={publicAddress} onChange={e => setPublicAddress(e.target.value)} placeholder="proxy.example.com" /></div><DialogFooter><Button variant="outline" onClick={() => setAddressProxy(null)}>{t('cancel')}</Button><Button disabled={!publicAddress.trim() || addressMutation.isPending} onClick={() => addressMutation.mutate()}>{addressMutation.isPending ? t('loading') : t('save')}</Button></DialogFooter></DialogContent></Dialog>
    <Dialog open={Boolean(editProxy)} onOpenChange={open => !open && setEditProxy(null)}><DialogContent><DialogHeader><DialogTitle>{t('nodes.mtproto.editLimits', { defaultValue: 'Edit quota and expiry' })}</DialogTitle></DialogHeader><div className="grid gap-3"><div className="grid gap-1.5"><Label>{t('nodes.mtproto.quota', { defaultValue: 'Traffic quota' })}</Label><Input placeholder="10GB (empty = unlimited)" value={editQuota} onChange={e => setEditQuota(e.target.value)} /></div><div className="grid gap-1.5"><Label>{t('nodes.mtproto.expiry', { defaultValue: 'Expiry' })}</Label><ThemedDateInput  value={editExpiry} onChange={e => setEditExpiry(e.target.value)} /></div></div><DialogFooter><Button variant="outline" onClick={() => setEditProxy(null)}>{t('cancel')}</Button><Button onClick={() => limitsMutation.mutate()} disabled={limitsMutation.isPending}>{t('save')}</Button></DialogFooter></DialogContent></Dialog>
    <ConnectionDialog isOwner={isOwner} proxy={connProxy} onClose={() => setConnProxy(null)} onDone={() => refresh()} />
    <AdTagDialog proxy={adTagProxy} onClose={() => setAdTagProxy(null)} onDone={() => refresh()} />
  </div>
}
