import { useNavigate } from 'react-router-dom'
import { Upload, Database, Brain, BarChart3, Shield, Zap } from 'lucide-react'

function LandingPage() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen bg-gradient-to-br from-indigo-50 via-white to-purple-50">
      {/* Header */}
      <header className="bg-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <div className="w-10 h-10 bg-gradient-to-br from-indigo-600 to-purple-600 rounded-lg flex items-center justify-center">
                <Database className="w-6 h-6 text-white" />
              </div>
              <span className="text-2xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
                Retify
              </span>
            </div>
            <button
              onClick={() => navigate('/dashboard')}
              className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
            >
              Launch App
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <div className="text-center">
          <h1 className="text-5xl md:text-6xl font-bold text-gray-900 mb-6">
            Unify Your Retail Data
            <span className="block text-transparent bg-clip-text bg-gradient-to-r from-indigo-600 to-purple-600">
              with AI-Powered Intelligence
            </span>
          </h1>
          <p className="text-xl text-gray-600 mb-8 max-w-3xl mx-auto">
            Transform messy, multi-format retail data into clean, unified insights.
            From CSV to PDFs, from receipts to ERP logs—Retify handles it all.
          </p>
          <div className="flex gap-4 justify-center">
            <button
              onClick={() => navigate('/dashboard')}
              className="px-8 py-3 bg-indigo-600 text-white rounded-lg text-lg font-semibold hover:bg-indigo-700 transition-colors shadow-lg"
            >
              Get Started
            </button>
            <button
              onClick={() => navigate('/dashboard')}
              className="px-8 py-3 bg-white text-indigo-600 rounded-lg text-lg font-semibold hover:bg-gray-50 transition-colors border-2 border-indigo-600"
            >
              View Demo
            </button>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <h2 className="text-3xl font-bold text-center text-gray-900 mb-12">
          Powerful Features
        </h2>
        <div className="grid md:grid-cols-3 gap-8">
          <FeatureCard
            icon={<Upload className="w-8 h-8" />}
            title="Multi-Format Ingestion"
            description="Support for CSV, Excel, PDF, JSON, SQL, Images, and more. OCR for receipts and scanned documents."
          />
          <FeatureCard
            icon={<Brain className="w-8 h-8" />}
            title="AI Schema Detection"
            description="LLM-powered schema understanding automatically maps fields to canonical standards."
          />
          <FeatureCard
            icon={<Database className="w-8 h-8" />}
            title="Entity Matching"
            description="FAISS-based matching creates golden records for products, customers, stores, and vendors."
          />
          <FeatureCard
            icon={<BarChart3 className="w-8 h-8" />}
            title="Data Quality"
            description="Automatic profiling, outlier detection, and quality issue identification with LLM-powered fixes."
          />
          <FeatureCard
            icon={<Zap className="w-8 h-8" />}
            title="NLP Insights"
            description="Ask questions in natural language. Get SQL queries, results, and insights automatically generated."
          />
          <FeatureCard
            icon={<Shield className="w-8 h-8" />}
            title="Production Ready"
            description="Scalable architecture, job queues, progress tracking, and comprehensive error handling."
          />
        </div>
      </section>

      {/* CTA Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <div className="bg-gradient-to-r from-indigo-600 to-purple-600 rounded-2xl p-12 text-center text-white">
          <h2 className="text-3xl font-bold mb-4">Ready to Transform Your Data?</h2>
          <p className="text-xl mb-8 opacity-90">
            Start unifying your retail data today with Retify's powerful AI-driven platform.
          </p>
          <button
            onClick={() => navigate('/dashboard')}
            className="px-8 py-3 bg-white text-indigo-600 rounded-lg text-lg font-semibold hover:bg-gray-100 transition-colors"
          >
            Launch Retify
          </button>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-gray-900 text-white py-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <p className="text-gray-400">© 2024 Retify. Built with FastAPI, React, and AI.</p>
        </div>
      </footer>
    </div>
  )
}

function FeatureCard({ icon, title, description }) {
  return (
    <div className="bg-white p-6 rounded-xl shadow-lg card-hover">
      <div className="w-16 h-16 bg-indigo-100 rounded-lg flex items-center justify-center text-indigo-600 mb-4">
        {icon}
      </div>
      <h3 className="text-xl font-semibold text-gray-900 mb-2">{title}</h3>
      <p className="text-gray-600">{description}</p>
    </div>
  )
}

export default LandingPage

