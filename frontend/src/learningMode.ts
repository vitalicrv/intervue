import { useState } from 'react'

const KEY = 'intervue.learningMode'

export function useLearningMode(): [boolean, (v: boolean) => void] {
  const [on, setOn] = useState(() => localStorage.getItem(KEY) !== 'false')
  const set = (v: boolean) => {
    localStorage.setItem(KEY, String(v))
    setOn(v)
  }
  return [on, set]
}
