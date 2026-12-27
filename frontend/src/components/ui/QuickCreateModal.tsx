import { parseApiError } from '../../api/errors'
import { Modal } from '../ui/Modal'
import { ReferenceNameForm } from '../references/ReferenceNameForm'

export interface QuickCreateResult {
  id: string
  name: string
}

interface QuickCreateModalProps {
  open: boolean
  title: string
  label: string
  placeholder?: string
  onClose: () => void
  onCreate: (name: string) => Promise<QuickCreateResult>
  onCreated: (item: QuickCreateResult) => void
}

export function QuickCreateModal({
  open,
  title,
  label,
  placeholder,
  onClose,
  onCreate,
  onCreated,
}: QuickCreateModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      description="O novo item será incluído na lista e selecionado automaticamente."
      size="sm"
    >
      <ReferenceNameForm
        key={open ? 'open' : 'closed'}
        label={label}
        placeholder={placeholder}
        submitLabel="Salvar e selecionar"
        onCancel={onClose}
        onSubmit={async (name) => {
          try {
            const created = await onCreate(name)
            onCreated(created)
            onClose()
          } catch (error: unknown) {
            throw new Error(parseApiError(error).message)
          }
        }}
      />
    </Modal>
  )
}
