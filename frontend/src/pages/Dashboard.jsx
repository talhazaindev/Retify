import { useState, useEffect } from 'react'
import { Routes, Route, Link, useLocation } from 'react-router-dom'
import { Upload, List, Database, MessageSquare, Settings } from 'lucide-react'
import UploadPage from '../components/UploadPage'
import JobsList from '../components/JobsList'
import InsightsChat from '../components/InsightsChat'
import SchemaReview from '../components/SchemaReview'

function Dashboard() {
  const location = useLocation()
  const [activeTab, setActiveTab] = useState('upload')

  useEffect(() => {
    const path = location.pathname.split('/').pop() || 'upload'
    setActiveTab(path)
  }, [location])

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Sidebar */}
      <div className="fixed left-0 top-0 h-full w-64 bg-white shadow-lg">
        <div className="p-6 border-b">
          <div className="flex items-center space-x-2">
            <div className="w-10 h-10 bg-gradient-to-br from-indigo-600 to-purple-600 rounded-lg flex items-center justify-center">
              <Database className="w-6 h-6 text-white" />
            </div>
            <span className="text-xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
              Retify
            </span>
          </div>
        </div>
        <nav className="p-4 space-y-2">
          <NavLink
            to="/dashboard/upload"
            icon={<Upload className="w-5 h-5" />}
            label="Upload"
            active={activeTab === 'upload'}
          />
          <NavLink
            to="/dashboard/jobs"
            icon={<List className="w-5 h-5" />}
            label="Jobs"
            active={activeTab === 'jobs'}
          />
          <NavLink
            to="/dashboard/schema"
            icon={<Database className="w-5 h-5" />}
            label="Schema Review"
            active={activeTab === 'schema'}
          />
          <NavLink
            to="/dashboard/insights"
            icon={<MessageSquare className="w-5 h-5" />}
            label="Insights"
            active={activeTab === 'insights'}
          />
        </nav>
      </div>

      {/* Main Content */}
      <div className="ml-64 p-8 bg-gradient-to-br from-gray-50 via-indigo-50/30 to-purple-50/30 min-h-screen">
        <Routes>
          <Route path="upload" element={<UploadPage />} />
          <Route path="jobs" element={<JobsList />} />
          <Route path="schema" element={<SchemaReview />} />
          <Route path="insights" element={<InsightsChat />} />
          <Route path="*" element={<UploadPage />} />
        </Routes>
      </div>
    </div>
  )
}

function NavLink({ to, icon, label, active }) {
  return (
    <Link
      to={to}
      className={`flex items-center space-x-3 px-4 py-3 rounded-lg transition-colors ${
        active
          ? 'bg-indigo-50 text-indigo-600 font-semibold'
          : 'text-gray-700 hover:bg-gray-50'
      }`}
    >
      {icon}
      <span>{label}</span>
    </Link>
  )
}

export default Dashboard

