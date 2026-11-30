import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { getQuiz, retake, setFlag, type Kind, type QuizOut } from '../api'

export default function Results() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const [quiz, setQuiz] = useState<QuizOut | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = () => getQuiz(id).then(setQuiz).catch(e => setError(e.message))
  useEffect(() => { load() }, [id])  // eslint-disable-line react-hooks/exhaustive-deps

  if (!quiz) return <main>{error ? <p className="error">{error}</p> : <p>Loading…</p>}</main>

  const wrong = quiz.items.filter(it => it.answer && !it.answer.is_correct)
  const canRetake = quiz.completed_at && wrong.some(it => !it.question.flagged)

  async function toggleFlag(questionId: number, flagged: boolean) {
    try {
      await setFlag(questionId, !flagged)
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function startRetake() {
    setBusy(true)
    try {
      navigate(`/quizzes/${(await retake(id)).id}`)
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  const skillTable = (kind: Kind, label: string) => {
    const rows = quiz.score.per_skill.filter(s => s.kind === kind)
    if (!rows.length) return null
    return (
      <>
        <h3>{label}</h3>
        <table>
          <tbody>
            {rows.map(s => <tr key={s.skill}><td>{s.skill}</td><td>{s.correct} / {s.total}</td></tr>)}
          </tbody>
        </table>
      </>
    )
  }

  const letters = (idxs: number[], options: string[]) => idxs.map(i => options[i]).join('; ')

  return (
    <main>
      <p><Link to="/">← Home</Link></p>
      <h1>{quiz.retake_of ? 'Retake results' : 'Results'}</h1>
      {!quiz.completed_at && <p className="hint">This quiz isn't finished yet. <Link to={`/quizzes/${id}`}>Resume it</Link>.</p>}
      <p style={{ fontSize: '1.5rem' }}>{quiz.score.correct} / {quiz.score.total}</p>
      {quiz.items.some(it => it.question.flagged) && <p className="hint">Flagged questions are left out of the score.</p>}

      {skillTable('gap', 'Gaps')}
      {skillTable('matched', 'Matched')}

      <div>
        {canRetake && <button onClick={startRetake} disabled={busy}>Retake missed questions</button>}
        <button onClick={() => navigate(`/sessions/${quiz.session_id}`)}>New quiz for this job</button>
      </div>

      {error && <p className="error" role="alert">{error}</p>}

      {wrong.length > 0 && <h2>What you missed</h2>}
      {wrong.map(({ question: q, answer }) => (
        <div key={q.id} className="feedback bad">
          <p><strong>{q.text}</strong> <small>({q.skill})</small> {q.flagged && <span className="flagged">flagged</span>}</p>
          <p>Your answer: {letters(answer!.selected, q.options)}</p>
          <p>Correct: {letters(q.correct, q.options)}</p>
          <p>{q.explanation}</p>
          <button className="link" onClick={() => toggleFlag(q.id, q.flagged)}>
            {q.flagged ? 'Remove flag' : 'This question looks wrong'}
          </button>
        </div>
      ))}
    </main>
  )
}
