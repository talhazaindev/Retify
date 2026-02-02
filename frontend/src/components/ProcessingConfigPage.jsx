import { useState, useEffect } from 'react'
import { Play, Zap, Sparkles, Brain, Database, CheckCircle, Package, Settings, FileCheck, AlertCircle } from 'lucide-react'

export default function ProcessingConfigPage({ selectedJobs, relationships, onStartProcessing, onBack }) {
  const [selectedPhase, setSelectedPhase] = useState('ultimate')
  const [selectedCategories, setSelectedCategories] = useState(['all'])
  const [isProcessing, setIsProcessing] = useState(false)

  const phases = [
    {
      id: 'phase1',
      name: 'Phase 1: Deterministic Fixes',
      description: 'Cross-file propagation, format harmonization, constraint validation',
      icon: <Zap className="w-5 h-5" />,
      color: 'from-blue-600 to-cyan-600',
      time: '2-3 sec',
      endpoint: '/api/jobs/process_with_categories'
    },
    {
      id: 'phase2',
      name: 'Phase 2: Statistical & ML Fixes',
      description: 'Contextual imputation, taxonomy correction, entity deduplication',
      icon: <Sparkles className="w-5 h-5" />,
      color: 'from-cyan-600 to-teal-600',
      time: '5-8 sec',
      endpoint: '/api/jobs/process_phase2'
    },
    {
      id: 'phase3',
      name: 'Phase 3: ML-Enhanced Cleaning',
      description: 'Anomaly detection, pattern learning, intelligent transformations',
      icon: <Brain className="w-5 h-5" />,
      color: 'from-teal-600 to-emerald-600',
      time: '8-12 sec',
      endpoint: '/api/jobs/process_phase3'
    },
    {
      id: 'phase4',
      name: 'Phase 4: Unified Dataset',
      description: 'Schema merging, data merging, conflict resolution, multi-format export',
      icon: <Package className="w-5 h-5" />,
      color: 'from-emerald-600 to-green-600',
      time: '5-8 sec',
      endpoint: '/api/jobs/process_phase4'
    },
    {
      id: 'phase5',
      name: 'Phase 5: Validation & Reporting',
      description: 'Quality validation, metrics calculation, comprehensive reports',
      icon: <FileCheck className="w-5 h-5" />,
      color: 'from-green-600 to-lime-600',
      time: '3-5 sec',
      endpoint: '/api/jobs/process_phase5'
    },
    {
      id: 'combined',
      name: 'Combined: Phase 1 + 2',
      description: 'Deterministic + Statistical fixes in sequence',
      icon: <Database className="w-5 h-5" />,
      color: 'from-indigo-600 to-purple-600',
      time: '8-12 sec',
      endpoint: '/api/jobs/process_combined'
    },
    {
      id: 'full',
      name: 'Full: Phase 1 + 2 + 3',
      description: 'Complete data cleaning pipeline',
      icon: <Settings className="w-5 h-5" />,
      color: 'from-purple-600 to-pink-600',
      time: '15-25 sec',
      endpoint: '/api/jobs/process_full'
    },
    {
      id: 'complete',
      name: 'Complete: Phase 1 + 2 + 3 + 4',
      description: 'Full cleaning + unified dataset creation',
      icon: <CheckCircle className="w-5 h-5" />,
      color: 'from-pink-600 to-rose-600',
      time: '20-35 sec',
      endpoint: '/api/jobs/process_complete'
    },
    {
      id: 'ultimate',
      name: 'Ultimate: All 5 Phases',
      description: 'Complete pipeline with validation & reporting',
      icon: <Sparkles className="w-5 h-5" />,
      color: 'from-orange-600 to-amber-600',
      time: '25-40 sec',
      endpoint: '/api/jobs/process_ultimate',
      recommended: true
    }
  ]

  const categories = [
    { id: 'all', name: 'All Issues', description: 'Fix all detected issues' },
    { id: 'schema', name: 'Schema Issues', description: 'Type mismatches, structure problems' },
    { id: 'compliance', name: 'Compliance Issues', description: 'GDPR, HIPAA, data privacy' },
    { id: 'profiling', name: 'Profiling Issues', description: 'Data quality, statistical anomalies' },
    { id: 'normalization', name: 'Normalization Issues', description: 'Format inconsistencies' },
    { id: 'domain', name: 'Domain Issues', description: 'Business rule violations' },
    { id: 'entity_resolution', name: 'Entity Resolution', description: 'Duplicate entities' },
    { id: 'pattern', name: 'Pattern Issues', description: 'Format patterns, sequences' },
    { id: 'constraint', name: 'Constraint Issues', description: 'Referential integrity' }
  ]

  const handleCategoryToggle = (categoryId) => {
    if (categoryId === 'all') {
      setSelectedCategories(['all'])
    } else {
      const newCategories = selectedCategories.includes('all')
        ? [categoryId]
        : selectedCategories.includes(categoryId)
          ? selectedCategories.filter(c => c !== categoryId)
          : [...selectedCategories, categoryId]
      
      setSelectedCategories(newCategories.length === 0 ? ['all'] : newCategories)
    }
  }

  const handleStartProcessing = async () => {
    setIsProcessing(true)
    const selectedPhaseData = phases.find(p => p.id === selectedPhase)
    
    await onStartProcessing({
      phase: selectedPhase,
      endpoint: selectedPhaseData.endpoint,
      categories: selectedCategories,
      jobIds: selectedJobs.map(j => j.id)
    })
  }

  const selectedPhaseData = phases.find(p => p.id === selectedPhase)

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-900 via-gray-800 to-gray-900 p-8">
      <div className="max-w-7xl mx-auto">
        <div className="mb-8">
          <button
            onClick={onBack}
            className="text-gray-400 hover:text-white transition-colors mb-4"
          >
            ← Back to Relationships
          </button>
          <h1 className="text-4xl font-bold text-white mb-2">Configure Processing Pipeline</h1>
          <p className="text-gray-400">
            Select processing phase and issue categories for {selectedJobs.length} dataset(s) with {relationships.length} relationship(s)
          </p>
        </div>

        {selectedJobs.length < 2 && (
          <div className="mb-6 p-4 bg-yellow-500/10 border border-yellow-500/30 rounded-xl flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-yellow-500 flex-shrink-0 mt-0.5" />
            <div>
              <h4 className="text-yellow-500 font-semibold mb-1">Note</h4>
              <p className="text-yellow-300/80 text-sm">
                Phase 4 (Unified Dataset) and Phase 5 (Validation) require at least 2 datasets. 
                Individual phases (1, 2, 3) can work with a single dataset.
              </p>
            </div>
          </div>
        )}

        <div className="grid lg:grid-cols-2 gap-8 mb-8">
          <div>
            <h2 className="text-2xl font-bold text-white mb-4 flex items-center gap-2">
              <Settings className="w-6 h-6 text-orange-500" />
              Select Processing Phase
            </h2>
            
            <div className="space-y-3">
              {phases.map((phase) => (
                <button
                  key={phase.id}
                  onClick={() => setSelectedPhase(phase.id)}
                  disabled={isProcessing || (selectedJobs.length < 2 && (phase.id === 'phase4' || phase.id === 'phase5' || phase.id === 'complete' || phase.id === 'ultimate'))}
                  className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                    selectedPhase === phase.id
                      ? `border-orange-500 bg-gradient-to-br ${phase.color} bg-opacity-20`
                      : 'border-gray-700 bg-gray-800/50 hover:border-gray-600'
                  } ${(isProcessing || (selectedJobs.length < 2 && (phase.id === 'phase4' || phase.id === 'phase5' || phase.id === 'complete' || phase.id === 'ultimate'))) ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'} relative`}
                >
                  {phase.recommended && (
                    <div className="absolute -top-2 -right-2 px-2 py-1 bg-gradient-to-r from-orange-600 to-amber-600 text-white text-xs font-bold rounded-lg shadow-lg">
                      RECOMMENDED
                    </div>
                  )}
                  <div className="flex items-start gap-3">
                    <div className={`p-2 rounded-lg bg-gradient-to-br ${phase.color} text-white`}>
                      {phase.icon}
                    </div>
                    <div className="flex-1">
                      <h3 className="text-white font-semibold mb-1">{phase.name}</h3>
                      <p className="text-gray-400 text-sm mb-2">{phase.description}</p>
                      <div className="flex items-center gap-4 text-xs">
                        <span className="text-gray-500">⏱️ {phase.time}</span>
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <h2 className="text-2xl font-bold text-white mb-4 flex items-center gap-2">
              <CheckCircle className="w-6 h-6 text-orange-500" />
              Select Issue Categories
            </h2>
            
            <div className="space-y-3">
              {categories.map((category) => (
                <button
                  key={category.id}
                  onClick={() => handleCategoryToggle(category.id)}
                  disabled={isProcessing}
                  className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                    selectedCategories.includes(category.id) || selectedCategories.includes('all')
                      ? 'border-orange-500 bg-orange-500/10'
                      : 'border-gray-700 bg-gray-800/50 hover:border-gray-600'
                  } ${isProcessing ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}
                >
                  <div className="flex items-start gap-3">
                    <div className={`w-5 h-5 rounded border-2 flex items-center justify-center flex-shrink-0 mt-0.5 ${
                      selectedCategories.includes(category.id) || selectedCategories.includes('all')
                        ? 'border-orange-500 bg-orange-500'
                        : 'border-gray-600'
                    }`}>
                      {(selectedCategories.includes(category.id) || selectedCategories.includes('all')) && (
                        <CheckCircle className="w-4 h-4 text-white" />
                      )}
                    </div>
                    <div className="flex-1">
                      <h3 className="text-white font-semibold mb-1">{category.name}</h3>
                      <p className="text-gray-400 text-sm">{category.description}</p>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="bg-gradient-to-br from-gray-800/50 to-gray-900/50 border border-gray-700 rounded-2xl p-6 mb-8">
          <h3 className="text-xl font-bold text-white mb-4">Processing Summary</h3>
          <div className="grid md:grid-cols-4 gap-4 mb-6">
            <div className="bg-gray-800/50 rounded-xl p-4">
              <p className="text-gray-400 text-sm mb-1">Datasets</p>
              <p className="text-2xl font-bold text-white">{selectedJobs.length}</p>
            </div>
            <div className="bg-gray-800/50 rounded-xl p-4">
              <p className="text-gray-400 text-sm mb-1">Relationships</p>
              <p className="text-2xl font-bold text-white">{relationships.length}</p>
            </div>
            <div className="bg-gray-800/50 rounded-xl p-4">
              <p className="text-gray-400 text-sm mb-1">Categories</p>
              <p className="text-2xl font-bold text-white">
                {selectedCategories.includes('all') ? 'All' : selectedCategories.length}
              </p>
            </div>
            <div className="bg-gray-800/50 rounded-xl p-4">
              <p className="text-gray-400 text-sm mb-1">Est. Time</p>
              <p className="text-2xl font-bold text-white">{selectedPhaseData?.time}</p>
            </div>
          </div>

          {selectedPhaseData && (
            <div className={`p-4 rounded-xl bg-gradient-to-br ${selectedPhaseData.color} bg-opacity-10 border-2 border-opacity-30`}
                 style={{ borderColor: 'currentColor' }}>
              <div className="flex items-start gap-3">
                <div className={`p-2 rounded-lg bg-gradient-to-br ${selectedPhaseData.color} text-white`}>
                  {selectedPhaseData.icon}
                </div>
                <div>
                  <h4 className="text-white font-semibold mb-1">{selectedPhaseData.name}</h4>
                  <p className="text-gray-300 text-sm">{selectedPhaseData.description}</p>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="flex justify-center gap-4">
          <button
            onClick={onBack}
            disabled={isProcessing}
            className="px-8 py-4 bg-gray-800 hover:bg-gray-700 border border-gray-700 rounded-xl font-semibold text-white transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Cancel
          </button>
          <button
            onClick={handleStartProcessing}
            disabled={isProcessing || selectedJobs.length === 0 || (selectedJobs.length < 2 && ['phase4', 'phase5', 'complete', 'ultimate'].includes(selectedPhase))}
            className="px-12 py-4 bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-700 hover:to-amber-700 rounded-xl font-semibold text-white transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-3 shadow-lg shadow-orange-600/30"
          >
            {isProcessing ? (
              <>
                <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white" />
                Processing...
              </>
            ) : (
              <>
                <Play className="w-5 h-5" />
                Start Processing
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  )
}

