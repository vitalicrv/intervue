import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError, getQuiz, setFlag, submitAnswer, type AnswerResult, type QuizOut } from '../api'
import { useLearningMode } from '../learningMode'

const firstUnanswered = (quiz: QuizOut) => quiz.items.findIndex(it => it.answer === null)

export default function Quiz() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const [quiz, setQuiz] = useState<QuizOut | null>(null)
  const [idx, setIdx] = useState(0)
  const [selected, setSelected] = useState<number[]>([])
  const [feedback, setFeedback] = useState<AnswerResult | null>(null)
  const [flagged, setFlagged] = useState(false)
  const [learning, setLearning] = useLearningMode()
  const [error, setError] = useState('')
  const busy = useRef(false)
  const [, rerender] = useState(0)

  async function load() {
    const q = await getQuiz(id)
    const next = firstUnanswered(q)
    if (next === -1) return navigate(`/quizzes/${id}/results`, { replace: true })
    setQuiz(q)
    setIdx(next)
    setSelected([])
    setFeedback(null)
    setFlagged(q.items[next].question.flagged)
  }

  useEffect(() => { load().catch(e => setError(e.message)) }, [id])  // eslint-disable-line react-hooks/exhaustive-deps

  if (!quiz) return <main>{error ? <p className="error">{error}</p> : <p>Loading…</p>}</main>

  const item = quiz.items[idx]
  const q = item.question
  const multi = q.correct.length > 1

  function pick(i: number) {
    if (feedback) return
    setSelected(multi ? (selected.includes(i) ? selected.filter(x => x !== i) : [...selected, i]) : [i])
  }

  function advance() {
    if (idx + 1 >= quiz!.items.length) return navigate(`/quizzes/${id}/results`)
    const next = quiz!.items[idx + 1]
    setIdx(idx + 1)
    setSelected([])
    setFeedback(null)
    setFlagged(next.question.flagged)
  }

  async function next() {
    if (feedback) return advance()
    if (busy.current) return
    busy.current = true
    rerender(n => n + 1)
    setError('')
    try {
      const result = await submitAnswer(id, q.id, selected)
      if (learning) setFeedback(result)
      else advance()
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) await load()
      else setError((e as Error).message)
    } finally {
      busy.current = false
      rerender(n => n + 1)
    }
  }

  async function toggleFlag() {
    try {
      setFlagged((await setFlag(q.id, !flagged)).flagged)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const optionClass = (i: number) => {
    if (!feedback) return 'option'
    if (feedback.correct.includes(i)) return 'option correct'
    return selected.includes(i) ? 'option wrong' : 'option'
  }

  return (
    <main>
      <p><Link to="/">← Home</Link> · {idx + 1} / {quiz.items.length} · <small>{q.skill} ({q.kind})</small></p>
      <label className="inline">
        <input type="checkbox" checked={learning} onChange={e => setLearning(e.target.checked)} /> Learning mode
      </label>

      <h2>{q.text}</h2>
      {multi && !q.text.toLowerCase().includes('select all') && <p className="hint">Select all that apply.</p>}

      {q.options.map((opt, i) => (
        <label key={i} className={optionClass(i)}>
          <input type={multi ? 'checkbox' : 'radio'} name="option" checked={selected.includes(i)}
            disabled={!!feedback} onChange={() => pick(i)} /> {opt}
        </label>
      ))}

      {feedback && (
        <div className={`feedback ${feedback.is_correct ? 'ok' : 'bad'}`}>
          <strong>{feedback.is_correct ? '✓ Correct' : '✗ Not quite'}</strong>
          <p>{feedback.explanation}</p>
          <button className="link" onClick={toggleFlag}>
            {flagged ? 'Flagged as wrong — undo' : 'This question looks wrong'}
          </button>
        </div>
      )}

      {error && <p className="error" role="alert">{error}</p>}
      <button onClick={next} disabled={busy.current || (!feedback && selected.length === 0)}>
        {feedback && idx + 1 >= quiz.items.length ? 'See results' : 'Next'}
      </button>
    </main>
  )
}
