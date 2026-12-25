import { askAlert, askConfirm } from '@/lib/dialogs'
import i18n from 'i18next'
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, Plus, RefreshCcw, Send, Trash2, Activity, Pencil, X } from 'lucide-react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { $fetch } from '@/service/http'
import NodeMTProtoMultiClient from '@/features/nodes/dialogs/node-mtproto-multiclient'
import NodeMTProtoSimple from '@/features/nodes/dialogs/node-mtproto-simple'
import { QRCodeSVG } from 'qrcode.react'
import { useMt } from '@/features/nodes/mt-i18n'

type MTProtoProxy = {
  id: string
  name: string
  listen: string
  public_host: string
  domain: string
  enabled: boolean
  running: boolean
  secret?: string
  tg_url?: string
  created_at: string
}

export default function NodeMTProtoDialog({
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
  const m = useMt()
  const queryClient = useQueryClient()
  const [name, setName] = useState('Telegram Proxy')
  const [listenHost, setListenHost] = useState('0.0.0.0')
  const [publicHost, setPublicHost] = useState('')
  const [port, setPort] = useState('8443')
  const [domain, setDomain] = useState('')
  const [saving, setSaving] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingEnabled, setEditingEnabled] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [testingId, setTestingId] = useState<string | null>(null)
  const queryKey = [`/api/node/${nodeId}/mtproto/proxies`]
  const { data = [], isLoading, isError, error, refetch } = useQuery({
    queryKey,
    queryFn: () => $fetch<MTProtoProxy[]>(`/api/node/${nodeId}/mtproto/proxies`),
    enabled: open,
    retry: 1,
    refetchOnWindowFocus: false,
  })
  // Preserve the actual API/TLS/authentication error instead of hiding every failure
  // behind the same generic connectivity message. This makes Node setup failures diagnosable.
  const apiError = (error as any)?.data?.detail || (error as any)?.message || m('Unknown connection error')

  const createProxy = async () => {
    const parsedPort = Number(port)
    if (!name.trim() || !domain.trim() || !Number.isInteger(parsedPort) || parsedPort < 1 || parsedPort > 65535) {
      toast.error(i18n.t('hc.s72'))
      return
    }
    setSaving(true)
    try {
      const payload = {
          name: name.trim(),
          listen_host: listenHost.trim(),
          public_host: publicHost.trim() || null,
          port: parsedPort,
          domain: domain.trim(),
          enabled: editingId ? editingEnabled : true,
      }
      const saved = await $fetch<MTProtoProxy>(
        editingId ? `/api/node/${nodeId}/mtproto/proxies/${editingId}` : `/api/node/${nodeId}/mtproto/proxies`,
        { method: editingId ? 'PUT' : 'POST', body: payload },
      )
      await queryClient.invalidateQueries({ queryKey })
      toast.success(editingId ? 'MTProto service updated' : 'MTProto service created on Node')
      if (saved.tg_url) {
        try { await navigator.clipboard.writeText(saved.tg_url); toast.success(i18n.t('hc.s73')) } catch { /* clipboard permission is optional */ }
      }
      setEditingId(null)
      setEditingEnabled(true)
      setName(`Telegram Proxy ${data.length + 2}`)
    } catch (error: any) {
      toast.error(error?.data?.detail || error?.message || m('Failed to create MTProto proxy'))
    } finally {
      setSaving(false)
    }
  }

  const editProxy = (proxy: MTProtoProxy) => {
    const split = proxy.listen.lastIndexOf(':')
    setEditingId(proxy.id)
    setEditingEnabled(proxy.enabled)
    setName(proxy.name)
    setListenHost(split > 0 ? proxy.listen.slice(0, split).replace(/^\[(.*)\]$/, '$1') : '0.0.0.0')
    setPort(split > 0 ? proxy.listen.slice(split + 1) : '8443')
    setPublicHost(proxy.public_host || '')
    setDomain(proxy.domain)
  }

  const cancelEdit = () => {
    setEditingId(null)
    setEditingEnabled(true)
    setName(`Telegram Proxy ${data.length + 1}`)
    setListenHost('0.0.0.0')
    setPublicHost('')
    setPort('8443')
    setDomain('')
  }

  const setEnabled = async (proxy: MTProtoProxy, enabled: boolean) => {
    setBusyId(proxy.id)
    try {
      await $fetch(`/api/node/${nodeId}/mtproto/proxies/${proxy.id}/enabled`, { method: 'PUT', body: { enabled } })
      await queryClient.invalidateQueries({ queryKey })
      toast.success(enabled ? 'MTProto proxy started' : 'MTProto proxy stopped')
    } catch (error: any) {
      toast.error(error?.data?.detail || error?.message || m('Failed to change MTProto state'))
      await refetch()
    } finally {
      setBusyId(null)
    }
  }

  const testProxy = async (proxy: MTProtoProxy) => {
    setTestingId(proxy.id)
    try {
      const result = await $fetch<{ success: boolean; output: string }>(`/api/node/${nodeId}/mtproto/proxies/${proxy.id}/test`, { method: 'POST' })
      toast.success('mtg diagnostics completed')
      await askAlert(result.output || 'mtg doctor completed successfully')
    } catch (error: any) {
      toast.error(error?.data?.detail || error?.message || 'MTProto connectivity test failed')
    } finally {
      setTestingId(null)
    }
  }

  const deleteProxy = async (proxy: MTProtoProxy) => {
    if (!await askConfirm(`Delete MTProto proxy “${proxy.name}” from ${nodeName}?`)) return
    setBusyId(proxy.id)
    try {
      await $fetch(`/api/node/${nodeId}/mtproto/proxies/${proxy.id}`, { method: 'DELETE' })
      await queryClient.invalidateQueries({ queryKey })
      toast.success(i18n.t('hc.s74'))
    } catch (error: any) {
      toast.error(error?.data?.detail || error?.message || m('Failed to delete MTProto proxy'))
    } finally {
      setBusyId(null)
    }
  }

  const copy = async (value?: string) => {
    if (!value) return
    try { await navigator.clipboard.writeText(value); toast.success(i18n.t('hc.s75')) }
    catch { toast.error(i18n.t('hc.s76')) }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><Send className="h-5 w-5" />{m('Telegram MTProto · {name}',{name:nodeName})}</DialogTitle>
          <DialogDescription>
            {m('This runs a real mtg process on this Node, independently of the Xray inbound configuration. The Node must have the pinned mtg binary installed and its management API reachable.')}
          </DialogDescription>
        </DialogHeader>

        <NodeMTProtoSimple nodeId={nodeId} />

        <NodeMTProtoMultiClient nodeId={nodeId} />

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">{m('Legacy proxies (no volume/expiry — use the section above for limits)')}</h3>
            <Button type="button" size="sm" variant="outline" onClick={() => refetch()}><RefreshCcw className="mr-2 h-4 w-4" />{m('Refresh')}</Button>
          </div>
          {isLoading ? <p className="py-5 text-center text-sm text-muted-foreground">{m('Loading MTProto services…')}</p> : isError ? (
            <div className="flex items-center justify-between rounded-lg border p-3 text-sm"><span>{m('Could not reach the Node MTProto API')}</span><Button size="sm" variant="outline" onClick={() => refetch()}>{m('Retry')}</Button></div>
          ) : data.length === 0 ? <p className="rounded-lg border border-dashed p-5 text-center text-sm text-muted-foreground">{m('No MTProto proxies configured on this Node.')}</p> : (
            <div className="space-y-2">
              {data.map(proxy => (
                <div key={proxy.id} className="space-y-2 rounded-xl border p-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="font-medium">{proxy.name}</div>
                      <div className="mt-1 text-xs text-muted-foreground">{m('Listen: ')}{proxy.listen} · {proxy.domain}</div>
                      <div className={`mt-1 text-xs ${proxy.running ? 'text-emerald-600' : 'text-muted-foreground'}`}>{proxy.running ? m('Process running') : m('Process stopped')}</div>
                    </div>
                    <div className="flex items-center gap-3">
                      <Switch checked={proxy.enabled} disabled={busyId === proxy.id} onCheckedChange={value => setEnabled(proxy, value)} />
                      <Button type="button" size="icon" variant="ghost" onClick={() => editProxy(proxy)} aria-label={`Edit ${proxy.name}`}><Pencil className="h-4 w-4" /></Button>
                      <Button type="button" size="icon" variant="ghost" disabled={testingId === proxy.id} onClick={() => testProxy(proxy)} aria-label={`Test ${proxy.name}`}><Activity className="h-4 w-4" /></Button>
                      <Button type="button" size="icon" variant="ghost" className="text-destructive" disabled={busyId === proxy.id} onClick={() => deleteProxy(proxy)} aria-label={`Delete ${proxy.name}`}><Trash2 className="h-4 w-4" /></Button>
                    </div>
                  </div>
                  {proxy.tg_url && <div className="flex flex-wrap items-center gap-2 rounded-md bg-muted p-2"><a className="min-w-0 flex-1 break-all text-xs text-primary underline" href={proxy.tg_url}>{proxy.tg_url}</a><Button type="button" size="icon" variant="ghost" onClick={() => copy(proxy.tg_url)} aria-label={i18n.t('hc.s71')}><Copy className="h-4 w-4" /></Button></div>}
                  {proxy.tg_url && <div className="w-fit rounded-md bg-white p-1.5"><QRCodeSVG value={proxy.tg_url} size={110} /></div>}
                  {proxy.secret && <div className="break-all font-mono text-[11px] text-muted-foreground">Secret: {proxy.secret}</div>}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="space-y-3 border-t pt-4">
          <div className="flex items-center justify-between"><h3 className="flex items-center gap-2 text-sm font-semibold"><Plus className="h-4 w-4" />{editingId ? m('Edit MTProto proxy') : m('Create MTProto proxy')}</h3>{editingId && <Button type="button" size="sm" variant="ghost" onClick={cancelEdit}><X className="mr-1 h-4 w-4" />{m('Cancel edit')}</Button>}</div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1"><label className="text-xs text-muted-foreground">{m('Display name')}</label><Input value={name} onChange={event => setName(event.target.value)} /></div>
            <div className="space-y-1"><label className="text-xs text-muted-foreground">{m('Public host / IP for Telegram link')}</label><Input value={publicHost} onChange={event => setPublicHost(event.target.value)} placeholder="proxy.example.com" /></div>
            <div className="space-y-1"><label className="text-xs text-muted-foreground">{m('Listen address')}</label><Input value={listenHost} onChange={event => setListenHost(event.target.value)} placeholder="0.0.0.0" /></div>
            <div className="space-y-1"><label className="text-xs text-muted-foreground">{m('TCP port')}</label><Input type="number" value={port} onChange={event => setPort(event.target.value)} /></div>
            <div className="space-y-1 sm:col-span-2"><label className="text-xs text-muted-foreground">{m('Fronting domain (used to generate the MTProto secret)')}</label><Input value={domain} onChange={event => setDomain(event.target.value)} placeholder="example.com" /></div>
          </div>
          <p className="text-xs text-muted-foreground">{m('The Node generates the secret with mtg. Open the selected TCP port in the Node firewall. Use a public host/IP that resolves to this server; binding to 0.0.0.0 alone is not enough to build a shareable Telegram link.')}</p>
        </section>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{m('Close')}</Button>
          <Button type="button" onClick={createProxy} disabled={saving}><Plus className="mr-2 h-4 w-4" />{saving ? m('Saving…') : editingId ? m('Save changes') : m('Create and start')}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
