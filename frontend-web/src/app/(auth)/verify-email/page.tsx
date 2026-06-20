'use client'
import { useEffect, useState, Suspense } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { TrendingUp, CheckCircle, XCircle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { apiClient } from '@/lib/apiClient'

function VerifyEmailContent() {
  const searchParams = useSearchParams()
  const router = useRouter()
  const token = searchParams.get('token')
  const [status, setStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [message, setMessage] = useState('')

  useEffect(() => {
    if (!token) {
      setStatus('error')
      setMessage('No verification token found in the URL.')
      return
    }

    apiClient.auth.verifyEmail(token)
      .then(() => {
        setStatus('success')
        setMessage('Your email has been verified successfully.')
        setTimeout(() => router.push('/login?verified=1'), 3000)
      })
      .catch((e: Error) => {
        setStatus('error')
        setMessage(e.message || 'Verification failed. The link may be expired or invalid.')
      })
  }, [token, router])

  return (
    <Card>
      <CardHeader className="text-center pb-2">
        <div className="flex justify-center mb-4">
          <div className="w-12 h-12 rounded-xl bg-primary/10 flex items-center justify-center">
            <TrendingUp className="w-6 h-6 text-primary" />
          </div>
        </div>
        <CardTitle className="text-2xl">Email Verification</CardTitle>
      </CardHeader>
      <CardContent className="pt-4">
        {status === 'loading' && (
          <div className="text-center py-6">
            <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-primary mx-auto mb-4" />
            <p className="text-sm text-text-muted">Verifying your email…</p>
          </div>
        )}

        {status === 'success' && (
          <div className="text-center py-6 space-y-3">
            <CheckCircle className="w-12 h-12 text-success mx-auto" />
            <p className="text-sm font-medium text-text-primary">{message}</p>
            <p className="text-xs text-text-muted">Redirecting to sign in page in 3 seconds…</p>
          </div>
        )}

        {status === 'error' && (
          <div className="text-center py-6 space-y-3">
            <XCircle className="w-12 h-12 text-danger mx-auto" />
            <p className="text-sm font-medium text-danger">{message}</p>
            <a href="/login" className="text-sm text-primary hover:underline block mt-2">
              Go to sign in
            </a>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={null}>
      <VerifyEmailContent />
    </Suspense>
  )
}
