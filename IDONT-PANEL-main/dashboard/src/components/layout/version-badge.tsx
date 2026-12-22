import { cn } from '@/lib/utils'
import { useSidebar } from '@/components/ui/sidebar'
import { useTranslation } from 'react-i18next'
import { useVersionCheck } from '@/hooks/use-version-check'

interface VersionBadgeProps {
  currentVersion: string | null
  className?: string
}

/** Shows the installed version; turns yellow once a newer GitHub Release tag exists. */
export function VersionBadge({ currentVersion, className }: VersionBadgeProps) {
  const { state, isMobile } = useSidebar()
  const { t } = useTranslation()
  const normalized = currentVersion ? currentVersion.replace(/[^0-9.]/g, '') : null
  const { hasUpdate, latestVersion } = useVersionCheck(normalized, { enabled: !!normalized })

  if (!currentVersion) return null

  if (hasUpdate && latestVersion) {
    const label = t('version.newVersionShort', { version: latestVersion, defaultValue: 'Version {{version}} is out' })
    if (state === 'expanded' || isMobile) {
      return (
        <span className={cn('text-[10px] leading-tight font-semibold whitespace-nowrap text-amber-500 dark:text-amber-400', className)} title={label}>
          {label}
        </span>
      )
    }
    return <span className="h-1.5 w-1.5 rounded-full bg-amber-500 dark:bg-amber-400" aria-label={label} title={label} />
  }

  if (state === 'expanded' || isMobile) {
    return <span className={cn('text-[11px] font-medium leading-none whitespace-nowrap text-muted-foreground', className)}>{t('version.label', { defaultValue: 'Version' })} v{currentVersion}</span>
  }

  return <span className="h-1.5 w-1.5 rounded-full bg-primary/50" aria-label={`Installed IDONT PANEL version ${currentVersion}`} title={`IDONT PANEL v${currentVersion}`} />
}
