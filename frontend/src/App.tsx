import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import NewSession from './pages/NewSession'
import Quiz from './pages/Quiz'
import Results from './pages/Results'
import Review from './pages/Review'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<main><h1>Intervue</h1><Link to="/new">New prep session</Link></main>} />
        <Route path="/new" element={<NewSession />} />
        <Route path="/sessions/:id" element={<Review />} />
        <Route path="/quizzes/:id" element={<Quiz />} />
        <Route path="/quizzes/:id/results" element={<Results />} />
      </Routes>
    </BrowserRouter>
  )
}
