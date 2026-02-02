import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import HomePage from './pages/HomePage'
import PipelinePage from './pages/PipelinePage'

function App() {
  return (
    <BrowserRouter>
    <div className="min-h-screen bg-gradient-to-br from-black via-gray-900 to-black">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/upload" element={<PipelinePage initialStage="upload" />} />
          <Route path="/diagnosis" element={<PipelinePage initialStage="diagnosis" />} />
          <Route path="/relationships" element={<PipelinePage initialStage="relationships" />} />
          <Route path="/config" element={<PipelinePage initialStage="processing_config" />} />
          <Route path="/fix-review" element={<PipelinePage initialStage="fix_review" />} />
          <Route path="/preview" element={<PipelinePage initialStage="preview_processing" />} />
          <Route path="/processing" element={<PipelinePage initialStage="processing" />} />
          <Route path="/results" element={<PipelinePage initialStage="results" />} />
          <Route path="/quality" element={<PipelinePage initialStage="quality_results" />} />
          <Route path="/download" element={<PipelinePage initialStage="download" />} />
          {/* Legacy route for backward compatibility */}
          <Route path="/pipeline" element={<Navigate to="/upload" replace />} />
          {/* Catch all - redirect to home */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
    </div>
    </BrowserRouter>
  )
}

export default App
