import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SpeakButton } from './SpeakButton'

class FakeUtterance {
  lang = ''
  text: string
  constructor(text: string) {
    this.text = text
  }
}

function stubSpeech() {
  const speechSynthesis = { speak: vi.fn(), cancel: vi.fn(), speaking: true }
  vi.stubGlobal('speechSynthesis', speechSynthesis)
  vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance)
  return speechSynthesis
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('SpeakButton', () => {
  it('reads the text aloud in English, interrupting anything already speaking', async () => {
    const speech = stubSpeech()
    render(<SpeakButton text="I'm tired." />)

    await userEvent.click(screen.getByRole('button', { name: "「I'm tired.」を読み上げ" }))

    expect(speech.cancel).toHaveBeenCalled()
    // Spoken a moment after cancel(), so Chrome doesn't drop it.
    await waitFor(() => expect(speech.speak).toHaveBeenCalled())
    const utterance = speech.speak.mock.calls[0][0] as FakeUtterance
    expect(utterance.text).toBe("I'm tired.")
    expect(utterance.lang).toBe('en-US')
  })

  it('renders nothing when the browser cannot speak', () => {
    vi.stubGlobal('speechSynthesis', undefined)
    const { container } = render(<SpeakButton text="I'm tired." />)

    expect(container).toBeEmptyDOMElement()
  })
})
