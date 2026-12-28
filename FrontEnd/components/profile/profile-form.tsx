"use client"

import { useRouter } from "next/navigation"
import { useState } from "react"
import { fieldProps } from "@/components/ui/a11y"
import { Field } from "@/components/ui/field"
import { button, control } from "@/components/ui/styles"
import { useUpdateProfile } from "@/hooks/use-session"
import { ProfileInput } from "@/lib/api/schemas"
import { fieldErrors } from "@/lib/form"

const PHONE_HINT = "Nomor yang bisa dihubungi, maksimal 20 karakter."

export function ProfileForm({
  name,
  phone,
  email,
}: {
  name: string
  phone: string
  email: string
}) {
  const router = useRouter()
  const update = useUpdateProfile()
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saved, setSaved] = useState<string>()

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const nextEmail = String(data.get("email")).trim()
    const password = data.get("new_password")
    const confirmation = data.get("password_confirmation")
    const parsed = ProfileInput.safeParse({
      name: data.get("name"),
      phone: data.get("phone"),
      ...(nextEmail !== email ? { email: nextEmail } : {}),
      ...(password || confirmation
        ? { new_password: password, password_confirmation: confirmation }
        : {}),
      ...(nextEmail !== email || password || confirmation
        ? { current_password: data.get("current_password") }
        : {}),
    })
    // Clear both results first: otherwise a rejected submit still shows the previous
    // confirmation, or the server error from a submit before that.
    setSaved(undefined)
    update.reset()
    if (!parsed.success) {
      setErrors(fieldErrors(parsed.error))
      return
    }
    setErrors({})
    update.mutate(parsed.data, {
      onSuccess: () => {
        for (const input of form.querySelectorAll<HTMLInputElement>('input[type="password"]')) {
          input.value = ""
        }
        setSaved("Perubahan akun tersimpan.")
        router.refresh()
      },
    })
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="profile-name" label="Nama lengkap" error={errors.name}>
          <input
            name="name"
            defaultValue={name}
            autoComplete="name"
            className={control()}
            {...fieldProps("profile-name", { error: errors.name })}
          />
        </Field>
        <Field id="profile-phone" label="Nomor telepon" hint={PHONE_HINT} error={errors.phone}>
          <input
            name="phone"
            type="tel"
            inputMode="tel"
            defaultValue={phone}
            autoComplete="tel"
            className={control()}
            {...fieldProps("profile-phone", { hint: PHONE_HINT, error: errors.phone })}
          />
        </Field>
        <Field id="profile-email" label="Email untuk masuk" error={errors.email}>
          <input
            type="email"
            name="email"
            defaultValue={email}
            autoComplete="username"
            className={control()}
            {...fieldProps("profile-email", { error: errors.email })}
          />
        </Field>
        {(
          [
            ["current_password", "Kata sandi saat ini", "current-password"],
            ["new_password", "Kata sandi baru", "new-password"],
            ["password_confirmation", "Konfirmasi kata sandi baru", "new-password"],
          ] as const
        ).map(([name, label, autocomplete]) => (
          <Field key={name} id={name} label={label} error={errors[name]}>
            <input
              type="password"
              name={name}
              autoComplete={autocomplete}
              className={control()}
              {...fieldProps(name, { error: errors[name] })}
            />
          </Field>
        ))}
      </div>

      <p className="text-sm text-muted">
        Isi kata sandi saat ini untuk mengubah email atau kata sandi. Kata sandi baru minimal 8
        karakter.
      </p>
      <button type="submit" disabled={update.isPending} className={button()}>
        {update.isPending ? "Menyimpan..." : "Simpan perubahan"}
      </button>

      {update.isError ? (
        <p role="alert" className="text-sm text-alarm-coral-text">
          {update.error.message}
        </p>
      ) : null}
      {saved && !update.isPending ? (
        <p role="status" className="text-sm text-ink">
          {saved}
        </p>
      ) : null}
    </form>
  )
}
