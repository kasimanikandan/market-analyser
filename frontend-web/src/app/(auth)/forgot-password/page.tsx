'use client'
import { useState, Suspense } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { TrendingUp, ArrowLeft } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { apiClient } from '@/lib/apiClient'

const requestSchema = z.object({
  email: z.string().email('Enter a valid email'),
})

const confirmSchema = z.object({
  email: z.string().email('Enter a valid email'),
  otp: z.string().length(6, 'OTP must be 6 digits'),
  new_password: z.string().min(8, 'Password must be at least 8 characters'),
  confirm_password: z.string().min(8, 'Password must be at least 8 characters'),
}).refine((d) => d.new_password === d.confirm_password, {
  message: 'Passwords do not match',
  path: ['confirm_password'],
})

type RequestData = z.infer<typeof requestSchema>
type ConfirmData = z.infer<typeof confirmSchema>

function ForgotPasswordForm() {
  const router = useRouter()
  const [step, setStep] = useState<'request' | 'confirm'>('request')
  const [requestedEmail, setRequestedEmail] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const requestForm = useForm<RequestData>({
    resolver: zodResolver(requestSchema),
  })

  const confirmForm = useForm<ConfirmData>({
    resolver: zodResolver(confirmSchema),
    defaultValues: { email: '' },
  })

  const onRequest = async (data: RequestData) => {
    setIsLoading(true)
    setError(null)
    try {
      await apiClient.auth.requestPasswordReset(data.email)
      setRequestedEmail(data.email)
      confirmForm.setValue('email', data.email)
      setStep('confirm')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setIsLoading(false)
    }
  }

  const onConfirm = async (data: ConfirmData) => {
    setIsLoading(true)
    setError(null)
    try {
      await apiClient.auth.confirmPasswordReset(data.email, data.otp, data.new_password)
      router.push('/login?reset=1')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <Card>
      <CardHeader className="text-center pb-2">
        <div className="flex justify-center mb-4">
          <div className="w-12 h-12 rounded-xl bg-primary/10 flex items-center justify-center">
            <TrendingUp className="w-6 h-6 text-primary" />
          </div>
        </div>
        <CardTitle className="text-2xl">
          {step === 'request' ? 'Reset your password' : 'Enter your OTP'}
        </CardTitle>
        <p className="text-sm text-text-muted">
          {step === 'request'
            ? 'Enter your email and we\'ll send a 6-digit code'
            : `A code was sent to ${requestedEmail}`}
        </p>
      </CardHeader>
      <CardContent className="pt-4">
        {error && (
          <div className="mb-4 p-3 rounded-md bg-danger/10 border border-danger/20 text-sm text-danger">
            {error}
          </div>
        )}

        {step === 'request' ? (
          <form onSubmit={requestForm.handleSubmit(onRequest)} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                placeholder="you@example.com"
                {...requestForm.register('email')}
              />
              {requestForm.formState.errors.email && (
                <p className="text-xs text-danger">{requestForm.formState.errors.email.message}</p>
              )}
            </div>
            <Button type="submit" className="w-full" disabled={isLoading}>
              {isLoading ? 'Sending…' : 'Send reset code'}
            </Button>
          </form>
        ) : (
          <form onSubmit={confirmForm.handleSubmit(onConfirm)} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="confirm-email">Email</Label>
              <Input
                id="confirm-email"
                type="email"
                placeholder="you@example.com"
                {...confirmForm.register('email')}
              />
              {confirmForm.formState.errors.email && (
                <p className="text-xs text-danger">{confirmForm.formState.errors.email.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="otp">6-Digit OTP</Label>
              <Input
                id="otp"
                type="text"
                inputMode="numeric"
                maxLength={6}
                placeholder="123456"
                {...confirmForm.register('otp')}
              />
              {confirmForm.formState.errors.otp && (
                <p className="text-xs text-danger">{confirmForm.formState.errors.otp.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="new-password">New Password</Label>
              <Input
                id="new-password"
                type="password"
                placeholder="••••••••"
                {...confirmForm.register('new_password')}
              />
              {confirmForm.formState.errors.new_password && (
                <p className="text-xs text-danger">{confirmForm.formState.errors.new_password.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="confirm-password">Confirm New Password</Label>
              <Input
                id="confirm-password"
                type="password"
                placeholder="••••••••"
                {...confirmForm.register('confirm_password')}
              />
              {confirmForm.formState.errors.confirm_password && (
                <p className="text-xs text-danger">{confirmForm.formState.errors.confirm_password.message}</p>
              )}
            </div>
            <Button type="submit" className="w-full" disabled={isLoading}>
              {isLoading ? 'Resetting…' : 'Reset password'}
            </Button>
            <button
              type="button"
              onClick={() => { setStep('request'); setError(null) }}
              className="flex items-center gap-1 text-xs text-text-muted hover:text-text-primary mx-auto"
            >
              <ArrowLeft className="w-3 h-3" />
              Back
            </button>
          </form>
        )}

        <p className="mt-4 text-center text-sm text-text-muted">
          Remember your password?{' '}
          <Link href="/login" className="text-primary hover:underline">
            Sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  )
}

export default function ForgotPasswordPage() {
  return (
    <Suspense fallback={null}>
      <ForgotPasswordForm />
    </Suspense>
  )
}
