'use client'
import { useState } from 'react'
import { format } from 'date-fns'
import {
  CheckCircle,
  XCircle,
  Shield,
  User as UserIcon,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'
import { AdminGuard } from '@/components/AdminGuard'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { useAdminUsers, useUpdateUserRole, useUpdateUserStatus } from '@/hooks/useAdmin'
import { useQueryClient } from '@tanstack/react-query'
import { UserAdminItem, UserRole } from '@/types/api'
import { useAuthStore } from '@/store/authStore'
import { cn } from '@/lib/utils'

function RoleBadge({ role }: { role: UserRole }) {
  return (
    <Badge variant={role === 'admin' ? 'default' : 'muted'}>
      {role === 'admin' ? (
        <Shield className="w-3 h-3 mr-1" />
      ) : (
        <UserIcon className="w-3 h-3 mr-1" />
      )}
      {role}
    </Badge>
  )
}

function StatusBadge({ is_active }: { is_active: boolean }) {
  return (
    <Badge variant={is_active ? 'success' : 'danger'}>
      {is_active ? (
        <CheckCircle className="w-3 h-3 mr-1" />
      ) : (
        <XCircle className="w-3 h-3 mr-1" />
      )}
      {is_active ? 'Active' : 'Inactive'}
    </Badge>
  )
}

function UserRow({ user, isSelf }: { user: UserAdminItem; isSelf: boolean }) {
  const { mutate: updateRole, isPending: roleLoading } = useUpdateUserRole()
  const { mutate: updateStatus, isPending: statusLoading } = useUpdateUserStatus()
  const isLoading = roleLoading || statusLoading

  return (
    <tr className={cn('border-b border-border hover:bg-border/20 transition-colors', isSelf && 'bg-primary/5')}>
      <td className="py-3 px-4">
        <div>
          <p className="text-sm font-medium text-text-primary">
            {user.full_name ?? '—'}
            {isSelf && (
              <span className="ml-2 text-xs text-primary font-normal">(you)</span>
            )}
          </p>
          <p className="text-xs text-text-muted font-mono">{user.email}</p>
        </div>
      </td>
      <td className="py-3 px-4">
        <RoleBadge role={user.role} />
      </td>
      <td className="py-3 px-4">
        <StatusBadge is_active={user.is_active} />
      </td>
      <td className="py-3 px-4">
        <div className="flex items-center gap-1">
          <span className={cn('w-2 h-2 rounded-full', user.email_verified ? 'bg-success' : 'bg-border')} />
          <span className="text-xs text-text-muted">{user.email_verified ? 'Verified' : 'Unverified'}</span>
        </div>
      </td>
      <td className="py-3 px-4 text-xs text-text-muted">
        {user.created_at ? format(new Date(user.created_at), 'MMM d, yyyy') : '—'}
      </td>
      <td className="py-3 px-4 text-xs text-text-muted">
        {user.last_login_at ? format(new Date(user.last_login_at), 'MMM d, h:mm a') : 'Never'}
      </td>
      <td className="py-3 px-4">
        <div className="flex items-center gap-2">
          {/* Role toggle */}
          <Button
            size="sm"
            variant="outline"
            disabled={isLoading || isSelf}
            title={isSelf ? 'Cannot change your own role' : undefined}
            onClick={() =>
              updateRole({ userId: user.user_id, role: user.role === 'admin' ? 'user' : 'admin' })
            }
          >
            {user.role === 'admin' ? 'Demote' : 'Promote'}
          </Button>
          {/* Status toggle */}
          <Button
            size="sm"
            variant={user.is_active ? 'destructive' : 'success'}
            disabled={isLoading || isSelf}
            title={isSelf ? 'Cannot change your own status' : undefined}
            onClick={() =>
              updateStatus({ userId: user.user_id, is_active: !user.is_active })
            }
          >
            {user.is_active ? 'Deactivate' : 'Activate'}
          </Button>
        </div>
      </td>
    </tr>
  )
}

function UserManagementTable() {
  const [page, setPage] = useState(1)
  const [roleFilter, setRoleFilter] = useState<UserRole | undefined>()
  const { data, isLoading } = useAdminUsers(page, roleFilter)
  const qc = useQueryClient()
  const { user: currentUser } = useAuthStore()

  const totalPages = data ? Math.ceil(data.total / data.limit) : 1

  return (
    <div className="max-w-7xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">User Management</h1>
          <p className="text-sm text-text-muted mt-1">
            {data ? `${data.total} total user${data.total !== 1 ? 's' : ''}` : 'Loading…'}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {/* Role filter */}
          <div className="flex gap-1">
            {([undefined, 'admin', 'user'] as const).map((r) => (
              <button
                key={r ?? 'all'}
                onClick={() => { setRoleFilter(r); setPage(1) }}
                className={cn(
                  'px-3 py-1.5 rounded text-xs font-medium border transition-colors',
                  roleFilter === r
                    ? 'bg-primary/10 border-primary text-primary'
                    : 'border-border text-text-muted hover:text-text-primary'
                )}
              >
                {r ?? 'All'}
              </button>
            ))}
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={() => qc.invalidateQueries({ queryKey: ['admin', 'users'] })}
          >
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
            Refresh
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader className="pb-0">
          <CardTitle className="text-sm text-text-muted font-normal">
            All platform users — promote to admin or deactivate as needed
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0 mt-4">
          {isLoading ? (
            <div className="p-6 space-y-3">
              {Array.from({ length: 8 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left">
                    {['User', 'Role', 'Status', 'Email', 'Joined', 'Last Login', 'Actions'].map((h) => (
                      <th key={h} className="py-3 px-4 text-xs font-medium text-text-muted">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data?.items?.map((user) => (
                    <UserRow
                      key={user.user_id}
                      user={user}
                      isSelf={user.user_id === currentUser?.user_id}
                    />
                  ))}
                </tbody>
              </table>
              {!data?.items?.length && (
                <div className="p-12 text-center text-text-muted text-sm">No users found.</div>
              )}
            </div>
          )}

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between px-4 py-3 border-t border-border">
              <span className="text-xs text-text-muted">
                Page {page} of {totalPages}
              </span>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                  <ChevronLeft className="w-3.5 h-3.5" />
                </Button>
                <Button size="sm" variant="outline" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                  <ChevronRight className="w-3.5 h-3.5" />
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

export default function AdminUsersPage() {
  return (
    <AdminGuard>
      <UserManagementTable />
    </AdminGuard>
  )
}
