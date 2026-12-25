import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Check, LayoutTemplate, RefreshCw, ShieldCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { fetcher } from '@/service/http'

type SubscriptionTemplate = {
  key: string
  name: string
  label?: string
  preview?: string
  source?: string
  selected: boolean
}
type CatalogResponse = { templates: SubscriptionTemplate[]; selected: string }


const PALETTES: Record<string, [string, string, string]> = {
  original: ['#0f172a', '#6366f1', '#22c55e'],
  pgclock: ['#10131f', '#96f7b8', '#8ed8ff'],
  'pgclock-pro': ['#111827', '#fb923c', '#ff8f86'],
  'pgclock-plus': ['#14110a', '#fcc624', '#f0a040'],
  idont: ['#0b1220', '#22d3ee', '#ff6fae'],
  zomorod: ['#17231d', '#d6ae4a', '#c9342f'],
  'pasarguard-v2': ['#111827', '#38bdf8', '#a78bfa'],
  nexusnet: ['#0b1020', '#1d4ed8', '#06b6d4'],
}

function resolvePreview(src?: string) {
  if (!src) return ''
  if (/^(https?:)?\/\//.test(src) || src.startsWith('data:')) return src
  const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
  return `${base}${src.startsWith('/') ? src : `/${src}`}`
}

function TemplatePreview({ tkey, name, src }: { tkey: string; name: string; src?: string }) {
  const [failed, setFailed] = useState(false)
  const url = resolvePreview(src)
  if (url && !failed) return <img src={url} alt={`${name} preview`} loading="lazy" onError={() => setFailed(true)} className="h-full w-full object-cover object-top" />
  const [bg, a, b] = PALETTES[tkey] || ['#111827', '#f59e0b', '#ef4444']
  return (
    <div className="flex h-full w-full flex-col gap-2 p-4" style={{ background: `radial-gradient(circle at 20% 0%, ${a}33, transparent 55%), ${bg}` }} dir="ltr">
      <div className="flex items-center justify-between"><div className="h-3 w-20 rounded-full" style={{ background: a }} /><div className="h-3 w-8 rounded-full bg-white/20" /></div>
      <div className="rounded-xl border border-white/10 bg-white/5 p-3">
        <div className="mb-2 h-2.5 w-1/3 rounded bg-white/40" />
        <div className="h-2 w-full overflow-hidden rounded-full bg-white/10"><div className="h-full w-2/3 rounded-full" style={{ background: `linear-gradient(90deg, ${a}, ${b})` }} /></div>
      </div>
      <div className="grid flex-1 grid-cols-2 gap-2">
        <div className="rounded-xl border border-white/10 bg-white/5" /><div className="rounded-xl border border-white/10 bg-white/5" />
        <div className="col-span-2 rounded-xl border border-white/10 bg-white/5 p-2"><div className="h-full rounded-lg" style={{ background: `linear-gradient(90deg, ${a}, ${b})`, opacity: 0.85 }} /></div>
      </div>
    </div>
  )
}

export default function MultiSubscriptionPage() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['subscription-template-catalog'],
    queryFn: () => fetcher<CatalogResponse>('/api/subscription-templates'),
  })
  const selectMutation = useMutation({
    mutationFn: (template_key: string) => fetcher<{ selected: string }>('/api/subscription-templates/selection', {
      method: 'PUT', body: { template_key },
    }),
    onSuccess: async result => {
      await queryClient.invalidateQueries({ queryKey: ['subscription-template-catalog'] })
      toast.success(t('templates.subscription.saved', { defaultValue: 'Subscription page template updated.' }))
      queryClient.setQueryData<CatalogResponse>(['subscription-template-catalog'], current => current ? {
        ...current, selected: result.selected, templates: current.templates.map(item => ({ ...item, selected: item.key === result.selected })),
      } : current)
    },
    onError: () => toast.error(t('templates.subscription.saveError', { defaultValue: 'Could not update the subscription page template.' })),
  })

  return (
    <div className="w-full space-y-5 p-4 pb-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <h1 className="flex items-center gap-2 text-2xl font-semibold"><LayoutTemplate className="h-6 w-6 text-primary" />{t('templates.multiSubPage', { defaultValue: 'Multi Sub Page' })}</h1>
          <p className="max-w-3xl text-sm text-muted-foreground">{t('templates.subscription.description', { defaultValue: 'Choose the subscription page shown to users owned by your admin account. Other admins keep their own selection.' })}</p>
        </div>
        <Button variant="outline" size="sm" disabled={isFetching} onClick={() => refetch()}><RefreshCw className={`mr-2 h-4 w-4 ${isFetching ? 'animate-spin' : ''}`} />{t('refresh')}</Button>
      </div>

      {isLoading ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Card key={i}><Skeleton className="aspect-[4/3] w-full rounded-b-none" /><CardContent className="space-y-2 p-4"><Skeleton className="h-5 w-1/2" /><Skeleton className="h-4 w-3/4" /></CardContent></Card>)}</div> : null}
      {isError ? <Card><CardContent className="flex flex-col items-center gap-3 p-8 text-center text-sm text-muted-foreground">{t('templates.subscription.loadError', { defaultValue: 'Could not load subscription templates.' })}<Button variant="outline" onClick={() => refetch()}>{t('retry')}</Button></CardContent></Card> : null}

      {data?.templates?.length ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {data.templates.map(template => {
          const selected = template.key === data.selected
          return <Card key={template.key} className={`overflow-hidden transition-colors ${selected ? 'border-primary/70 ring-1 ring-primary/20' : ''}`}>
            <div className="relative aspect-[4/3] overflow-hidden bg-muted">
              <TemplatePreview tkey={template.key} name={template.name} src={template.preview} />
              {selected ? <Badge className="absolute right-3 top-3 gap-1"><Check className="h-3 w-3" />{t('templates.subscription.selected', { defaultValue: 'Selected' })}</Badge> : null}
            </div>
            <CardHeader className="space-y-1 pb-2">
              <div className="flex items-center justify-between gap-2"><CardTitle className="text-base">{template.name}</CardTitle>{template.label ? <Badge variant="secondary">{template.label}</Badge> : null}</div>
              <CardDescription>{template.source || t('templates.subscription.bundled', { defaultValue: 'Included with IDONT PANEL' })}</CardDescription>
            </CardHeader>
            <CardContent className="pt-2">
              <Button className="w-full" variant={selected ? 'secondary' : 'default'} disabled={selected || selectMutation.isPending} onClick={() => selectMutation.mutate(template.key)}>
                {selected ? <><ShieldCheck className="mr-2 h-4 w-4" />{t('templates.subscription.current', { defaultValue: 'Current template' })}</> : t('templates.subscription.use', { defaultValue: 'Use this template' })}
              </Button>
            </CardContent>
          </Card>
        })}
      </div> : null}
    </div>
  )
}
