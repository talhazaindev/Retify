import { useNavigate } from 'react-router-dom'
import { Zap, Database, Brain, LineChart, Shield, Sparkles } from 'lucide-react'

export default function HomePage() {
  const navigate = useNavigate()
  
  const handleLaunch = () => {
    navigate('/upload')
  }
  return (
    <div className="relative overflow-hidden bg-gradient-to-br from-black via-gray-900 to-black">
      <div className="absolute inset-0 bg-gradient-to-br from-orange-500/10 via-transparent to-orange-600/10 animate-pulse" />

      <div className="relative z-10 max-w-7xl mx-auto px-6 py-16">
        <div className="text-center mb-20 pt-12">
          <div className="inline-flex items-center gap-2 px-4 py-2 bg-orange-500/20 border border-orange-500/50 rounded-full mb-8 animate-fade-in">
            <Sparkles className="w-4 h-4 text-orange-500" />
            <span className="text-orange-400 text-sm font-medium">Next-Gen Data Intelligence</span>
          </div>

          <h1 className="text-6xl md:text-7xl font-bold mb-6 bg-gradient-to-r from-orange-500 via-orange-600 to-amber-600 bg-clip-text text-transparent animate-slide-up">
            Retify
          </h1>

          <p className="text-xl md:text-2xl text-slate-200 mb-4 animate-slide-up" style={{ animationDelay: '0.1s' }}>
            Transform Chaos into Crystal-Clear Insights
          </p>

          <p className="text-slate-400 max-w-2xl mx-auto mb-12 text-lg animate-slide-up" style={{ animationDelay: '0.2s' }}>
            An intelligent LLM-powered pipeline that ingests any data format—messy CSVs, broken Excel files,
            PDFs, images, or unstructured text—and delivers unified, analytics-ready intelligence.
          </p>

          <button
            onClick={handleLaunch}
            className="group relative px-8 py-4 bg-gradient-to-r from-orange-600 to-amber-600 rounded-xl font-semibold text-white text-lg shadow-lg shadow-orange-600/40 hover:shadow-orange-600/60 transition-all duration-300 hover:scale-105 animate-slide-up"
            style={{ animationDelay: '0.3s' }}
          >
            <span className="relative z-10 flex items-center gap-2">
              Launch Pipeline
              <Zap className="w-5 h-5 group-hover:rotate-12 transition-transform" />
            </span>
            <div className="absolute inset-0 bg-gradient-to-r from-orange-500 to-amber-500 rounded-xl opacity-0 group-hover:opacity-100 transition-opacity blur" />
          </button>
        </div>

        <div className="grid md:grid-cols-3 gap-8 mb-20">
          <FeatureCard
            icon={<Database className="w-8 h-8" />}
            title="Universal Ingestion"
            description="CSV, Excel, PDF, images, JSON, SQL, APIs—any format, any source, perfectly unified."
            gradient="from-orange-600 to-amber-600"
            delay="0.4s"
          />

          <FeatureCard
            icon={<Brain className="w-8 h-8" />}
            title="LLM Intelligence"
            description="Advanced AI understands context, extracts meaning, and reconstructs schemas from chaos."
            gradient="from-orange-500 to-orange-600"
            delay="0.5s"
          />

          <FeatureCard
            icon={<Shield className="w-8 h-8" />}
            title="Smart Quality Control"
            description="Automatic detection, profiling, and fixing of data quality issues with AI-powered insights."
            gradient="from-amber-600 to-orange-600"
            delay="0.6s"
          />
        </div>

        <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-10 shadow-md animate-slide-up backdrop-blur-sm" style={{ animationDelay: '0.7s' }}>
          <h2 className="text-3xl font-bold text-white mb-8 flex items-center gap-3">
            <LineChart className="w-8 h-8 text-orange-500" />
            The Complete Pipeline
          </h2>

          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            <PipelineStep
              number="01"
              title="Multi-Format Ingestion"
              items={["CSV & Excel", "PDF & Images", "SQL & APIs", "ERP Systems"]}
            />

            <PipelineStep
              number="02"
              title="Intelligent Extraction"
              items={["OCR Processing", "PDF Parsing", "Schema Detection", "Entity Recognition"]}
            />

            <PipelineStep
              number="03"
              title="Data Transformation"
              items={["Standardization", "Entity Matching", "Quality Profiling", "Anomaly Detection"]}
            />

            <PipelineStep
              number="04"
              title="Analytics Ready"
              items={["Unified Storage", "NLP Insights", "Trend Analysis", "Report Generation"]}
            />
          </div>
        </div>

      </div>
    </div>
  )
}

function FeatureCard({ icon, title, description, gradient, delay }) {
  return (
    <div
      className="group relative bg-gray-900/80 border border-gray-800/50 rounded-xl p-6 shadow-sm hover:shadow-md hover:border-orange-500/50 transition-all duration-300 hover:scale-105 animate-slide-up backdrop-blur-sm"
      style={{ animationDelay: delay }}
    >
      <div className={`inline-flex p-3 bg-gradient-to-br ${gradient} rounded-lg mb-4 group-hover:scale-110 transition-transform`}>
        <div className="text-white">{icon}</div>
      </div>
      <h3 className="text-xl font-semibold text-white mb-2">{title}</h3>
      <p className="text-gray-300">{description}</p>
    </div>
  )
}

function PipelineStep({ number, title, items }) {
  return (
    <div className="relative">
      <div className="text-6xl font-bold text-orange-500/20 mb-2">{number}</div>
      <h4 className="text-lg font-semibold text-white mb-3">{title}</h4>
      <ul className="space-y-2">
        {items.map((item, idx) => (
          <li key={idx} className="text-gray-300 text-sm flex items-center gap-2">
            <div className="w-1.5 h-1.5 rounded-full bg-orange-500" />
            {item}
          </li>
        ))}
      </ul>
    </div>
  )
}


