import { FancySelect } from '@/components/common/fancy-select'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Cloud, Plus, Radio, ShieldCheck } from 'lucide-react'
import { createDefaultOutbound } from '@pasarguard/xray-config-kit'
import type { Outbound } from '@pasarguard/xray-config-kit'

import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { mergeEditorBodyIntoOutbound, stripSparseOutboundEnvelope } from '@/features/core-editor/kit/outbound-editor-json'
import { useCoreEditorStore } from '@/features/core-editor/state/core-editor-store'
import { $fetch } from '@/service/http'

const PROVIDERS = [
  { id: 'warp', name: 'WARP', icon: Cloud },
  { id: 'nord', name: 'NordVPN', icon: ShieldCheck },
  { id: 'psiphon', name: 'Psiphon', icon: Radio },
] as const

/** Fixed: the node installer runs Psiphon here. */
const PSIPHON_PORT = 1080

type Provider = (typeof PROVIDERS)[number]

type Profile = NonNullable<ReturnType<typeof useCoreEditorStore.getState>['xrayProfile']>
type Append = (profile: Profile, outbound: Outbound) => Profile

export function OutboundProviderCards({ append }: { append: Append }) {
  const { t } = useTranslation()
  const [provider, setProvider] = useState<Provider | null>(null)

  return (
    <>
      <div className="grid grid-cols-3 gap-2 sm:max-w-md" dir="ltr">
        {PROVIDERS.map(item => (
          <button
            key={item.id}
            type="button"
            onClick={() => setProvider(item)}
            title={t(`coreEditor.providers.${item.id}`)}
            className="bg-card/60 border-border/60 hover:border-primary/60 hover:bg-primary/5 focus-visible:ring-ring group flex h-11 min-w-0 items-center justify-center gap-2 rounded-xl border px-2 transition-colors focus-visible:ring-2 focus-visible:outline-none"
          >
            <span className="bg-primary/10 text-primary flex size-6 shrink-0 items-center justify-center rounded-lg">
              <item.icon className="size-3.5" />
            </span>
            <span className="truncate text-xs font-medium">{item.name}</span>
            <Plus className="text-muted-foreground group-hover:text-primary hidden size-3.5 shrink-0 sm:block" />
          </button>
        ))}
      </div>
      {provider && <ProviderDialog key={provider.id} provider={provider} append={append} onClose={() => setProvider(null)} />}
    </>
  )
}

function ProviderDialog({ provider, append, onClose }: { provider: Provider; append: Append; onClose: () => void }) {
  const { t } = useTranslation()
  const profile = useCoreEditorStore(s => s.xrayProfile)
  const updateXrayProfile = useCoreEditorStore(s => s.updateXrayProfile)

  const [tag, setTag] = useState<string>(provider.id)
  const [selected, setSelected] = useState<string[]>([])
  const [token, setToken] = useState('')
  const [countryId, setCountryId] = useState('')
  const [busy, setBusy] = useState(false)

  const countries = useQuery({
    queryKey: ['nord-countries'],
    queryFn: () => $fetch<{ id: number; name: string }[]>('/api/core/providers/nord/countries'),
    enabled: provider.id === 'nord',
    staleTime: 3_600_000,
  })

  const inboundTags = (profile?.inbounds ?? []).map(inbound => String((inbound as { tag?: string }).tag ?? '')).filter(Boolean)
  const tagTaken = (profile?.outbounds ?? []).some(outbound => outbound.tag === tag.trim())
  const ready =
    tag.trim().length > 0 &&
    !tagTaken &&
    (provider.id !== 'nord' || token.trim().length >= 16)

  const submit = async () => {
    setBusy(true)
    try {
      const protocol = provider.id === 'psiphon' ? 'socks' : 'wireguard'
      let settings: Record<string, unknown> = { address: '127.0.0.1', port: PSIPHON_PORT }
      if (provider.id === 'warp') settings = await $fetch<Record<string, unknown>>('/api/core/providers/warp', { method: 'POST' })
      if (provider.id === 'nord') {
        settings = await $fetch<Record<string, unknown>>('/api/core/providers/nord', {
          method: 'POST',
          body: { token: token.trim(), country_id: countryId ? Number(countryId) : null },
        })
      }
      const base = createDefaultOutbound({ protocol, tag: tag.trim() }) as Outbound
      const merged = mergeEditorBodyIntoOutbound(base, { protocol, tag: tag.trim(), settings })
      const outbound = stripSparseOutboundEnvelope(merged as unknown as Record<string, unknown>) as unknown as Outbound

      updateXrayProfile(current => {
        const routing = current.routing ?? { domainStrategy: 'AsIs', rules: [] }
        const rule = { type: 'field', inboundTag: selected, outboundTag: tag.trim() } as unknown as (typeof routing.rules)[number]
        return {
          // Appended, never first: the first outbound is Xray's default route.
          ...append(current, outbound),
          // Prepended so an explicit choice wins over catch-all rules.
          routing: selected.length ? { ...routing, rules: [rule, ...routing.rules] } : routing,
        }
      })
      toast.success(t('coreEditor.providers.added'))
      onClose()
    } catch (error) {
      const detail = (error as { data?: { detail?: unknown } })?.data?.detail
      toast.error(t('coreEditor.providers.failed'), { description: typeof detail === 'string' ? detail : undefined })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open onOpenChange={open => !open && !busy && onClose()}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t('coreEditor.providers.add', { name: provider.name })}</DialogTitle>
          <DialogDescription>{t(`coreEditor.providers.${provider.id}`)}</DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="provider-tag">{t('coreEditor.providers.tag')}</Label>
            <Input id="provider-tag" dir="ltr" value={tag} onChange={e => setTag(e.target.value)} />
            {tagTaken && <p className="text-destructive text-xs">{t('coreEditor.providers.tagTaken')}</p>}
          </div>

          {provider.id === 'nord' && (
            <>
              <div className="space-y-2">
                <Label htmlFor="nord-token">{t('coreEditor.providers.token')}</Label>
                <Input id="nord-token" dir="ltr" type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)} />
                <p className="text-muted-foreground text-xs">{t('coreEditor.providers.tokenHint')}</p>
              </div>
              <div className="space-y-2">
                <Label htmlFor="nord-country">{t('coreEditor.providers.country')}</Label>
                <FancySelect id="nord-country" className="bg-background h-9 w-full rounded-md border px-3 text-sm" value={countryId} onChange={e => setCountryId(e.target.value)}>
                  <option value="">{t('coreEditor.providers.fastest')}</option>
                  {countries.data?.map(country => (
                    <option key={country.id} value={country.id}>
                      {country.name}
                    </option>
                  ))}
                </FancySelect>
              </div>
            </>
          )}

          {provider.id === 'psiphon' && <p className="text-muted-foreground text-xs">{t('coreEditor.providers.psiphonHint')}</p>}

          <div className="space-y-2">
            <Label>{t('coreEditor.providers.inbounds')}</Label>
            {inboundTags.length === 0 && <p className="text-muted-foreground text-xs">{t('coreEditor.providers.noInbounds')}</p>}
            {inboundTags.map(inbound => (
              <label key={inbound} className="flex items-center gap-2 text-sm">
                <Checkbox checked={selected.includes(inbound)} onCheckedChange={checked => setSelected(list => (checked === true ? [...list, inbound] : list.filter(x => x !== inbound)))} />
                <span dir="ltr">{inbound}</span>
              </label>
            ))}
          </div>

          <Button type="button" className="w-full" disabled={!ready || busy} onClick={submit}>
            {t('coreEditor.providers.submit')}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}
