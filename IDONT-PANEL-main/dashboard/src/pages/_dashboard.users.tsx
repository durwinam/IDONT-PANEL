import { askText } from '@/lib/dialogs'
import i18n from 'i18next'
import PageHeader from '@/components/layout/page-header'
import { Separator } from '@/components/ui/separator'
import { type UseEditFormValues, type UseFormValues, getDefaultUserForm } from '@/features/users/forms/user-form'
import UsersTable from '@/features/users/components/users-table'
import UsersStatistics from '@/features/users/components/users-statistics'
import { Download, Plus } from 'lucide-react'
import UserModal from '@/features/users/dialogs/user-modal.lazy'
import { useAdmin } from '@/hooks/use-admin'
import { hasPermission } from '@/utils/rbac'
import { useCallback, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useCommandCreate } from '@/hooks/use-command-create'
import { isOwner } from '@/utils/rbac'
import { Button } from '@/components/ui/button'
import { $fetch } from '@/service/http'
import { toast } from 'sonner'

const Users = () => {
  const { admin } = useAdmin()
  const canCreateUsers = hasPermission(admin, 'users', 'create')
  const canExport = isOwner(admin)
  const [isUserModalOpen, setUserModalOpen] = useState(false)
  const userForm = useForm<UseFormValues | UseEditFormValues>({
    defaultValues: getDefaultUserForm,
  })

  const handleCreateUser = useCallback(() => {
    if (!canCreateUsers) return
    userForm.reset()
    setUserModalOpen(true)
  }, [canCreateUsers, userForm])

  useCommandCreate('user', handleCreateUser)

  return (
    <div className="flex w-full flex-col items-start gap-2">
      <div className="w-full">
        <PageHeader
          title="users"
          description="manageAccounts"
          buttonIcon={canCreateUsers ? Plus : undefined}
          buttonText={canCreateUsers ? 'createUser' : undefined}
          onButtonClick={canCreateUsers ? handleCreateUser : undefined}
        />
        {canExport && (
          <div className="flex flex-wrap gap-2 px-4 py-2">
            <Button variant="outline" size="sm" onClick={async () => {
              const selected = await askText('Admin ID to filter (leave empty for all users):')
              if (selected === null) return
              if (selected.trim() && !/^\\d+$/.test(selected.trim())) {
                toast.error(i18n.t('hc.s182'))
                return
              }
              try {
                const query = selected.trim() ? `?admin_id=${encodeURIComponent(selected.trim())}` : ''
                const blob = await $fetch<Blob>(`/api/users/export.csv${query}`, { responseType: 'blob' })
                const url = URL.createObjectURL(blob)
                const link = document.createElement('a')
                link.href = url
                link.download = 'idont-users.csv'
                document.body.appendChild(link)
                link.click()
                link.remove()
                URL.revokeObjectURL(url)
              } catch (error: any) {
                toast.error(error?.data?.detail || error?.message || 'CSV export failed')
              }
            }}>
              <Download className="mr-2 h-4 w-4" />{i18n.t('hc.s181')}
            </Button>
          </div>
        )}
        <Separator />
      </div>

      <div className="w-full px-4 pt-2">
        <UsersStatistics />
        <UsersTable />
      </div>

      {canCreateUsers && <UserModal isDialogOpen={isUserModalOpen} onOpenChange={setUserModalOpen} form={userForm} editingUser={false} />}
    </div>
  )
}

export default Users
