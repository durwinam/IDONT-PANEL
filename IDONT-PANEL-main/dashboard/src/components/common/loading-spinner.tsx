import { VipLoader } from '@/components/vip/vip-loader'
import { Spinner } from './spinner'
import { useTheme } from '@/app/providers/theme-provider'
import { useTranslation } from 'react-i18next'

interface LoadingSpinnerProps {
  text?: string
  size?: 'small' | 'medium' | 'large'
  className?: string
}

export function LoadingSpinner({ text = 'loading', size = 'medium', className = '' }: LoadingSpinnerProps) {
  const { t } = useTranslation()
  const { customization } = useTheme()
  const isVip = customization.style === 'vip-template'
  if (isVip) return <VipLoader text={text ? t(text) : undefined} className={className} />

  return (
    <div className={`flex min-h-screen flex-col items-center justify-center ${className}`}>
      <Spinner size={size} />
      {text && <p className={"mt-4 text-sm text-muted-foreground"}>{t(text)}</p>}
    </div>
  )
}
