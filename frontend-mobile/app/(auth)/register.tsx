import { useState } from 'react'
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet,
  KeyboardAvoidingView, Platform, ScrollView, ActivityIndicator,
} from 'react-native'
import { Link } from 'expo-router'
import { useForm, Controller } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useRegister } from '../../hooks/useAuth'

const schema = z.object({
  full_name: z.string().min(2, 'Name must be at least 2 characters'),
  email: z.string().email('Enter a valid email'),
  password: z.string()
    .min(12, 'At least 12 characters')
    .regex(/[A-Z]/, 'Must include uppercase')
    .regex(/[0-9]/, 'Must include a number')
    .regex(/[^a-zA-Z0-9]/, 'Must include a special character'),
})
type Form = z.infer<typeof schema>

export default function RegisterScreen() {
  const [showPw, setShowPw] = useState(false)
  const { mutate: register, isPending, error } = useRegister()
  const { control, handleSubmit, formState: { errors } } = useForm<Form>({
    resolver: zodResolver(schema),
  })

  return (
    <KeyboardAvoidingView style={styles.root} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
        <View style={styles.logoBox}>
          <Text style={styles.logoIcon}>📈</Text>
          <Text style={styles.logoText}>Create Account</Text>
          <Text style={styles.subtitle}>Start your AI market journey</Text>
        </View>

        {error && (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{(error as Error).message}</Text>
          </View>
        )}

        <View style={styles.form}>
          {[
            { name: 'full_name' as const, label: 'Full Name', placeholder: 'John Smith', type: 'default' },
            { name: 'email' as const, label: 'Email', placeholder: 'you@example.com', type: 'email-address' },
          ].map(({ name, label, placeholder, type }) => (
            <View key={name}>
              <Text style={styles.label}>{label}</Text>
              <Controller
                control={control}
                name={name}
                render={({ field: { onChange, value } }) => (
                  <TextInput
                    style={[styles.input, errors[name] && styles.inputError]}
                    placeholder={placeholder}
                    placeholderTextColor="#64748B"
                    keyboardType={type as 'default' | 'email-address'}
                    autoCapitalize={name === 'email' ? 'none' : 'words'}
                    value={value}
                    onChangeText={onChange}
                  />
                )}
              />
              {errors[name] && <Text style={styles.fieldError}>{errors[name]?.message}</Text>}
            </View>
          ))}

          <Text style={[styles.label, { marginTop: 8 }]}>Password</Text>
          <View style={styles.pwRow}>
            <Controller
              control={control}
              name="password"
              render={({ field: { onChange, value } }) => (
                <TextInput
                  style={[styles.input, styles.pwInput, errors.password && styles.inputError]}
                  placeholder="Min 12 chars, 1 upper, 1 number, 1 special"
                  placeholderTextColor="#64748B"
                  secureTextEntry={!showPw}
                  value={value}
                  onChangeText={onChange}
                />
              )}
            />
            <TouchableOpacity style={styles.eyeBtn} onPress={() => setShowPw(!showPw)}>
              <Text>{showPw ? '🙈' : '👁️'}</Text>
            </TouchableOpacity>
          </View>
          {errors.password && <Text style={styles.fieldError}>{errors.password.message}</Text>}

          <TouchableOpacity
            style={[styles.btn, isPending && styles.btnDisabled]}
            onPress={handleSubmit((d) => register(d))}
            disabled={isPending}
          >
            {isPending ? <ActivityIndicator color="#fff" /> : <Text style={styles.btnText}>Create account</Text>}
          </TouchableOpacity>
        </View>

        <View style={styles.footer}>
          <Text style={styles.footerText}>Already have an account? </Text>
          <Link href="/(auth)/login"><Text style={styles.link}>Sign in</Text></Link>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#0F172A' },
  container: { flexGrow: 1, justifyContent: 'center', padding: 24 },
  logoBox: { alignItems: 'center', marginBottom: 32 },
  logoIcon: { fontSize: 48 },
  logoText: { fontSize: 28, fontWeight: '700', color: '#F1F5F9', marginTop: 8 },
  subtitle: { fontSize: 14, color: '#94A3B8', marginTop: 4 },
  errorBox: { backgroundColor: '#EF444420', borderColor: '#EF4444', borderWidth: 1, borderRadius: 8, padding: 12, marginBottom: 16 },
  errorText: { color: '#EF4444', fontSize: 13 },
  form: { gap: 4 },
  label: { fontSize: 14, fontWeight: '500', color: '#F1F5F9', marginBottom: 6 },
  input: { backgroundColor: '#1E293B', borderWidth: 1, borderColor: '#334155', borderRadius: 8, padding: 12, color: '#F1F5F9', fontSize: 15 },
  inputError: { borderColor: '#EF4444' },
  pwRow: { position: 'relative' },
  pwInput: { paddingRight: 48 },
  eyeBtn: { position: 'absolute', right: 12, top: 12 },
  fieldError: { color: '#EF4444', fontSize: 12, marginTop: 4 },
  btn: { backgroundColor: '#0EA5E9', borderRadius: 8, padding: 14, alignItems: 'center', marginTop: 24 },
  btnDisabled: { opacity: 0.6 },
  btnText: { color: '#fff', fontSize: 15, fontWeight: '600' },
  footer: { flexDirection: 'row', justifyContent: 'center', marginTop: 24 },
  footerText: { color: '#94A3B8', fontSize: 14 },
  link: { color: '#0EA5E9', fontSize: 14 },
})
