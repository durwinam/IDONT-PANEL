import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

const STEPS = {
  fa: ['برقراری تونل امن', 'تبادل کلیدهای رمزنگاری', 'همگام‌سازی نودها', 'آماده‌سازی کانفیگ‌ها'],
  en: ['Opening secure tunnel', 'Exchanging keys', 'Syncing nodes', 'Preparing configs'],
}

export function VipLoader({ text, className = '' }: { text?: string; className?: string }) {
  const { i18n } = useTranslation()
  const steps = i18n.language?.startsWith('fa') ? STEPS.fa : STEPS.en
  const [step, setStep] = useState(0)

  useEffect(() => {
    const id = window.setInterval(() => setStep(s => (s + 1) % steps.length), 900)
    return () => window.clearInterval(id)
  }, [steps.length])

  return (
    <div className={`vip-loading-screen ${className}`} role="status" aria-live="polite">
      <svg className="vip-core" viewBox="0 0 200 200" aria-hidden="true">
        <defs>
          <linearGradient id="vip-opal-ring" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" style={{ stopColor: 'hsl(var(--vip-jade, 167 78% 54%))' }} />
            <stop offset=".5" style={{ stopColor: 'hsl(var(--vip-orchid, 257 100% 77%))' }} />
            <stop offset="1" style={{ stopColor: 'hsl(var(--vip-apricot, 22 100% 74%))' }} />
          </linearGradient>
        </defs>
        <circle className="vip-core__orbit vip-core__orbit--outer" cx="100" cy="100" r="92" />
        <circle className="vip-core__orbit vip-core__orbit--inner" cx="100" cy="100" r="74" />
        <path className="vip-core__hex" pathLength="100" d="M100 45 147.6 72.5v55L100 155l-47.6-27.5v-55Z" />
        <g className="vip-core__key">
          <circle cx="100" cy="89" r="13" />
          <path d="M100 102v28m0-12h11m-11 12h8" />
        </g>
        <g className="vip-core__packets">
          <circle cx="100" cy="8" r="5" fill="hsl(var(--vip-jade, 167 78% 54%))" />
          <circle cx="179.7" cy="146" r="4" fill="hsl(var(--vip-apricot, 22 100% 74%))" />
          <circle cx="20.3" cy="146" r="4" fill="hsl(var(--vip-orchid, 257 100% 77%))" />
        </g>
      </svg>
      <p className="vip-loading-brand">IDONT PANEL</p>
      <p key={step} className="vip-loading-step">
        {steps[step]}
      </p>
      <div className="vip-loading-bar" aria-hidden="true">
        <span />
      </div>
      {text && <span className="sr-only">{text}</span>}
    </div>
  )
}
