import { useState } from 'react'

export default function CiProof({ on }: { on: boolean }) {
  if (on) {
    useState(0)
  }
  return null
}
