import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { BadgeCheck, Save } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { $fetch } from '@/service/http'

type Branding = { brand_name: string; subscription_display_name: string }

export function AdminSubscriptionBrandingSection() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const [brandName, setBrandName] = useState('')
  const [displayName, setDisplayName] = useState('')
  const { data, isLoading } = useQuery({
    queryKey: ['/api/admin/me/subscription-branding'],
    queryFn: () => $fetch<Branding>('/api/admin/me/subscription-branding'),
  })

  useEffect(() => {
    if (!data) return
    setBrandName(data.brand_name || '')
    setDisplayName(data.subscription_display_name || '')
  }, [data])

  const mutation = useMutation({
    mutationFn: (payload: Branding) => $fetch<Branding>('/api/admin/me/subscription-branding', { method: 'PUT', body: payload }),
    onSuccess: async result => {
      queryClient.setQueryData(['/api/admin/me/subscription-branding'], result)
      toast.success(t('settings.subscriptionBranding.saved'))
    },
    onError: (error: any) => toast.error(error?.data?.detail || error?.message || t('settings.subscriptionBranding.saveError')),
  })

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2"><BadgeCheck className="h-5 w-5 text-primary" /><CardTitle>{t('settings.subscriptionBranding.title')}</CardTitle></div>
        <CardDescription>{t('settings.subscriptionBranding.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-2">
          <Label htmlFor="own-sub-brand">{t('settings.subscriptionBranding.brandName')}</Label>
          <Input id="own-sub-brand" maxLength={80} value={brandName} onChange={event => setBrandName(event.target.value)} disabled={isLoading || mutation.isPending} placeholder={t('settings.subscriptionBranding.brandPlaceholder')} />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="own-sub-display">{t('settings.subscriptionBranding.displayName')}</Label>
          <Input id="own-sub-display" maxLength={120} value={displayName} onChange={event => setDisplayName(event.target.value)} disabled={isLoading || mutation.isPending} placeholder={t('settings.subscriptionBranding.displayPlaceholder')} />
        </div>
        <p className="text-xs text-muted-foreground">{t('settings.subscriptionBranding.scopeNote')}</p>
        <Button onClick={() => mutation.mutate({ brand_name: brandName.trim(), subscription_display_name: displayName.trim() })} disabled={isLoading || mutation.isPending}>
          <Save className="mr-2 h-4 w-4" />{mutation.isPending ? t('settings.subscriptionBranding.saving') : t('settings.subscriptionBranding.save')}
        </Button>
      </CardContent>
    </Card>
  )
}
