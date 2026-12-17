import { useEffect, useMemo, useState } from 'react'
import { ArrowDown, ArrowUp, SlidersHorizontal, RotateCcw, Save } from 'lucide-react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import { VariablesPopover } from '@/components/ui/variables-popover'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { $fetch } from '@/service/http'
import { useAdmin } from '@/hooks/use-admin'
import { formatErrorDetail } from '@/utils/error-utils'
import { useGetAdminsSimple } from '@/service/api'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'

type PersonalHost = {
  host_id: number
  original_remark: string
  remark: string
  original_priority: number
  priority: number
  inbound_tag?: string | null
  enabled: boolean
  assigned: boolean
}

type DraftHost = PersonalHost & { draftRemark: string; draftPriority: string; draftEnabled: boolean; draftAssigned: boolean }


export default function PersonalHostsDialog({ open: controlledOpen, onOpenChange }: { open?: boolean; onOpenChange?: (open: boolean) => void } = {}) {
  const { t } = useTranslation()
  const { admin } = useAdmin()
  const isOwner = admin?.role?.is_owner === true
  const [internalOpen, setInternalOpen] = useState(false)
  const open = controlledOpen ?? internalOpen
  const setOpen = onOpenChange ?? setInternalOpen
  const [selectedAdminId, setSelectedAdminId] = useState<number>(admin?.id ?? 0)
  const { data: adminsData } = useGetAdminsSimple({ all: true }, { query: { enabled: open && isOwner } })
  const queryKey = ['personal-host-preferences', isOwner ? selectedAdminId : 'self']
  const [drafts, setDrafts] = useState<DraftHost[]>([])
  const [saving, setSaving] = useState(false)
  const queryClient = useQueryClient()
  useEffect(() => {
    if (admin?.id && !selectedAdminId) setSelectedAdminId(admin.id)
  }, [admin?.id, selectedAdminId])

  useEffect(() => {
    if (!isOwner || !adminsData?.admins?.length) return
    if (!adminsData.admins.some(item => item.id === selectedAdminId)) {
      setSelectedAdminId(adminsData.admins[0].id)
    }
  }, [isOwner, adminsData, selectedAdminId])

  const preferencesUrl = isOwner
    ? `/api/host/admins/${selectedAdminId}/preferences`
    : '/api/host/personal/preferences'
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey,
    queryFn: () => $fetch<PersonalHost[]>(preferencesUrl),
    enabled: open && (!isOwner || selectedAdminId > 0),
  })

  useEffect(() => {
    if (data) {
      setDrafts(
        [...data]
          .sort((a, b) => a.priority - b.priority || a.host_id - b.host_id)
          .map(host => ({ ...host, draftRemark: host.remark, draftPriority: String(host.priority), draftEnabled: host.enabled, draftAssigned: host.assigned })),
      )
    }
  }, [data])

  const dirty = useMemo(
    () => drafts.some(host => host.draftRemark !== host.remark || Number(host.draftPriority) !== host.priority || host.draftEnabled !== host.enabled || host.draftAssigned !== host.assigned),
    [drafts],
  )

  const updateDraft = (hostId: number, patch: Partial<Pick<DraftHost, 'draftRemark' | 'draftPriority' | 'draftEnabled' | 'draftAssigned'>>) => {
    setDrafts(current => current.map(host => (host.host_id === hostId ? { ...host, ...patch } : host)))
  }

  const move = (index: number, direction: -1 | 1) => {
    setDrafts(current => {
      const next = [...current]
      const target = index + direction
      if (target < 0 || target >= next.length) return current
      const [item] = next.splice(index, 1)
      next.splice(target, 0, item)
      return next.map((host, order) => ({ ...host, draftPriority: String(order) }))
    })
  }

  const reset = () => {
    setDrafts(current =>
      current.map(host => ({
        ...host,
        draftRemark: host.original_remark,
        draftPriority: String(host.original_priority),
        draftEnabled: host.enabled,
        draftAssigned: host.assigned,
      })),
    )
  }

  const save = async () => {
    if (drafts.some(host => !/^\d+$/.test(host.draftPriority.trim()) || Number(host.draftPriority) > 100000)) {
      toast.error(t('personalHosts.invalidOrder'))
      return
    }
    if (drafts.some(host => !host.draftRemark.trim())) {
      toast.error(t('personalHosts.invalidName'))
      return
    }
    setSaving(true)
    try {
      const items = drafts.map(host => {
        const remark = host.draftRemark.trim()
        const priority = Number(host.draftPriority)
        return {
          host_id: host.host_id,
          remark: remark && remark !== host.original_remark ? remark : null,
          priority: Number.isInteger(priority) && priority >= 0 && priority !== host.original_priority ? priority : null,
          enabled: host.draftEnabled,
          assigned: host.draftAssigned,
        }
      })
      await $fetch<PersonalHost[]>(preferencesUrl, { method: 'PUT', body: { items } })
      await queryClient.invalidateQueries({ queryKey })
      await queryClient.invalidateQueries({ queryKey: ['subscription'] })
      toast.success(t('personalHosts.saved'))
      setOpen(false)
    } catch (error: any) {
      toast.error(formatErrorDetail(error?.data?.detail) || error?.message || t('personalHosts.saveError'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <Button variant={isOwner ? 'default' : 'outline'} size="sm" onClick={() => setOpen(true)} className="gap-2">
        <SlidersHorizontal className="h-4 w-4" />
        {t('personalHosts.button')}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[88vh] max-w-2xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{t('personalHosts.title')}</DialogTitle>
            <DialogDescription>
              {isOwner ? t('personalHosts.ownerAccessDescription', { defaultValue: 'Choose which MYhost entries this admin can access. Disabled hosts are excluded from subscriptions for this admin’s users.' }) : t('personalHosts.description', { defaultValue: 'Customize how assigned hosts appear in your users’ subscriptions.' })}
            </DialogDescription>
          </DialogHeader>

          {isOwner && (
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">{t('personalHosts.targetAdmin', { defaultValue: 'Target admin' })}</label>
              <Select value={selectedAdminId ? String(selectedAdminId) : undefined} onValueChange={value => setSelectedAdminId(Number(value))}>
                <SelectTrigger><SelectValue placeholder={t('personalHosts.selectAdmin', { defaultValue: 'Select an admin' })} /></SelectTrigger>
                <SelectContent>
                  {(adminsData?.admins ?? []).map(item => <SelectItem key={item.id} value={String(item.id)}>{item.username}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          )}

          {isLoading ? (
            <div className="py-10 text-center text-sm text-muted-foreground">{t('personalHosts.loading')}</div>
          ) : isError ? (
            <div className="flex flex-col items-center gap-3 py-8 text-sm text-muted-foreground">
              {t('personalHosts.loadError')}
              <Button variant="outline" size="sm" onClick={() => refetch()}>{t('personalHosts.retry')}</Button>
            </div>
          ) : drafts.length === 0 ? (
            <div className="py-10 text-center text-sm text-muted-foreground">{t('personalHosts.empty')}</div>
          ) : (
            <div className="space-y-2">
              {drafts.map((host, index) => (
                <div key={host.host_id} className="grid grid-cols-1 items-center gap-3 rounded-xl border p-3 sm:grid-cols-[minmax(0,1fr)_88px_72px]">
                  <div className="min-w-0 space-y-1">
                    <label className="flex items-center gap-1.5 text-xs text-muted-foreground">{t('personalHosts.displayName')}<VariablesPopover includeProtocolTransport /></label>
                    <Input
                      value={host.draftRemark}
                      maxLength={256}
                      onChange={event => updateDraft(host.host_id, { draftRemark: event.target.value })}
                      aria-label={t("personalHosts.displayNameFor", { name: host.original_remark })}
                    />
                    <p className="truncate text-[11px] text-muted-foreground">{t('personalHosts.original')}: {host.original_remark}</p>
                    {isOwner ? (
                      <label className="flex items-center gap-2 pt-1 text-xs text-muted-foreground">
                        <Switch checked={host.draftAssigned} onCheckedChange={checked => updateDraft(host.host_id, { draftAssigned: checked })} />
                        {t('personalHosts.ownerAccessTitle', { defaultValue: 'Allow this admin to use this MYhost' })}
                      </label>
                    ) : null}
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs text-muted-foreground">{t('personalHosts.order')}</label>
                    <Input
                      type="number"
                      min={0}
                      max={100000}
                      step={1}
                      value={host.draftPriority}
                      onChange={event => updateDraft(host.host_id, { draftPriority: event.target.value })}
                      aria-label={t("personalHosts.orderFor", { name: host.original_remark })}
                    />
                  </div>
                  <div className="flex justify-end gap-1">
                    <Button type="button" size="icon" variant="outline" disabled={index === 0} onClick={() => move(index, -1)} aria-label={t("personalHosts.moveUp")}>
                      <ArrowUp className="h-4 w-4" />
                    </Button>
                    <Button type="button" size="icon" variant="outline" disabled={index === drafts.length - 1} onClick={() => move(index, 1)} aria-label={t("personalHosts.moveDown")}>
                      <ArrowDown className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}

          <DialogFooter className="flex-row items-center justify-between sm:justify-between">
            <Button type="button" variant="ghost" onClick={reset} disabled={!drafts.length || saving}>
              <RotateCcw className="mr-2 h-4 w-4" /> {t('personalHosts.reset')}
            </Button>
            <div className="flex gap-2">
              <Button type="button" variant="outline" onClick={() => setOpen(false)} disabled={saving}>{t('personalHosts.cancel')}</Button>
              <Button type="button" onClick={save} disabled={!dirty || saving || isLoading} isLoading={saving}>
                <Save className="mr-2 h-4 w-4" /> {t('personalHosts.save')}
              </Button>
            </div>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
