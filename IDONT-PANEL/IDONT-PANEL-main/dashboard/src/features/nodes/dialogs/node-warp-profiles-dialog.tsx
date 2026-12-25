import { useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, Plus, RefreshCcw, Shield, Trash2 } from 'lucide-react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Switch } from '@/components/ui/switch'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { $fetch } from '@/service/http'

type WarpProfile = {
  id: number
  node_id: number
  tag: string
  inbound_tags: string[]
  enabled: boolean
  updated_at: string
  has_private_key: boolean
}

const initialOutbound = JSON.stringify({
  protocol: 'wireguard',
  settings: {
    secretKey: 'REPLACE_WITH_PRIVATE_KEY',
    address: ['172.16.0.2/32', '2606:4700:110:8765::2/128'],
    peers: [{
      publicKey: 'REPLACE_WITH_PEER_PUBLIC_KEY',
      endpoint: 'engage.cloudflareclient.com:2408',
      allowedIPs: ['0.0.0.0/0', '::/0'],
    }],
  },
}, null, 2)

export default function NodeWarpProfilesDialog({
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
  const queryClient = useQueryClient()
  const [tag, setTag] = useState('warp-profile-1')
  const [inboundTags, setInboundTags] = useState('')
  const [outboundJson, setOutboundJson] = useState(initialOutbound)
  const [saving, setSaving] = useState(false)
  const [busyId, setBusyId] = useState<number | null>(null)
  const queryKey = [`/api/node/${nodeId}/warp/profiles`]
  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey,
    queryFn: () => $fetch<WarpProfile[]>(`/api/node/${nodeId}/warp/profiles`),
    enabled: open,
  })
  const canCreate = useMemo(() => tag.trim().length > 1 && inboundTags.split(',').some(value => value.trim()), [tag, inboundTags])

  const createProfile = async () => {
    let outbound: Record<string, unknown>
    try {
      outbound = JSON.parse(outboundJson)
    } catch {
      toast.error('Outbound JSON is not valid')
      return
    }
    const selectedTags = inboundTags.split(',').map(value => value.trim()).filter(Boolean)
    if (new Set(selectedTags).size !== selectedTags.length) {
      toast.error('Inbound tags must be unique')
      return
    }
    setSaving(true)
    try {
      await $fetch<WarpProfile>(`/api/node/${nodeId}/warp/profiles`, {
        method: 'POST',
        body: { tag: tag.trim(), inbound_tags: selectedTags, enabled: true, outbound_config: { ...outbound, tag: tag.trim() } },
      })
      await queryClient.invalidateQueries({ queryKey })
      await queryClient.invalidateQueries({ queryKey: ['/api/nodes'] })
      toast.success('WARP profile saved and Node sync requested')
      setTag(`warp-profile-${data.length + 2}`)
      setInboundTags('')
    } catch (error: any) {
      toast.error(error?.data?.detail?.message || error?.data?.detail || error?.message || 'Failed to save WARP profile')
      await refetch()
    } finally {
      setSaving(false)
    }
  }

  const setEnabled = async (profile: WarpProfile, enabled: boolean) => {
    setBusyId(profile.id)
    try {
      await $fetch<WarpProfile>(`/api/node/${nodeId}/warp/profiles/${profile.id}`, { method: 'PATCH', body: { enabled } })
      await queryClient.invalidateQueries({ queryKey })
      await queryClient.invalidateQueries({ queryKey: ['/api/nodes'] })
      toast.success(enabled ? 'WARP profile enabled' : 'WARP profile disabled')
    } catch (error: any) {
      toast.error(error?.data?.detail?.message || error?.data?.detail || error?.message || 'Failed to update WARP profile')
    } finally {
      setBusyId(null)
    }
  }

  const removeProfile = async (profile: WarpProfile) => {
    if (!window.confirm(`Delete WARP profile “${profile.tag}” from ${nodeName}?`)) return
    setBusyId(profile.id)
    try {
      await $fetch(`/api/node/${nodeId}/warp/profiles/${profile.id}`, { method: 'DELETE' })
      await queryClient.invalidateQueries({ queryKey })
      await queryClient.invalidateQueries({ queryKey: ['/api/nodes'] })
      toast.success('WARP profile deleted')
    } catch (error: any) {
      toast.error(error?.data?.detail?.message || error?.data?.detail || error?.message || 'Failed to delete WARP profile')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><Shield className="h-5 w-5" />WARP profiles · {nodeName}</DialogTitle>
          <DialogDescription>
            Each profile is applied only to this Node. Provide a valid Xray WireGuard outbound and select the inbound tags that should use it. Private keys are stored in the Panel database and are never shown in the profile list.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Existing profiles</h3>
            <Button type="button" size="sm" variant="outline" onClick={() => refetch()}><RefreshCcw className="mr-2 h-4 w-4" />Refresh</Button>
          </div>
          {isLoading ? <p className="py-5 text-center text-sm text-muted-foreground">Loading profiles…</p> : isError ? (
            <div className="flex items-center justify-between rounded-lg border p-3 text-sm"><span>Could not load profiles</span><Button size="sm" variant="outline" onClick={() => refetch()}>Retry</Button></div>
          ) : data.length === 0 ? <p className="rounded-lg border border-dashed p-5 text-center text-sm text-muted-foreground">No WARP profiles configured for this Node.</p> : (
            <div className="space-y-2">
              {data.map(profile => (
                <div key={profile.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3">
                  <div className="min-w-0">
                    <div className="font-medium">{profile.tag}</div>
                    <div className="mt-1 text-xs text-muted-foreground">Inbound: {profile.inbound_tags.join(', ')} · {profile.has_private_key ? 'Private key configured' : 'Private key missing'}</div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs ${profile.enabled ? 'text-emerald-600' : 'text-muted-foreground'}`}>{profile.enabled ? 'Enabled' : 'Disabled'}</span>
                    <Switch checked={profile.enabled} disabled={busyId === profile.id} onCheckedChange={value => setEnabled(profile, value)} />
                    <Button type="button" size="icon" variant="ghost" className="text-destructive" disabled={busyId === profile.id} onClick={() => removeProfile(profile)} aria-label={`Delete ${profile.tag}`}><Trash2 className="h-4 w-4" /></Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-3 border-t pt-4">
          <h3 className="flex items-center gap-2 text-sm font-semibold"><Plus className="h-4 w-4" />Add profile</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1"><label className="text-xs text-muted-foreground">Profile / outbound tag</label><Input value={tag} onChange={event => setTag(event.target.value)} placeholder="warp-de" /></div>
            <div className="space-y-1"><label className="text-xs text-muted-foreground">Inbound tags (comma separated)</label><Input value={inboundTags} onChange={event => setInboundTags(event.target.value)} placeholder="vless-in, trojan-in" /></div>
          </div>
          <div className="space-y-1"><label className="text-xs text-muted-foreground">Xray WireGuard outbound JSON</label><Textarea value={outboundJson} onChange={event => setOutboundJson(event.target.value)} rows={12} className="font-mono text-xs" spellCheck={false} /></div>
          <p className="flex items-start gap-2 text-xs text-muted-foreground"><Activity className="mt-0.5 h-3.5 w-3.5 shrink-0" />The profile is not proof of a specific country or exit IP. Verify the actual egress from a client after applying it.</p>
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Close</Button>
          <Button type="button" onClick={createProfile} disabled={!canCreate || saving}><Plus className="mr-2 h-4 w-4" />{saving ? 'Applying…' : 'Create and apply'}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
