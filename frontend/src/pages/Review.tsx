import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { createQuiz, getSession, putSkills, type Kind, type SessionOut, type Skill } from '../api'
import { useLearningMode } from '../learningMode'

export default function Review() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const [session, setSession] = useState<SessionOut | null>(null)
  const [unticked, setUnticked] = useState<Set<string>>(new Set())
  const [ratio, setRatio] = useState(70)
  const [learning, setLearning] = useLearningMode()
  const [newName, setNewName] = useState('')
  const [newKind, setNewKind] = useState<Kind>('gap')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getSession(id).then(setSession).catch(e => setError(e.message))
  }, [id])

  async function save(skills: Skill[]) {
    setError('')
    try {
      setSession(await putSkills(id, skills))
      return true
    } catch (e) {
      setError((e as Error).message)
      return false
    }
  }

  const move = (name: string) => save(session!.skills.map(s =>
    s.name === name ? { ...s, kind: s.kind === 'gap' ? 'matched' : 'gap' } : s))

  async function add() {
    if (await save([...session!.skills, { name: newName.trim(), kind: newKind }])) setNewName('')
  }

  function toggle(name: string) {
    const next = new Set(unticked)
    if (next.has(name)) next.delete(name)
    else next.add(name)
    setUnticked(next)
  }

  async function generate() {
    setBusy(true)
    setError('')
    try {
      const quiz = await createQuiz(id, session!.skills.filter(s => !unticked.has(s.name)), ratio)
      navigate(`/quizzes/${quiz.id}`)
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  if (!session) return <main>{error ? <p className="error">{error}</p> : <p>Loading…</p>}</main>

  const ticked = session.skills.filter(s => !unticked.has(s.name))
  const group = (kind: Kind, label: string) => {
    const skills = session.skills.filter(s => s.kind === kind)
    return (
      <section>
        <h2>{label}</h2>
        {skills.length === 0 && <p className="hint">None.</p>}
        <ul className="skills">
          {skills.map(s => (
            <li key={s.name}>
              <label>
                <input type="checkbox" checked={!unticked.has(s.name)} onChange={() => toggle(s.name)} /> {s.name}
              </label>
              <button className="link" onClick={() => move(s.name)}>
                move to {kind === 'gap' ? 'matched' : 'gaps'}
              </button>
            </li>
          ))}
        </ul>
      </section>
    )
  }

  return (
    <main>
      <p><Link to="/">← Home</Link></p>
      <h1>{session.title}{session.company ? ` — ${session.company}` : ''} <small>({session.seniority})</small></h1>
      <p className="hint">Gaps are skills the job wants that your profile doesn't show. Fix any wrong labels before generating.</p>

      {group('gap', 'Gaps')}
      {group('matched', 'Matched')}
      {session.skills.length === 0 && <p className="hint">No required skills found — add some below.</p>}

      <div className="row">
        <input aria-label="New skill" placeholder="Add a skill" value={newName} onChange={e => setNewName(e.target.value)} />
        <select aria-label="New skill kind" value={newKind} onChange={e => setNewKind(e.target.value as Kind)}>
          <option value="gap">gap</option>
          <option value="matched">matched</option>
        </select>
        <button onClick={add} disabled={!newName.trim()}>Add</button>
      </div>

      <label htmlFor="ratio">Gaps vs matched: {ratio} / {100 - ratio}</label>
      <input id="ratio" type="range" min={0} max={100} step={5} value={ratio} onChange={e => setRatio(Number(e.target.value))} />

      <label className="inline">
        <input type="checkbox" checked={learning} onChange={e => setLearning(e.target.checked)} /> Learning mode (show the answer after each question)
      </label>

      {error && <p className="error" role="alert">{error}</p>}
      <button onClick={generate} disabled={busy || ticked.length === 0}>
        {busy ? 'Generating… this can take a minute' : 'Generate quiz'}
      </button>
    </main>
  )
}
