import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import NewSession from './pages/NewSession'
import Review from './pages/Review'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<main><h1>Intervue</h1><Link to="/new">New prep session</Link></main>} />
        <Route path="/new" element={<NewSession />} />
        <Route path="/sessions/:id" element={<Review />} />
      </Routes>
    </BrowserRouter>
  )
}
