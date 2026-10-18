import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { addExample, deleteExample, updateExample } from '../api/examples'
import type { ExampleSentence, ExampleSentenceInput, Expression } from '../types/entry'
import { ExampleSentenceForm } from './ExampleSentenceForm'
import { SpeakButton } from './SpeakButton'

interface ExampleSentenceListProps {
  expression: Expression
  onChanged: () => void
}

const smallButtonClass = 'rounded px-2 py-0.5 text-xs text-stone-500'

export function ExampleSentenceList({ expression, onChanged }: ExampleSentenceListProps) {
  // undefined: nothing open, 'new': the add form, a number: that example's edit form.
  const [editing, setEditing] = useState<number | 'new'>()
  const done = () => {
    setEditing(undefined)
    onChanged()
  }
  const add = useMutation({
    mutationFn: (data: ExampleSentenceInput) => addExample(expression.id, data),
    onSuccess: done,
  })
  const update = useMutation({
    mutationFn: ({ id, data }: { id: number; data: ExampleSentenceInput }) =>
      updateExample(id, data),
    onSuccess: done,
  })
  const remove = useMutation({
    mutationFn: (id: number) => deleteExample(id),
    onSuccess: onChanged,
  })
  const error = add.error ?? update.error ?? remove.error

  const open = (target: number | 'new') => {
    add.reset()
    update.reset()
    remove.reset()
    setEditing(target)
  }
  const handleDelete = (example: ExampleSentence) => {
    if (window.confirm(`例文「${example.english_sentence}」を削除しますか？`)) {
      remove.mutate(example.id)
    }
  }

  return (
    <div className="space-y-2">
      {error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {error.message}
        </p>
      )}
      {expression.example_sentences.map((example) =>
        editing === example.id ? (
          <ExampleSentenceForm
            key={example.id}
            idPrefix={`example-${example.id}`}
            initial={example}
            busy={update.isPending}
            onSave={(data) => update.mutate({ id: example.id, data })}
            onCancel={() => setEditing(undefined)}
          />
        ) : (
          <div
            key={example.id}
            className="flex items-start gap-2 border-l-2 border-emerald-200 pl-3 text-sm"
          >
            <div className="min-w-0 flex-1">
              <p>{example.english_sentence}</p>
              <p className="text-stone-500">{example.japanese_translation}</p>
            </div>
            <SpeakButton text={example.english_sentence} />
            <button
              type="button"
              onClick={() => open(example.id)}
              aria-label={`例文「${example.english_sentence}」を編集`}
              className={`${smallButtonClass} hover:bg-emerald-50 hover:text-emerald-800`}
            >
              編集
            </button>
            <button
              type="button"
              onClick={() => handleDelete(example)}
              disabled={remove.isPending}
              aria-label={`例文「${example.english_sentence}」を削除`}
              className={`${smallButtonClass} hover:bg-red-50 hover:text-red-700 disabled:opacity-50`}
            >
              削除
            </button>
          </div>
        ),
      )}
      {editing === 'new' ? (
        <ExampleSentenceForm
          idPrefix={`expression-${expression.id}-new-example`}
          busy={add.isPending}
          onSave={(data) => add.mutate(data)}
          onCancel={() => setEditing(undefined)}
        />
      ) : (
        <button
          type="button"
          onClick={() => open('new')}
          aria-label={`「${expression.english_text}」に例文を追加`}
          className="text-xs text-emerald-800 hover:underline"
        >
          ＋ 例文を追加
        </button>
      )}
    </div>
  )
}
