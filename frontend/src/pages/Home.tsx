import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listSessions, type SessionSummary } from '../api'

const day = (iso: string) => new Date(iso).toLocaleDateString()

export default function Home() {
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => { listSessions().then(setSessions).catch(e => setError(e.message)) }, [])

  return (
    <main>
      <h1>Intervue</h1>
      <p><Link to="/new">+ New prep session</Link></p>
      {error && <p className="error">{error}</p>}
      {sessions?.length === 0 && <p className="hint">No prep sessions yet.</p>}
      {sessions?.map(s => (
        <section key={s.id}>
          <h2>
            <Link to={`/sessions/${s.id}`}>{s.title}{s.company ? ` — ${s.company}` : ''}</Link>{' '}
            <small>{day(s.created_at)}</small>
          </h2>
          <ul className="history">
            {s.quizzes.map(q => (
              <li key={q.id}>
                <Link to={q.completed_at ? `/quizzes/${q.id}/results` : `/quizzes/${q.id}`}>
                  {q.retake_of ? 'Retake' : 'Quiz'} · {day(q.created_at)}
                </Link>{' · '}
                {q.completed_at ? `${q.score.correct} / ${q.score.total}` : 'in progress'}
              </li>
            ))}
            {s.quizzes.length === 0 && <li className="hint">No quizzes yet — open the job to generate one.</li>}
          </ul>
        </section>
      ))}
    </main>
  )
}
