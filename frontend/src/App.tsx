import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import Workspace from './pages/Workspace'
import ExperimentView from './pages/ExperimentView'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Workspace />} />
          {/* Tool Revision Matrix item 6 */}
          <Route path="experiment" element={<ExperimentView />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
