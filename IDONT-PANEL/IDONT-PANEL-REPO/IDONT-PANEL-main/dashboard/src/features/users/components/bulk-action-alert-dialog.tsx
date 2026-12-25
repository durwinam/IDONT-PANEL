import { useEffect, useState } from 'react'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog'
import useDirDetection from '@/hooks/use-dir-detection'
import { useTranslation } from 'react-i18next'

interface BulkActionAlertDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description: string
  actionLabel: string
  onConfirm: () => void | Promise<unknown>
  isPending?: boolean
  destructive?: boolean
}

export function BulkActionAlertDialog({ open, onOpenChange, title, description, actionLabel, onConfirm, isPending = false, destructive = false }: BulkActionAlertDialogProps) {
  const { t } = useTranslation()
  const dir = useDirDetection()
  const [finalConfirmation, setFinalConfirmation] = useState(false)

  useEffect(() => {
    if (!open || isPending) setFinalConfirmation(false)
  }, [open, isPending])

  const close = () => {
    if (isPending) return
    setFinalConfirmation(false)
    onOpenChange(false)
  }

  // Radix closes AlertDialogAction on click; without preventDefault the first click of a
  // destructive action closed the dialog (resetting the final-confirmation step) and nothing ran.
  const handlePrimaryAction = (event: { preventDefault: () => void }) => {
    event.preventDefault()
    if (isPending) return
    if (destructive && !finalConfirmation) {
      setFinalConfirmation(true)
      return
    }
    Promise.resolve()
      .then(() => onConfirm())
      .catch(() => undefined)
      .finally(() => {
        setFinalConfirmation(false)
        onOpenChange(false)
      })
  }

  return (
    <AlertDialog open={open} onOpenChange={value => {
      if (!value) close()
      else onOpenChange(true)
    }}>
      <AlertDialogContent dir={dir}>
        <AlertDialogHeader>
          <AlertDialogTitle>
            {finalConfirmation
              ? t('smartConfirmation.finalTitle', { defaultValue: 'Final confirmation' })
              : title}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {finalConfirmation
              ? t('smartConfirmation.finalDescription', { defaultValue: 'This action may have a significant impact and may not be reversible. Are you sure you want to continue?' })
              : description}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel onClick={close} disabled={isPending}>
            {t('usersTable.cancel')}
          </AlertDialogCancel>
          <AlertDialogAction
            variant={destructive ? 'destructive' : undefined}
            onClick={handlePrimaryAction}
            disabled={isPending}
          >
            {isPending
              ? t('loading', { defaultValue: 'Please wait…' })
              : finalConfirmation
                ? t('smartConfirmation.confirmFinal', { defaultValue: 'Yes, confirm' })
                : actionLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
