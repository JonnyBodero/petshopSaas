import { useState, type FormEvent, type ReactNode } from 'react'
import { parseApiError } from '../../api/errors'
import { Button } from '../ui/Button'
import { TextInput } from '../ui/Form'

interface ReferenceNameFormProps {
  label: string
  placeholder?: string
  initialName?: string
  submitLabel: string
  onSubmit: (name: string) => Promise<void> | void
  onCancel?: () => void
  cancelLabel?: string
  extraFields?: ReactNode
}

export function ReferenceNameForm({
  label,
  placeholder,
  initialName = '',
  submitLabel,
  onSubmit,
  onCancel,
  cancelLabel = 'Cancelar',
  extraFields,
}: ReferenceNameFormProps) {
  const [name, setName] = useState(initialName)
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    const normalized = name.trim()
    if (!normalized) {
      setError('Informe um nome.')
      return
    }
    setIsSubmitting(true)
    try {
      await onSubmit(normalized)
      if (!initialName) {
        setName('')
      }
    } catch (submitError: unknown) {
      setError(parseApiError(submitError).message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      {extraFields}
      <TextInput
        label={label}
        value={name}
        onChange={(event) => setName(event.target.value)}
        error={error || undefined}
        placeholder={placeholder}
        required
        disabled={isSubmitting}
        autoFocus
      />
      <div className="flex flex-wrap justify-end gap-2 pt-1">
        {onCancel ? (
          <Button variant="secondary" onClick={onCancel} disabled={isSubmitting}>
            {cancelLabel}
          </Button>
        ) : null}
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'Salvando...' : submitLabel}
        </Button>
      </div>
    </form>
  )
}
