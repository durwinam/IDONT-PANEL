import { useState } from 'react'
import { Download, ShieldCheck } from 'lucide-react'
import { toast } from 'sonner'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import RestoreCard from './restore-card'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { $fetch } from '@/service/http'

export default function BackupPage() {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const downloadBackup = async () => {
    setBusy(true)
    try {
      const response = await $fetch.raw<Blob, 'blob'>('/api/backup/download', { method: 'POST', responseType: 'blob' })
      const blob = response._data as Blob
      // Keep the server's archive name; fall back to a timestamped one.
      const serverName = response.headers.get('content-disposition')?.match(/filename="?([^";]+)"?/)?.[1]
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = serverName || `IDONT-PANEL-backup-${new Date().toISOString().replace(/[:.]/g, '-')}.zip`
      document.body.appendChild(link)
      link.click()
      link.remove()
      // Revoking immediately can cancel the download on some mobile browsers.
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
      toast.success(t('release080.backupDownloadStarted', { defaultValue: 'Backup download started.' }))
    } catch (error: any) {
      // With responseType 'blob' the error body is a Blob too.
      let detail = error?.data?.detail
      if (error?.data instanceof Blob) {
        detail = await error.data.text().then(text => JSON.parse(text).detail).catch(() => undefined)
      }
      toast.error(detail || error?.message || t('release080.backupFailed', { defaultValue: 'Backup failed.' }))
    } finally {
      setBusy(false)
    }
  }
  return <div className="w-full space-y-4 p-4 pb-8">
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><ShieldCheck className="h-5 w-5" />{t('release080.backupRestore', { defaultValue: 'Backup & Restore' })}</CardTitle>
        <CardDescription>{t('release080.backupDescription', { defaultValue: 'Create a panel backup using the embedded ITP-Backup archive engine and download it locally.' })}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-wrap items-center gap-3">
        <Button onClick={downloadBackup} disabled={busy}><Download className="mr-2 h-4 w-4" />{busy ? t('loading') : t('release080.createBackup', { defaultValue: 'Create & Download Backup' })}</Button>
      </CardContent>
    </Card>
    <RestoreCard />
  </div>
}
