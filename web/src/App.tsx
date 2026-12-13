import { useState, type FormEvent } from 'react'
import './App.css'

// Same shape as the gateway's AskResponse.
type Source = { source: string; heading: string; score: number }
type AskResponse = { answer: string; sources: Source[] }

export default function App() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<AskResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [seconds, setSeconds] = useState(0)

  async function ask(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setResult(null)
    setSeconds(0)
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000) // answers take 10-20 s

    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      })
      if (response.status === 502) {
        throw new Error('The RAG service is not available. Try again in a moment.')
      }
      if (!response.ok) {
        throw new Error(`Request failed (HTTP ${response.status}).`)
      }
      setResult(await response.json())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed.')
    } finally {
      clearInterval(timer)
      setLoading(false)
    }
  }

  return (
    <main>
      <h1>rag-mini</h1>
      <p className="hint">Ask about the runbooks: Redis timeouts, rate limiting, rollbacks.</p>

      <form onSubmit={ask}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Why might Redis time out?"
          disabled={loading}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? `Thinking… ${seconds}s` : 'Ask'}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {result && (
        <section>
          <p className="answer">{result.answer}</p>
          {result.sources.length > 0 && (
            <>
              <h2>Sources</h2>
              <ol>
                {result.sources.map((s) => (
                  <li key={`${s.source}-${s.heading}`}>
                    {s.source} › {s.heading} <span className="score">({s.score.toFixed(2)})</span>
                  </li>
                ))}
              </ol>
            </>
          )}
        </section>
      )}
    </main>
  )
}
