import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { createSession, getProfile } from '../api'

function readPdf(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).split(',')[1] ?? '')
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}

export default function NewSession() {
  const navigate = useNavigate()
  const [job, setJob] = useState('')
  const [profile, setProfile] = useState('')
  const [pdf, setPdf] = useState<File | null>(null)
  const [savedPdf, setSavedPdf] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getProfile().then(p => {
      setProfile(p.text ?? '')
      setSavedPdf(p.has_pdf)
    }).catch(() => {})
  }, [])

  async function analyze() {
    setBusy(true)
    setError('')
    try {
      const session = await createSession({
        job_text: job,
        profile_text: pdf ? null : profile,
        profile_pdf_b64: pdf ? await readPdf(pdf) : null,
      })
      navigate(`/sessions/${session.id}`)
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <main>
      <p><Link to="/">← Home</Link></p>
      <h1>New prep session</h1>

      <label htmlFor="job">Job description</label>
      <textarea id="job" rows={12} value={job} onChange={e => setJob(e.target.value)}
        placeholder="Paste the job posting text from LinkedIn (or anywhere)" />

      <label htmlFor="profile">Your profile</label>
      <textarea id="profile" rows={8} value={profile} onChange={e => setProfile(e.target.value)}
        disabled={!!pdf} placeholder="Paste your profile text, or upload the PDF below" />

      <label htmlFor="pdf">…or upload your LinkedIn PDF (Profile → More → Save to PDF)</label>
      <input id="pdf" type="file" accept="application/pdf" onChange={e => setPdf(e.target.files?.[0] ?? null)} />
      {!pdf && !profile.trim() && savedPdf && <p className="hint">Your saved PDF profile will be used.</p>}

      {error && <p className="error" role="alert">{error}</p>}
      <button onClick={analyze} disabled={busy || !job.trim()}>{busy ? 'Analyzing…' : 'Analyze'}</button>
    </main>
  )
}
