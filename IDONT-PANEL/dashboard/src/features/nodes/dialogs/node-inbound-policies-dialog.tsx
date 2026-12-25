import { useEffect, useMemo, useState } from 'react'
import { RotateCcw, Save, ShieldCheck } from 'lucide-react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { $fetch } from '@/service/http'

type InboundPolicy = {
  inbound_tag: string
  enabled: boolean
  quota_bytes: number | null
  usage_coefficient: number
  usage_coefficient_override: boolean
  used_bytes: number
  quota_reached: boolean
  sync_pending: boolean
}
type DraftPolicy = InboundPolicy & { quotaGb: string; coefficient: string; coefficientOverride: boolean; resetUsage: boolean }

const GIB = 1024 ** 3
const formatBytes = (bytes: number) => {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  return `${value.toFixed(unit === 0 ? 0 : 2)} ${units[unit]}`
}

export default function NodeInboundPoliciesDialog({
  nodeId,
  nodeName,
  open,
  onOpenChange,
}: {
  nodeId: number
  nodeName: string
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const [drafts, setDrafts] = useState<DraftPolicy[]>([])
  const [saving, setSaving] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const queryKey = [`/api/node/${nodeId}/inbounds/policies`]
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey,
    queryFn: () => $fetch<InboundPolicy[]>(`/api/node/${nodeId}/inbounds/policies`),
    enabled: open,
  })

  useEffect(() => {
    if (data) {
      setDrafts(data.map(item => ({
        ...item,
        quotaGb: item.quota_bytes == null ? '' : String(Number((item.quota_bytes / GIB).toFixed(3))),
        coefficient: String(item.usage_coefficient ?? 1),
        coefficientOverride: Boolean(item.usage_coefficient_override),
        resetUsage: false,
      })))
    }
  }, [data])

  const dirty = useMemo(() => drafts.some(item => {
    const quota = item.quotaGb.trim() === '' ? null : Number(item.quotaGb)
    const originalQuota = item.quota_bytes == null ? null : item.quota_bytes / GIB
    return item.enabled !== (data?.find(row => row.inbound_tag === item.inbound_tag)?.enabled ?? true)
      || (quota == null ? originalQuota != null : !Number.isFinite(quota) || Math.abs(quota - (originalQuota ?? -1)) > 0.0005)
      || item.coefficient.trim() === ''
      || !Number.isFinite(Number(item.coefficient))
      || Math.abs(Number(item.coefficient) - (data?.find(row => row.inbound_tag === item.inbound_tag)?.usage_coefficient ?? 1)) > 0.000001
      || item.coefficientOverride !== (data?.find(row => row.inbound_tag === item.inbound_tag)?.usage_coefficient_override ?? false)
      || item.resetUsage
  }), [drafts, data])

  const update = (tag: string, patch: Partial<Pick<DraftPolicy, 'enabled' | 'quotaGb' | 'coefficient' | 'coefficientOverride' | 'resetUsage'>>) => {
    setDrafts(current => current.map(item => item.inbound_tag === tag ? { ...item, ...patch } : item))
  }

  const save = () => {
    for (const item of drafts) {
      if (item.quotaGb.trim() !== '' && (!Number.isFinite(Number(item.quotaGb)) || Number(item.quotaGb) <= 0 || Number(item.quotaGb) > 8_589_934_591)) {
        toast.error(t('nodeInboundPolicies.invalidQuota'))
        return
      }
      if (item.coefficient.trim() === '' || !Number.isFinite(Number(item.coefficient)) || Number(item.coefficient) < 0 || Number(item.coefficient) > 1000) {
        toast.error('Usage coefficient must be between 0 and 1000')
        return
      }
    }
    setConfirmOpen(true)
  }

  const applySave = async () => {
    setConfirmOpen(false)
    setSaving(true)
    try {
      const items = drafts.map(item => ({
        inbound_tag: item.inbound_tag,
        enabled: item.enabled,
        quota_bytes: item.quotaGb.trim() === '' ? null : Math.round(Number(item.quotaGb) * GIB),
        usage_coefficient: Number(item.coefficient),
        usage_coefficient_override: item.coefficientOverride,
        reset_usage: item.resetUsage,
      }))
      await $fetch<InboundPolicy[]>(`/api/node/${nodeId}/inbounds/policies`, { method: 'PUT', body: { items } })
      await queryClient.invalidateQueries({ queryKey })
      await queryClient.invalidateQueries({ queryKey: ['/api/nodes'] })
      toast.success(t('nodeInboundPolicies.saved'))
      onOpenChange(false)
    } catch (error: any) {
      toast.error(error?.data?.detail?.message || error?.data?.detail || error?.message || t('nodeInboundPolicies.saveError'))
      await refetch()
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-3xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><ShieldCheck className="h-5 w-5" />{t('nodeInboundPolicies.title')}</DialogTitle>
          <DialogDescription>
            {t('nodeInboundPolicies.description', { name: nodeName })}
          </DialogDescription>
        </DialogHeader>

        <Alert>
          <AlertDescription>{t('nodeInboundPolicies.quotaRebaseNotice', { defaultValue: 'Inbound caps count real Upload + Download bytes. If this policy accumulated usage before this update, reset its usage once to establish a clean real-byte baseline; older totals may have included the previous billing coefficient.' })}</AlertDescription>
        </Alert>

        {isLoading ? (
          <div className="py-10 text-center text-sm text-muted-foreground">{t('nodeInboundPolicies.loading')}</div>
        ) : isError ? (
          <div className="flex flex-col items-center gap-3 py-8 text-sm text-muted-foreground">
            {t('nodeInboundPolicies.loadError')}
            <Button variant="outline" size="sm" onClick={() => refetch()}>{t('nodeInboundPolicies.retry')}</Button>
          </div>
        ) : drafts.length === 0 ? (
          <div className="py-10 text-center text-sm text-muted-foreground">{t('nodeInboundPolicies.empty')}</div>
        ) : (
          <div className="space-y-3">
            {drafts.map(item => (
              <div key={item.inbound_tag} className="pg-inbound-policy-card rounded-xl border p-3 sm:p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="truncate font-medium">{item.inbound_tag}</div>
                    {(() => {
                      const usedBytes = Math.max(0, item.resetUsage ? 0 : item.used_bytes || 0)
                      const unlimited = item.quota_bytes == null || item.quota_bytes <= 0
                      const quotaBytes = unlimited ? 0 : item.quota_bytes as number
                      const percent = unlimited ? 100 : Math.min(100, (usedBytes / quotaBytes) * 100)
                      const remainingBytes = unlimited ? null : Math.max(0, quotaBytes - usedBytes)
                      const reached = !unlimited && usedBytes >= quotaBytes
                      return (
                        <div className="mt-2.5 grid w-full max-w-2xl grid-cols-1 gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(180px,0.85fr)] sm:items-center sm:gap-4">
                          <div className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-xs">
                            <span className="text-muted-foreground">{t('nodeInboundPolicies.usageTotal')}</span>
                            <span className="font-semibold tabular-nums text-foreground">
                              {formatBytes(usedBytes)} <span className="font-normal text-muted-foreground">—</span> {unlimited ? t('nodeInboundPolicies.unlimited') : formatBytes(quotaBytes)}
                            </span>
                          </div>
                          <div className="min-w-0">
                            <div
                              className={`pg-inbound-meter ${unlimited ? 'pg-inbound-meter--unlimited' : reached ? 'pg-inbound-meter--reached' : 'pg-inbound-meter--limited'}`}
                              role="progressbar"
                              aria-label={`${item.inbound_tag} ${t('nodeInboundPolicies.usageTotal')}`}
                              aria-valuemin={0}
                              aria-valuemax={100}
                              aria-valuenow={unlimited ? undefined : Math.round(percent)}
                              aria-valuetext={unlimited ? t('nodeInboundPolicies.unlimited') : `${percent.toFixed(1)}%`}
                            >
                              <div className="pg-inbound-meter__fill" style={{ width: `${percent}%` }} />
                            </div>
                            <div className="mt-1.5 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11px]">
                              <span className={`font-medium ${unlimited ? 'text-emerald-500' : reached ? 'text-destructive' : 'text-muted-foreground'}`}>
                                {unlimited ? t('nodeInboundPolicies.unlimited') : reached ? t('nodeInboundPolicies.quotaReached') : `${t('nodeInboundPolicies.remaining')}: ${formatBytes(remainingBytes || 0)}`}
                              </span>
                              {!unlimited && <span className="tabular-nums text-muted-foreground">{percent.toFixed(1)}% {t('nodeInboundPolicies.used')}</span>}
                            </div>
                          </div>
                        </div>
                      )
                    })()}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`text-xs ${item.enabled && !item.quota_reached ? 'text-emerald-600' : 'text-destructive'}`}>
                      {item.enabled && !item.quota_reached ? t('nodeInboundPolicies.enabled') : t('nodeInboundPolicies.disabled')}
                    </span>
                    <Switch checked={item.enabled} onCheckedChange={checked => update(item.inbound_tag, { enabled: checked })} />
                  </div>
                </div>
                <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,0.7fr)_auto] sm:items-end">
                  <div className="space-y-1">
                    <label className="text-xs font-medium text-foreground">{t('nodeInboundPolicies.quotaGb')} · {t('nodeInboundPolicies.realBytesHelp', { defaultValue: 'Maximum real traffic (Upload + Download)' })}</label>
                    <Input
                      type="number"
                      min={0.001}
                      max={8589934591}
                      step="0.1"
                      value={item.quotaGb}
                      placeholder={t('nodeInboundPolicies.unlimited')}
                      onChange={event => update(item.inbound_tag, { quotaGb: event.target.value })}
                    />
                  </div>
                  <div className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <label className="text-xs font-medium text-foreground">{t('nodeInboundPolicies.usageCoefficient', { defaultValue: 'Inbound billing coefficient' })}</label>
                      <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
                        {t('nodeInboundPolicies.overrideNodeCoefficient', { defaultValue: 'Override Node factor' })}
                        <Switch checked={item.coefficientOverride} onCheckedChange={checked => update(item.inbound_tag, { coefficientOverride: checked })} />
                      </label>
                    </div>
                    <Input
                      type="number"
                      min={0}
                      max={1000}
                      step="0.1"
                      value={item.coefficient}
                      disabled={!item.coefficientOverride}
                      onChange={event => update(item.inbound_tag, { coefficient: event.target.value })}
                    />
                    <p className="text-[11px] text-muted-foreground">{item.coefficientOverride
                      ? t('nodeInboundPolicies.coefficientOverrideHelp', { defaultValue: 'This Inbound uses its own factor instead of the Node factor.' })
                      : t('nodeInboundPolicies.coefficientInheritHelp', { defaultValue: 'Uses the Node factor until an Inbound override is enabled.' })}</p>
                    <p className="text-[11px] text-muted-foreground">{t('nodeInboundPolicies.coefficientHelp', { defaultValue: '1 = actual user usage · 2 = bill twice the user usage. This does not change the Inbound real-byte cap.' })}</p>
                    <div className="pg-inbound-coefficient-preview rounded-lg border px-3 py-2.5 text-xs leading-relaxed" aria-live="polite">
                      {item.coefficientOverride ? (
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-muted-foreground">{t('nodeInboundPolicies.coefficientPreview', { factor: Number(item.coefficient || 0).toLocaleString(undefined, { maximumFractionDigits: 3 }), defaultValue: 'Charged traffic = real traffic × factor' })}</span>
                          <span className="shrink-0 rounded-md bg-primary/10 px-2 py-1 font-semibold tabular-nums text-primary">
                            {formatBytes(3 * GIB)} × {Number(item.coefficient || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })} = {formatBytes(3 * GIB * Math.max(0, Number(item.coefficient || 0)))}
                          </span>
                        </div>
                      ) : (
                        <span className="text-muted-foreground">{t('nodeInboundPolicies.coefficientInheritHelp', { defaultValue: 'Uses the Node factor until an Inbound override is enabled.' })}</span>
                      )}
                    </div>
                  </div>
                  <Button type="button" size="sm" variant="outline" onClick={() => update(item.inbound_tag, { resetUsage: !item.resetUsage })}>
                    <RotateCcw className="mr-2 h-4 w-4" />
                    {item.resetUsage ? t('nodeInboundPolicies.undoReset') : t('nodeInboundPolicies.resetUsage')}
                  </Button>
                </div>
                {item.sync_pending && <p className="mt-2 text-xs text-amber-600">{t('nodeInboundPolicies.applyPending')}</p>}
              </div>
            ))}
          </div>
        )}

        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)} disabled={saving}>{t('cancel')}</Button>
          <Button type="button" onClick={save} disabled={!dirty || saving || isLoading || drafts.length === 0} isLoading={saving}>
            <Save className="mr-2 h-4 w-4" />{t('save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
    <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t('nodeInboundPolicies.confirmTitle')}</AlertDialogTitle>
          <AlertDialogDescription>{t('nodeInboundPolicies.confirmDescription', { name: nodeName })}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={saving}>{t('cancel')}</AlertDialogCancel>
          <AlertDialogAction onClick={applySave} disabled={saving}>{t('nodeInboundPolicies.confirmApply')}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
    </>
  )
}
