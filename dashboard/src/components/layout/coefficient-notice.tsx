import { $fetch } from '@/service/http'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

type Overview = { items: { kind: 'host' | 'inbound'; name: string; factor: string }[]; mixed: boolean }

// Once per login session: tells the admin which hosts/inbounds are billed with a multiplier.
export function CoefficientNotice() {
  const { i18n } = useTranslation()
  const fa = i18n.language.startsWith('fa')

  useEffect(() => {
    try {
      if (sessionStorage.getItem('coefficient-notice') === '1') return
    } catch {
      /* storage can be blocked */
    }
    let cancelled = false
    $fetch<Overview>('/api/coefficient-overview')
      .then(data => {
        if (cancelled || !data?.items?.length) return
        try {
          sessionStorage.setItem('coefficient-notice', '1')
        } catch {
          /* ignore */
        }
        const shown = data.items.slice(0, 8)
        toast.warning(
          data.mixed
            ? fa ? 'چند هاست/اینباند با ضرایب مختلف دارید' : 'Several hosts/inbounds use different multipliers'
            : fa ? 'هاست/اینباند ضریب‌دار دارید' : 'You have hosts/inbounds with a multiplier',
          {
            duration: 30000,
            closeButton: true,
            description: (
              <div className="mt-1 space-y-1 text-xs" dir="ltr">
                {shown.map(item => (
                  <div key={`${item.kind}-${item.name}`} className="flex items-center justify-between gap-3">
                    <span className="truncate">{item.name}</span>
                    <span className="bg-primary/10 text-primary rounded-md px-1.5 py-0.5 font-semibold">x{item.factor}</span>
                  </div>
                ))}
                {data.items.length > shown.length && <div className="opacity-70">+{data.items.length - shown.length}</div>}
                <p className="pt-1 text-[11px] opacity-70" dir={fa ? 'rtl' : 'ltr'}>
                  {fa ? 'برچسب ضریب خودکار کنار نام هاست در ساب کاربران نمایش داده می‌شود و قابل تغییر نیست.' : 'The multiplier tag is added to the host name in user subscriptions automatically and cannot be changed.'}
                </p>
              </div>
            ),
          },
        )
      })
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [fa])

  return null
}
