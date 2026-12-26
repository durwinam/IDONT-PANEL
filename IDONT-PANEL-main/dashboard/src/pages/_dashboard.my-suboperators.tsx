import { askConfirm } from '@/lib/dialogs'
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, Plus, RefreshCw, ShieldCheck, Trash2, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { fetcher } from '@/service/http'
import { useAdmin } from '@/hooks/use-admin'
import { formatBytes, gbToBytes } from '@/utils/formatByte'

type GroupOption = { id: number; name: string }
type Options = { role_id: number; groups: GroupOption[]; my_hosts_enabled: boolean }
type Suboperator = { id: number; username: string; status: string; parent_blocked?: boolean; data_limit: number | null; used_traffic: number; expires_at: string | null; validity_days: number; allowed_group_ids?: number[] | null; created_by_username?: string }
type CreateForm = { username: string; password: string; data_limit_gb: string; validity_days: string; group_ids: number[]; my_hosts_enabled: boolean }
const emptyForm: CreateForm = { username: '', password: '', data_limit_gb: '', validity_days: '30', group_ids: [], my_hosts_enabled: true }

export default function MySuboperatorsPage() {
  const { t } = useTranslation()
  const { admin } = useAdmin()
  const isOwner = Boolean((admin as any)?.role?.is_owner === true)
  const queryClient = useQueryClient()
  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState<CreateForm>(emptyForm)
  const [editItem, setEditItem] = useState<Suboperator | null>(null)
  const [editQuota, setEditQuota] = useState('')
  const [editDays, setEditDays] = useState('')
  const [editPassword, setEditPassword] = useState('')
  const [editGroups, setEditGroups] = useState<number[]>([])
  const { data: options } = useQuery({ queryKey: ['my-suboperator-options'], queryFn: () => fetcher<Options>('/api/my-suboperators/options') })
  const { data = [], isLoading, isError, isFetching, refetch } = useQuery({ queryKey: ['my-suboperators'], queryFn: () => fetcher<Suboperator[]>('/api/my-suboperators') })
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['my-suboperators'] })
  const createMutation = useMutation({
    mutationFn: () => fetcher('/api/my-suboperators', { method: 'POST', body: { username: form.username, password: form.password, role_id: options!.role_id, validity_days: Number(form.validity_days || 0), data_limit: form.data_limit_gb ? gbToBytes(Number(form.data_limit_gb)) : null, allowed_group_ids: form.group_ids, my_hosts_enabled: form.my_hosts_enabled } }),
    onSuccess: async () => { setCreateOpen(false); setForm(emptyForm); await refresh(); toast.success(t('admins.suboperatorCreated', { defaultValue: 'Sub-operator created.' })) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const updateMutation = useMutation({
    mutationFn: () => fetcher(`/api/my-suboperators/${editItem!.id}`, { method: 'PUT', body: { data_limit: editQuota ? gbToBytes(Number(editQuota)) : 0, validity_days: Number(editDays || 0), password: editPassword || null, allowed_group_ids: editGroups } }),
    onSuccess: async () => { setEditItem(null); await refresh(); toast.success(t('saveSuccess', { defaultValue: 'Saved successfully.' })) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: 'active' | 'disabled' }) => fetcher(`/api/my-suboperators/${id}`, { method: 'PUT', body: { status } }),
    onSuccess: refresh,
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const deleteMutation = useMutation({
    mutationFn: (id: number) => fetcher(`/api/my-suboperators/${id}`, { method: 'DELETE' }),
    onSuccess: async () => { await refresh(); toast.success(t('deleteSuccess', { defaultValue: 'Deleted successfully.' })) },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('error')),
  })
  const groupOptions = options?.groups ?? []
  const summary = useMemo(() => ({ active: data.filter(x => x.status === 'active').length, users: data.length }), [data])

  return <div className="w-full space-y-5 p-4 pb-8">
    <div className="flex flex-wrap items-start justify-between gap-3"><div className="space-y-1"><h1 className="flex items-center gap-2 text-2xl font-semibold"><Users className="h-6 w-6 text-primary" />{t('admins.mySuboperators', { defaultValue: 'My Sub-operators' })}</h1><p className="text-sm text-muted-foreground">{t('admins.suboperatorsPageDescription', { defaultValue: 'Manage only the Operator accounts created by your admin account. They inherit your group boundaries and cannot create further sub-operators.' })}</p></div><div className="flex gap-2"><Button variant="outline" onClick={() => refetch()} disabled={isFetching}><RefreshCw className={`mr-2 h-4 w-4 ${isFetching ? 'animate-spin' : ''}`} />{t('refresh')}</Button>{!isOwner ? <Button onClick={() => { setForm({ ...emptyForm, group_ids: groupOptions.map(group => group.id) }); setCreateOpen(true) }} disabled={!options}><Plus className="mr-2 h-4 w-4" />{t('admins.createSuboperator', { defaultValue: 'Create Operator' })}</Button> : null}</div></div>
    <div className="grid gap-3 sm:grid-cols-2"><Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">{t('admins.suboperatorCount', { defaultValue: 'Sub-operators' })}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{summary.users}</p></CardContent></Card><Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">{t('admins.activeSuboperators', { defaultValue: 'Active operators' })}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{summary.active}</p></CardContent></Card></div>
    {isLoading ? <div className="grid gap-3 md:grid-cols-2">{[1,2].map(n => <Skeleton key={n} className="h-40 rounded-xl" />)}</div> : null}
    {isError ? <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('pasarguardPro.loadError', { defaultValue: 'Could not load sub-operators.' })}</CardContent></Card> : null}
    {!isLoading && !isError && data.length === 0 ? <Card><CardContent className="p-10 text-center"><Users className="mx-auto mb-3 h-8 w-8 text-muted-foreground" /><p className="font-medium">{t('admins.noSuboperators', { defaultValue: 'You have not created any sub-operators yet.' })}</p></CardContent></Card> : null}
    <div className="grid gap-3 md:grid-cols-2">{data.map(item => <Card key={item.id}><CardHeader className="pb-3"><div className="flex items-center justify-between gap-2"><CardTitle className="text-base">{item.username}</CardTitle><Badge variant={item.parent_blocked ? 'destructive' : item.status === 'active' ? 'default' : 'secondary'}>{item.parent_blocked ? t('admins.parentBlocked', { defaultValue: 'Blocked by parent' }) : t(`status.${item.status}`, { defaultValue: item.status })}</Badge></div><CardDescription>{t('admins.role', { defaultValue: 'Role' })}: Operator · ID #{item.id}{item.created_by_username ? ` · ${t('admins.createdBy', { defaultValue: 'Created by' })}: ${item.created_by_username}` : ''}</CardDescription></CardHeader><CardContent className="space-y-3"><div className="grid grid-cols-2 gap-3 text-sm"><div><p className="text-xs text-muted-foreground">{t('admins.trafficQuota', { defaultValue: 'Traffic quota' })}</p><p className="font-medium">{item.data_limit ? `${formatBytes(item.used_traffic || 0)} / ${formatBytes(item.data_limit)}` : t('unlimited', { defaultValue: 'Unlimited' })}</p></div><div><p className="text-xs text-muted-foreground">{t('admins.expiry', { defaultValue: 'Expiry' })}</p><p className="font-medium">{item.expires_at ? new Date(item.expires_at).toLocaleDateString() : t('unlimited', { defaultValue: 'Unlimited' })}</p></div></div><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" onClick={() => { setEditItem(item); setEditQuota(item.data_limit ? String((item.data_limit / 1024 ** 3).toFixed(2)) : ''); setEditDays(String(item.validity_days || 0)); setEditPassword(''); setEditGroups(item.allowed_group_ids || []) }}><CalendarClock className="mr-1.5 h-4 w-4" />{t('edit')}</Button><Button size="sm" variant="outline" onClick={() => statusMutation.mutate({ id: item.id, status: item.status === 'active' ? 'disabled' : 'active' })}>{item.status === 'active' ? t('disable') : t('enable')}</Button><Button size="sm" variant="ghost" className="text-destructive" onClick={async () => { if (await askConfirm(t('confirmDelete', { defaultValue: 'Delete this operator?' }))) deleteMutation.mutate(item.id) }}><Trash2 className="mr-1.5 h-4 w-4" />{t('delete')}</Button></div></CardContent></Card>)}</div>

    <Dialog open={createOpen} onOpenChange={setCreateOpen}><DialogContent className="max-h-[90dvh] overflow-y-auto"><DialogHeader><DialogTitle>{t('admins.createSuboperator', { defaultValue: 'Create Operator' })}</DialogTitle><DialogDescription>{t('admins.suboperatorCreateDescription', { defaultValue: 'The Operator role is fixed. Groups cannot exceed your own access.' })}</DialogDescription></DialogHeader><div className="grid gap-3"><div className="grid gap-1.5"><Label>{t('username')}</Label><Input value={form.username} onChange={e => setForm(v => ({ ...v, username: e.target.value }))} /></div><div className="grid gap-1.5"><Label>{t('password')}</Label><Input type="password" value={form.password} onChange={e => setForm(v => ({ ...v, password: e.target.value }))} /></div><div className="grid gap-1.5"><Label>{t('admins.trafficQuota', { defaultValue: 'Traffic quota (GB)' })}</Label><Input type="number" min="0" value={form.data_limit_gb} onChange={e => setForm(v => ({ ...v, data_limit_gb: e.target.value }))} /></div><div className="grid gap-1.5"><Label>{t('admins.validityDays', { defaultValue: 'Account duration (days; 0 = unlimited)' })}</Label><Input type="number" min="0" max="999" value={form.validity_days} onChange={e => setForm(v => ({ ...v, validity_days: e.target.value }))} /></div><div className="space-y-2"><Label>{t('admins.allowedGroups', { defaultValue: 'Allowed groups' })}</Label>{groupOptions.map(group => <label key={group.id} className="flex items-center gap-2 rounded-md border p-2 text-sm"><Checkbox checked={form.group_ids.includes(group.id)} onCheckedChange={checked => setForm(v => ({ ...v, group_ids: checked ? [...v.group_ids, group.id] : v.group_ids.filter(id => id !== group.id) }))} /><span>{group.name}</span></label>)}</div><label className="flex items-center gap-2 rounded-md border p-3 text-sm"><Checkbox checked={form.my_hosts_enabled && options?.my_hosts_enabled !== false} disabled={options?.my_hosts_enabled === false} onCheckedChange={checked => setForm(v => ({ ...v, my_hosts_enabled: checked === true }))} /><span>{t('admins.myHostsEnabled', { defaultValue: 'Activate My Hosts' })}</span></label></div><DialogFooter><Button variant="outline" onClick={() => setCreateOpen(false)}>{t('cancel')}</Button><Button disabled={!form.username.trim() || !form.password || createMutation.isPending} onClick={() => createMutation.mutate()}>{createMutation.isPending ? t('loading') : t('create')}</Button></DialogFooter></DialogContent></Dialog>
    <Dialog open={Boolean(editItem)} onOpenChange={open => !open && setEditItem(null)}><DialogContent><DialogHeader><DialogTitle>{t('admins.editSuboperator', { defaultValue: 'Edit Operator limits' })}</DialogTitle></DialogHeader><div className="grid gap-3"><div className="grid gap-1.5"><Label>{t('password', { defaultValue: 'New password (leave empty to keep current)' })}</Label><Input type="password" value={editPassword} onChange={e => setEditPassword(e.target.value)} /></div><div className="grid gap-1.5"><Label>{t('admins.trafficQuota', { defaultValue: 'Traffic quota (GB; 0 = unlimited)' })}</Label><Input type="number" min="0" value={editQuota} onChange={e => setEditQuota(e.target.value)} /></div><div className="grid gap-1.5"><Label>{t('admins.validityDays', { defaultValue: 'Account duration (days; 0 = unlimited)' })}</Label><Input type="number" min="0" max="999" value={editDays} onChange={e => setEditDays(e.target.value)} /></div><div className="space-y-2"><Label>{t('admins.allowedGroups', { defaultValue: 'Allowed groups' })}</Label>{groupOptions.map(group => <label key={group.id} className="flex items-center gap-2 rounded-md border p-2 text-sm"><Checkbox checked={editGroups.includes(group.id)} onCheckedChange={checked => setEditGroups(current => checked ? [...current, group.id] : current.filter(id => id !== group.id))} /><span>{group.name}</span></label>)}</div></div><DialogFooter><Button variant="outline" onClick={() => setEditItem(null)}>{t('cancel')}</Button><Button disabled={updateMutation.isPending} onClick={() => updateMutation.mutate()}>{t('save')}</Button></DialogFooter></DialogContent></Dialog>
  </div>
}
