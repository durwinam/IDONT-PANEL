import PageHeader from '@/components/layout/page-header'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { fetcher } from '@/service/http'
import { formatErrorDetail } from '@/utils/error-utils'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { DndContext, PointerSensor, closestCenter, useSensor, useSensors, type DragEndEvent } from '@dnd-kit/core'
import { SortableContext, arrayMove, rectSortingStrategy, useSortable } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import { Grip, RotateCcw, Save, Search } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { VariablesPopover } from '@/components/ui/variables-popover'

type HostPreference = { host_id: number; original_remark: string; remark: string; original_priority: number; priority: number; inbound_tag?: string | null; enabled: boolean; assigned: boolean }
type HostPreferencePayload = { items: { host_id: number; remark: string | null; priority: number; enabled: boolean }[] }

function HostCard({ host, onRemark, onEnabled, dragDisabled }: { host: HostPreference; onRemark: (value: string) => void; onEnabled: (value: boolean) => void; dragDisabled?: boolean }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: host.host_id, disabled: dragDisabled })
  const customized = host.remark !== host.original_remark
  return (
    <div ref={setNodeRef} style={{ transform: CSS.Transform.toString(transform), transition }} className={`min-w-0 rounded-xl border bg-card p-3 shadow-sm ${isDragging ? 'z-10 opacity-70' : ''} ${!host.enabled ? 'opacity-70' : ''}`}>
      <div className="flex items-center gap-2">
        <VariablesPopover includeProtocolTransport /><Input aria-label="Host display name" value={host.remark} maxLength={256} disabled={!host.enabled} onChange={event => onRemark(event.target.value)} />
        {customized && <Button type="button" size="icon" variant="ghost" title="Restore original name" aria-label="Restore original name" onClick={() => onRemark(host.original_remark)}><RotateCcw className="h-4 w-4" /></Button>}
      </div>
      {customized && <p className="mt-1 truncate text-xs text-muted-foreground">Original: {host.original_remark}</p>}
      <div className="mt-3 flex items-center justify-between border-t pt-2">
        <Button type="button" size="icon" variant="outline" className="h-8 w-8 touch-none" aria-label="Drag to reorder" title="Drag to reorder" disabled={dragDisabled || !host.enabled} {...attributes} {...listeners}><Grip className="h-4 w-4" /></Button>
        <Switch checked={host.enabled} onCheckedChange={onEnabled} aria-label="Show this host in my users subscriptions" />
      </div>
    </div>
  )
}

export default function HostPreferencesPage() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const [hosts, setHosts] = useState<HostPreference[]>([])
  const [search, setSearch] = useState('')
  const { data, isLoading, isError } = useQuery({
    queryKey: ['personal-host-preferences'],
    queryFn: () => fetcher<HostPreference[]>('/api/host/personal/preferences'),
  })
  useEffect(() => { if (data) setHosts([...data].sort((a, b) => a.priority - b.priority || a.host_id - b.host_id)) }, [data])
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }))
  const filtered = useMemo(() => {
    const term = search.trim().toLocaleLowerCase()
    return term ? hosts.filter(host => `${host.remark} ${host.original_remark} ${host.inbound_tag || ''}`.toLocaleLowerCase().includes(term)) : hosts
  }, [hosts, search])
  const saveMutation = useMutation({
    mutationFn: (payload: HostPreferencePayload) => fetcher<HostPreference[]>('/api/host/personal/preferences', { method: 'PUT', body: payload }),
    onSuccess: result => {
      setHosts([...result].sort((a, b) => a.priority - b.priority || a.host_id - b.host_id))
      queryClient.invalidateQueries({ queryKey: ['personal-host-preferences'] })
      toast.success(t('personalHosts.saved', { defaultValue: 'Host preferences saved' }))
    },
    onError: (error: any) => toast.error(formatErrorDetail(error?.data?.detail) || error?.message || t('personalHosts.saveError', { defaultValue: 'Could not save host preferences' })),
  })
  const onDragEnd = (event: DragEndEvent) => {
    if (!event.over || event.active.id === event.over.id) return
    const oldIndex = hosts.findIndex(host => host.host_id === Number(event.active.id))
    const newIndex = hosts.findIndex(host => host.host_id === Number(event.over?.id))
    if (oldIndex < 0 || newIndex < 0) return
    setHosts(arrayMove(hosts, oldIndex, newIndex).map((host, index) => ({ ...host, priority: index })))
  }
  const updateHost = (hostId: number, patch: Partial<HostPreference>) => setHosts(current => current.map(host => host.host_id === hostId ? { ...host, ...patch } : host))
  const save = () => {
    if (hosts.some(host => !host.remark.trim())) {
      toast.error(t('personalHosts.nameRequired', { defaultValue: 'Host names cannot be empty' }))
      return
    }
    saveMutation.mutate({ items: hosts.map(host => ({ host_id: host.host_id, remark: host.remark.trim() === host.original_remark ? null : host.remark.trim(), priority: host.priority, enabled: host.enabled })) })
  }
  const reset = () => setHosts(current => [...current].map(host => ({ ...host, remark: host.original_remark, priority: host.original_priority, enabled: true })).sort((a, b) => a.original_priority - b.original_priority || a.host_id - b.host_id).map((host, index) => ({ ...host, priority: index })))

  return (
    <div className="w-full space-y-4 p-4 pb-8">
      <PageHeader title="personalHosts.title" description="personalHosts.description" />
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-muted-foreground">{t('personalHosts.note', { defaultValue: 'Names, order, and enabled hosts affect only subscriptions for users managed by your account.' })}</p>
        <div className="flex shrink-0 gap-2">
          <div className="relative min-w-0 flex-1 sm:w-64 sm:flex-none"><Search className="absolute start-3 top-2.5 h-4 w-4 text-muted-foreground" /><Input className="ps-9" value={search} onChange={event => setSearch(event.target.value)} placeholder={t('personalHosts.search', { defaultValue: 'Search hosts' })} /></div>
          <Button type="button" variant="outline" onClick={reset}><RotateCcw className="me-2 h-4 w-4" />{t('personalHosts.reset', { defaultValue: 'Reset' })}</Button>
        </div>
      </div>
      {isLoading ? <p className="py-8 text-center text-muted-foreground">{t('loading', { defaultValue: 'Loading...' })}</p> : isError ? <p className="py-8 text-center text-destructive">{t('personalHosts.loadError', { defaultValue: 'Could not load assigned hosts. Check your permissions and try again.' })}</p> : !filtered.length ? <p className="py-8 text-center text-muted-foreground">{t('personalHosts.empty', { defaultValue: 'No assigned hosts found.' })}</p> : (
        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
          <SortableContext items={filtered.map(host => host.host_id)} strategy={rectSortingStrategy}>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 2xl:grid-cols-3">
              {filtered.map(host => <HostCard key={host.host_id} host={host} onRemark={remark => updateHost(host.host_id, { remark })} onEnabled={enabled => updateHost(host.host_id, { enabled })} dragDisabled={!host.enabled || Boolean(search)} />)}
            </div>
          </SortableContext>
        </DndContext>
      )}
      <div className="flex justify-end"><Button onClick={save} disabled={isLoading || saveMutation.isPending || hosts.some(host => !host.remark.trim())}><Save className="me-2 h-4 w-4" />{saveMutation.isPending ? t('personalHosts.saving', { defaultValue: 'Saving...' }) : t('personalHosts.save', { defaultValue: 'Save changes' })}</Button></div>
    </div>
  )
}
