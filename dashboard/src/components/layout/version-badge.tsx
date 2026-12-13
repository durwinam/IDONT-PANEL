import { cn } from '@/lib/utils'
import { useSidebar } from '@/components/ui/sidebar'

interface VersionBadgeProps {
  currentVersion: string | null
  className?: string
}

/** Displays the installed IDONT PANEL version without querying upstream releases. */
export function VersionBadge({ currentVersion, className }: VersionBadgeProps) {
  const { state, isMobile } = useSidebar()

  if (!currentVersion) return null

  if (state === 'expanded' || isMobile) {
    return <span className={cn('text-[10px] leading-none whitespace-nowrap text-muted-foreground opacity-70', className)}>v{currentVersion}</span>
  }

  return <span className="h-1.5 w-1.5 rounded-full bg-primary/50" aria-label={`Installed IDONT PANEL version ${currentVersion}`} title={`IDONT PANEL v${currentVersion}`} />
}
