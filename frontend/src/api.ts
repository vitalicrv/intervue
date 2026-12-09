export type Kind = 'gap' | 'matched'

export interface Skill { name: string; kind: Kind }

export interface SessionOut {
  id: number
  title: string
  company: string | null
  seniority: string
  skills: Skill[]
  created_at: string
}

export interface SkillScore { skill: string; kind: Kind; correct: number; total: number }
export interface Score { correct: number; total: number; per_skill: SkillScore[] }

export interface QuizSummary {
  id: number
  retake_of: number | null
  created_at: string
  completed_at: string | null
  score: Score
}

export interface SessionSummary extends SessionOut { quizzes: QuizSummary[] }

export interface Question {
  id: number
  flagged: boolean
  skill: string
  kind: Kind
  text: string
  options: string[]
  correct: number[]
  explanation: string
}

export interface Answer { selected: number[]; is_correct: boolean }
export interface QuizItem { question: Question; answer: Answer | null }

export interface QuizOut {
  id: number
  session_id: number
  retake_of: number | null
  created_at: string
  completed_at: string | null
  items: QuizItem[]
  score: Score
}

export interface AnswerResult { is_correct: boolean; correct: number[]; explanation: string }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail
      : Array.isArray(detail) ? detail.map((d: { msg: string }) => d.msg).join('; ')
      : `Request failed (${res.status})`
    throw new ApiError(res.status, message)
  }
  return data as T
}

export const getProfile = () => request<{ text: string | null; has_pdf: boolean }>('GET', '/profile')
export const createSession = (body: { job_text: string; profile_text?: string | null; profile_pdf_b64?: string | null }) =>
  request<SessionOut>('POST', '/sessions', body)
export const listSessions = () => request<SessionSummary[]>('GET', '/sessions')
export const getSession = (id: number) => request<SessionOut>('GET', `/sessions/${id}`)
export const putSkills = (id: number, skills: Skill[]) => request<SessionOut>('PUT', `/sessions/${id}/skills`, { skills })
export const createQuiz = (sessionId: number, skills: Skill[], gapRatio: number) =>
  request<QuizOut>('POST', `/sessions/${sessionId}/quizzes`, { skills, gap_ratio: gapRatio })
export const getQuiz = (id: number) => request<QuizOut>('GET', `/quizzes/${id}`)
export const submitAnswer = (quizId: number, questionId: number, selected: number[]) =>
  request<AnswerResult>('POST', `/quizzes/${quizId}/answers`, { question_id: questionId, selected })
export const setFlag = (questionId: number, flagged: boolean) =>
  request<{ flagged: boolean }>('PUT', `/questions/${questionId}/flag`, { flagged })
export const retake = (quizId: number) => request<QuizOut>('POST', `/quizzes/${quizId}/retake`)

export const ciProof: number = "not a number"
