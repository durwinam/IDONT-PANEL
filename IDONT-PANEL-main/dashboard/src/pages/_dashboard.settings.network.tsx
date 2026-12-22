import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Network, RefreshCw, Save, ShieldCheck } from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useTranslation } from 'react-i18next'

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { $fetch } from '@/service/http'
import { useAdmin } from '@/hooks/use-admin'
import { isOwner } from '@/utils/rbac'
import { Navigate } from 'react-router'

type NetworkListener = {
  enabled: boolean
  port: number | null
  primary_port: number
  active_port: number | null
  restart_required: boolean
  subscription_path: string
  tls_enabled: boolean
  unix_socket_enabled: boolean
  workers: number
  debug: boolean
}

export default function NetworkSettings() {
  const { t } = useTranslation()
  const { admin } = useAdmin()
  const queryClient = useQueryClient()
  const [enabled, setEnabled] = useState(false)
  const [port, setPort] = useState('2096')
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['/api/settings/network-listener'],
    queryFn: () => $fetch<NetworkListener>('/api/settings/network-listener'),
    enabled: isOwner(admin),
  })

  useEffect(() => {
    if (!data) return
    setEnabled(data.enabled)
    setPort(String(data.port ?? 2096))
  }, [data])

  if (!isOwner(admin)) return <Navigate to="/settings" replace />

  const mutation = useMutation({
    mutationFn: (payload: { enabled: boolean; port: number | null }) =>
      $fetch<NetworkListener>('/api/settings/network-listener', { method: 'PUT', body: payload }),
    onSuccess: async result => {
      queryClient.setQueryData(['/api/settings/network-listener'], result)
      await queryClient.invalidateQueries({ queryKey: ['/api/settings/network-listener'] })
      toast.success(t('settings.network.saved'))
    },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('settings.network.saveError')),
  })

  const save = () => {
    const parsedPort = Number(port)
    if (enabled && (!Number.isInteger(parsedPort) || parsedPort < 1 || parsedPort > 65535)) {
      toast.error(t('settings.network.invalidPort'))
      return
    }
    if (enabled && data && parsedPort === data.primary_port) {
      toast.error(t('settings.network.samePort'))
      return
    }
    mutation.mutate({ enabled, port: enabled ? parsedPort : null })
  }

  return (
    <div className="w-full space-y-4 p-4 pb-8">
      {isLoading ? (
        <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('settings.network.loading')}</CardContent></Card>
      ) : isError || !data ? (
        <Card><CardContent className="flex flex-col items-center gap-3 p-8 text-sm text-muted-foreground">{t('settings.network.loadError')}<Button variant="outline" onClick={() => refetch()}><RefreshCw className="mr-2 h-4 w-4" />{t('settings.network.retry')}</Button></CardContent></Card>
      ) : (
        <>
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2"><Network className="h-5 w-5 text-primary" /><CardTitle>{t('settings.network.listenerTitle')}</CardTitle></div>
              <CardDescription>{t('settings.network.listenerDescription')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3">
                <div className="space-y-1">
                  <div className="font-medium">{t('settings.network.enable')}</div>
                  <p className="text-xs text-muted-foreground">{t('settings.network.mainUnchanged')}</p>
                </div>
                <Switch checked={enabled} onCheckedChange={setEnabled} disabled={data.unix_socket_enabled || data.workers !== 1 || data.debug} />
              </div>
              {data.unix_socket_enabled && <Alert variant="destructive"><AlertCircle className="h-4 w-4" /><AlertTitle>{t('settings.network.unixTitle')}</AlertTitle><AlertDescription>{t('settings.network.unixDescription')}</AlertDescription></Alert>}
              {data.workers !== 1 && <Alert variant="destructive"><AlertCircle className="h-4 w-4" /><AlertTitle>{t('settings.network.workersTitle')}</AlertTitle><AlertDescription>{t('settings.network.workersDescription')}</AlertDescription></Alert>}
              {data.debug && <Alert variant="destructive"><AlertCircle className="h-4 w-4" /><AlertTitle>{t('settings.network.debugTitle')}</AlertTitle><AlertDescription>{t('settings.network.debugDescription')}</AlertDescription></Alert>}
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-2">
                  <label className="text-sm font-medium" htmlFor="primary-port">{t('settings.network.mainPort')}</label>
                  <Input id="primary-port" value={String(data.primary_port)} disabled />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium" htmlFor="subscription-port">{t('settings.network.subPort')}</label>
                  <Input id="subscription-port" type="number" min={1} max={65535} step={1} value={port} onChange={event => setPort(event.target.value)} disabled={!enabled || data.unix_socket_enabled || data.workers !== 1 || data.debug} placeholder="2096" />
                  <p className="text-xs text-muted-foreground">{t('settings.network.portHelp')}</p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <Badge variant={data.active_port ? 'default' : 'secondary'}>{data.active_port ? t('settings.network.activePort', { port: data.active_port }) : t('settings.network.inactivePort')}</Badge>
                <Badge variant="outline">{t('settings.network.path', { path: data.subscription_path })}</Badge>
                <Badge variant="outline">{data.tls_enabled ? t('settings.network.tls') : t('settings.network.http')}</Badge>
              </div>
              <Button onClick={save} disabled={mutation.isPending || (enabled && (data.unix_socket_enabled || data.workers !== 1 || data.debug))}>
                <Save className="mr-2 h-4 w-4" />{mutation.isPending ? t('settings.network.saving') : t('settings.network.save')}
              </Button>
            </CardContent>
          </Card>

          {data.restart_required ? (
            <Alert><AlertCircle className="h-4 w-4" /><AlertTitle>{t('settings.network.restartTitle')}</AlertTitle><AlertDescription className="space-y-2">
              <p>{t('settings.network.restartDescription')}</p>
              <code className="block rounded bg-muted p-2 text-xs">{t('settings.network.restartCommand')}</code>
            </AlertDescription></Alert>
          ) : (
            <Alert><CheckCircle2 className="h-4 w-4" /><AlertTitle>{t('settings.network.activeTitle')}</AlertTitle><AlertDescription>{t('settings.network.activeDescription')}</AlertDescription></Alert>
          )}

          <Card>
            <CardHeader><div className="flex items-center gap-2"><ShieldCheck className="h-5 w-5 text-primary" /><CardTitle>{t('settings.network.isolationTitle')}</CardTitle></div></CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>{t('settings.network.isolationDescription', { path: data.subscription_path })}</p>
              <p>{t('settings.network.generatedLinks')}</p>
              <p>{t('settings.network.tlsDescription')}</p>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  )
}
