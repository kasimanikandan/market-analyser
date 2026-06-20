'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { LayoutDashboard, History, Settings, LogOut, TrendingUp, Shield, Users, Activity } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useLogout } from '@/hooks/useAuth'
import { useAuthStore } from '@/store/authStore'

const userNavItems = [
  { href: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/history', label: 'History', icon: History },
  { href: '/performance', label: 'Performance', icon: TrendingUp },
  { href: '/settings', label: 'Settings', icon: Settings },
]

const adminNavItems = [
  { href: '/admin/users', label: 'User Management', icon: Users },
  { href: '/admin/system', label: 'System Health', icon: Activity },
]

function NavLink({ href, label, icon: Icon }: { href: string; label: string; icon: React.ComponentType<{ className?: string }> }) {
  const pathname = usePathname()
  const active = pathname === href || pathname.startsWith(href + '/')
  return (
    <Link
      href={href}
      className={cn(
        'flex items-center gap-3 px-3 py-2.5 rounded-md text-sm transition-colors',
        active
          ? 'bg-primary/10 text-primary font-medium'
          : 'text-text-muted hover:bg-border/50 hover:text-text-primary'
      )}
    >
      <Icon className="w-4 h-4" />
      {label}
    </Link>
  )
}

export function Sidebar() {
  const { mutate: logout } = useLogout()
  const { user } = useAuthStore()
  const isAdmin = user?.role === 'admin'

  return (
    <aside className="w-60 flex-shrink-0 bg-surface border-r border-border flex flex-col h-screen sticky top-0">
      {/* Logo */}
      <div className="p-6 border-b border-border">
        <div className="flex items-center gap-2">
          <TrendingUp className="w-6 h-6 text-primary" />
          <span className="font-bold text-text-primary">MarketAI</span>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 p-4 space-y-1 overflow-y-auto">
        {userNavItems.map((item) => (
          <NavLink key={item.href} {...item} />
        ))}

        {/* Admin section — only visible to admins */}
        {isAdmin && (
          <div className="mt-4 pt-4 border-t border-border">
            <p className="px-3 mb-2 text-xs font-semibold text-text-muted uppercase tracking-wider flex items-center gap-1.5">
              <Shield className="w-3 h-3" />
              Admin
            </p>
            {adminNavItems.map((item) => (
              <NavLink key={item.href} {...item} />
            ))}
          </div>
        )}
      </nav>

      {/* User footer */}
      <div className="p-4 border-t border-border">
        <div className="flex items-center gap-3 mb-3">
          <div className="w-8 h-8 rounded-full bg-primary/20 flex items-center justify-center">
            <span className="text-xs font-bold text-primary">
              {user?.full_name?.[0] ?? user?.email?.[0]?.toUpperCase() ?? 'U'}
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-1.5">
              <p className="text-xs font-medium text-text-primary truncate">{user?.full_name ?? 'User'}</p>
              {isAdmin && (
                <span className="flex-shrink-0 inline-flex items-center gap-0.5 rounded-full bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                  <Shield className="w-2.5 h-2.5" />
                  Admin
                </span>
              )}
            </div>
            <p className="text-xs text-text-muted truncate">{user?.email ?? ''}</p>
          </div>
        </div>
        <button
          onClick={() => logout()}
          className="flex items-center gap-2 text-xs text-text-muted hover:text-danger transition-colors w-full px-2 py-1.5 rounded"
        >
          <LogOut className="w-3.5 h-3.5" />
          Sign out
        </button>
      </div>
    </aside>
  )
}
