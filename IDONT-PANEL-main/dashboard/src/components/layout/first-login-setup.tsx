import { useEffect, useState } from 'react'
import { CheckCircle2, Circle, Rocket, Server, Network, Users, Link2 } from 'lucide-react'
import { fetcher } from '@/service/http'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'

type SetupState = { status: 'pending' | 'guide' | 'complete'; completed: boolean }
const steps = [
  { icon: Server, title: 'ثبت و بررسی Node', description: 'از بخش Nodes یک Node ثبت کنید و اتصال آن به پنل را بررسی کنید.' },
  { icon: Network, title: 'راه‌اندازی Core', description: 'یک Core بسازید یا Core موجود را به Node موردنظر اختصاص دهید.' },
  { icon: Link2, title: 'ساخت Inbound', description: 'پروتکل، پورت و تنظیمات ورودی را انتخاب و سپس پیکربندی را اعمال کنید.' },
  { icon: CheckCircle2, title: 'آزمایش اتصال', description: 'وضعیت Node و Core را بررسی و اتصال ورودی را از یک شبکهٔ واقعی آزمایش کنید.' },
  { icon: Users, title: 'ساخت اولین کاربر و اشتراک', description: 'یک کاربر آزمایشی بسازید، Inbound را اختصاص دهید و لینک اشتراک را بررسی کنید.' },
]

export function FirstLoginSetup() {
  const [state, setState] = useState<SetupState | null>(null)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const refresh = async () => {
    try {
      const result = await fetcher<SetupState>('/api/setup/first-login')
      setState(result)
      setOpen(!result.completed)
    } catch { /* Do not block dashboard rendering if the setup endpoint is unavailable. */ }
  }
  useEffect(() => { void refresh() }, [])

  const choose = async (choice: 'ready' | 'guide' | 'complete') => {
    setSaving(true); setError('')
    try {
      const result = await fetcher<SetupState>('/api/setup/first-login', { method: 'POST', body: JSON.stringify({ choice }) })
      setState(result)
      setOpen(!result.completed)
    } catch (e: any) { setError(e?.data?.detail || e?.message || 'ذخیرهٔ وضعیت راه‌اندازی ناموفق بود.') }
    finally { setSaving(false) }
  }

  if (!state || state.completed) return null
  return <Dialog open={open} onOpenChange={(next) => { if (!next && state.status === 'guide') return; setOpen(next) }}>
    <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-xl" onPointerDownOutside={(event) => event.preventDefault()} onEscapeKeyDown={(event) => event.preventDefault()}>
      <DialogHeader>
        <DialogTitle className="flex items-center gap-2"><Rocket className="h-5 w-5 text-primary"/> راه‌اندازی اولیه IDONT PANEL</DialogTitle>
        <DialogDescription>آیا با نصب و راه‌اندازی کامل پنل آشنایی دارید؟ این انتخاب برای کل نصب ذخیره می‌شود و به سایر مدیران هم اعمال خواهد شد.</DialogDescription>
      </DialogHeader>
      {state.status === 'pending' ? <DialogFooter className="gap-2 sm:justify-start">
        <Button disabled={saving} onClick={() => void choose('ready')}>بله، بلدم</Button>
        <Button variant="outline" disabled={saving} onClick={() => void choose('guide')}>خیر، راهنمایی می‌خواهم</Button>
      </DialogFooter> : <div className="space-y-4">
        <div className="space-y-3">{steps.map((step, index) => { const Icon = step.icon; return <div key={step.title} className="flex gap-3 rounded-lg border p-3"><div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted"><Icon className="h-4 w-4"/></div><div><div className="font-medium">{index + 1}. {step.title}</div><p className="mt-1 text-sm text-muted-foreground">{step.description}</p></div></div> })}</div>
        <div className="flex items-center gap-2 text-sm text-muted-foreground"><Circle className="h-3.5 w-3.5"/> راهنما صرفاً چک‌لیست است؛ مراحل را به‌ترتیب در پنل انجام دهید.</div>
        <DialogFooter><Button disabled={saving} onClick={() => void choose('complete')}><CheckCircle2 className="mr-2 h-4 w-4"/> متوجه شدم، پایان راهنما</Button></DialogFooter>
      </div>}
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    </DialogContent>
  </Dialog>
}
