import { Brain, Database, Sparkles, Zap, CheckCircle, Loader2, FileText, Settings } from 'lucide-react'
import { useEffect, useState } from 'react'

export default function ProcessingView({ jobStatus, onComplete }) {
  const [currentStep, setCurrentStep] = useState(0)
  const [stageProgress, setStageProgress] = useState(0)
  
  // Safety check: ensure jobStatus is an object with safe defaults
  const safeJobStatus = jobStatus || { 
    status: 'processing', 
    current_stage: 'extracting', 
    progress: 0 
  }

  // Map backend stages to frontend steps
  const stageToStepMap = {
    'extracting': 0,
    'standardizing': 1,
    'matching': 2,
    'storing': 3,
    'completed': 4
  }

  const steps = [
    {
      icon: <FileText className="w-6 h-6" />,
      label: 'Extracting Data',
      description: 'Reading and parsing file contents',
      color: 'from-cyan-600 to-blue-600',
      stage: 'extracting'
    },
    {
      icon: <Sparkles className="w-6 h-6" />,
      label: 'Standardizing',
      description: 'Normalizing formats and cleaning values with AI',
      color: 'from-blue-600 to-indigo-600',
      stage: 'standardizing'
    },
    {
      icon: <Zap className="w-6 h-6" />,
      label: 'Quality Fixes',
      description: 'Applying intelligent fixes to data issues',
      color: 'from-indigo-600 to-pink-600',
      stage: 'standardizing' // Quality fixes happen during standardizing stage
    },
    {
      icon: <Brain className="w-6 h-6" />,
      label: 'Entity Matching',
      description: 'Identifying and merging duplicate entities',
      color: 'from-pink-600 to-purple-600',
      stage: 'matching'
    },
    {
      icon: <Database className="w-6 h-6" />,
      label: 'Storing',
      description: 'Saving processed data to warehouse',
      color: 'from-purple-600 to-indigo-600',
      stage: 'storing'
    }
  ]

  useEffect(() => {
    // Update step based on job stage and progress
    if (safeJobStatus?.current_stage) {
      try {
        const stage = safeJobStatus.current_stage.toLowerCase()
        const stepIndex = stageToStepMap[stage] ?? 0
        setCurrentStep(stepIndex)
        
        // Calculate stage-specific progress
        if (safeJobStatus.progress !== undefined && safeJobStatus.progress !== null) {
          // Map overall progress to stage progress
          const progressRanges = {
            'extracting': [0, 20],
            'standardizing': [20, 60],
            'matching': [60, 80],
            'storing': [80, 100]
          }
          
          const range = progressRanges[stage] || [0, 100]
          const rangeDiff = range[1] - range[0]
          // Prevent division by zero
          if (rangeDiff > 0) {
            const stageProgressValue = ((safeJobStatus.progress - range[0]) / rangeDiff) * 100
            setStageProgress(Math.max(0, Math.min(100, stageProgressValue)))
          } else {
            setStageProgress(0)
          }
        }
      } catch (error) {
        console.error('Error updating processing step:', error)
        // Fallback to safe defaults
        setCurrentStep(0)
        setStageProgress(0)
      }
    } else if (safeJobStatus?.progress !== undefined && safeJobStatus.progress !== null) {
      try {
        // Fallback: use progress percentage
        const progressStep = Math.floor((safeJobStatus.progress / 100) * steps.length)
        setCurrentStep(Math.min(progressStep, steps.length - 1))
        const stepProgress = safeJobStatus.progress % (100 / steps.length) * steps.length
        setStageProgress(Math.max(0, Math.min(100, stepProgress)))
      } catch (error) {
        console.error('Error calculating progress:', error)
        setCurrentStep(0)
        setStageProgress(0)
      }
    } else {
      // Auto-advance steps if no job status (demo mode)
      const interval = setInterval(() => {
        setCurrentStep(prev => {
          if (prev < steps.length - 1) {
            return prev + 1
          }
          return prev
        })
        setStageProgress(prev => {
          if (prev >= 100) return 0
          return prev + 10
        })
      }, 800)

      return () => clearInterval(interval)
    }
  }, [jobStatus])

  const getStageDescription = () => {
    try {
      if (safeJobStatus?.current_stage) {
        const stage = safeJobStatus.current_stage.toLowerCase()
        const descriptions = {
          'extracting': 'Reading and parsing your file...',
          'standardizing': 'Normalizing data formats with AI...',
          'matching': 'Matching entities and creating golden records...',
          'storing': 'Saving processed data to warehouse...',
          'completed': 'Processing complete!'
        }
        return descriptions[stage] || 'Processing your data...'
      }
    } catch (error) {
      console.error('Error getting stage description:', error)
    }
    return 'Transforming your data with intelligent processing'
  }

  return (
    <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-12 shadow-sm backdrop-blur-sm">
      <div className="text-center mb-12">
        <div className="inline-flex items-center gap-2 px-4 py-2 bg-orange-500/20 border border-orange-500/50 rounded-full mb-4 animate-pulse">
          <Loader2 className="w-4 h-4 text-orange-500 animate-spin" />
          <span className="text-orange-400 text-sm font-medium">Processing Active</span>
        </div>
        <h3 className="text-3xl font-bold text-white mb-2">AI Pipeline Running</h3>
        <p className="text-gray-300 mb-2">
          {getStageDescription()}
        </p>
        {safeJobStatus?.progress !== undefined && safeJobStatus.progress !== null && (
          <div className="mt-4">
            <div className="w-full max-w-md mx-auto bg-gray-800 rounded-full h-3 overflow-hidden">
              <div 
                className="h-full bg-gradient-to-r from-orange-600 to-amber-600 transition-all duration-500 ease-out relative"
                style={{ width: `${Math.max(0, Math.min(100, safeJobStatus.progress))}%` }}
              >
                <div className="absolute inset-0 bg-white/20 animate-shimmer" />
              </div>
            </div>
            <p className="text-orange-500 font-semibold mt-2 text-sm">
              {Math.max(0, Math.min(100, safeJobStatus.progress))}% Complete
            </p>
          </div>
        )}
      </div>

      <div className="max-w-3xl mx-auto">
        <div className="space-y-6">
          {steps.map((step, idx) => {
            const isCompleted = idx < currentStep
            const isActive = idx === currentStep
            const isPending = idx > currentStep

            return (
              <div
                key={idx}
                className={`relative flex items-start gap-4 transition-all duration-500 ${
                  isPending ? 'opacity-40' : 'opacity-100'
                }`}
              >
                <div className="relative">
                  <div
                    className={`w-12 h-12 rounded-xl flex items-center justify-center transition-all ${
                      isCompleted
                        ? 'bg-gradient-to-br from-green-600 to-emerald-600'
                        : isActive
                        ? `bg-gradient-to-br ${step.color} animate-pulse`
                        : 'bg-slate-200 border border-slate-300'
                    }`}
                  >
                    {isCompleted ? (
                      <CheckCircle className="w-6 h-6 text-white" />
                    ) : (
                      <div className="text-white">{step.icon}</div>
                    )}
                  </div>
                  {idx < steps.length - 1 && (
                    <div
                      className={`absolute left-6 top-12 w-0.5 h-12 transition-all duration-500 ${
                        isCompleted ? 'bg-gradient-to-b from-green-600 to-emerald-600' : 'bg-slate-300'
                      }`}
                    />
                  )}
                </div>

                <div className="flex-1 pt-2">
                  <h4
                    className={`text-lg font-semibold mb-1 ${
                      isActive ? 'text-orange-500' : isCompleted ? 'text-white' : 'text-gray-500'
                    }`}
                  >
                    {step.label}
                  </h4>
                  <p
                    className={`text-sm ${
                      isActive ? 'text-orange-400' : isCompleted ? 'text-gray-300' : 'text-gray-500'
                    }`}
                  >
                    {step.description}
                  </p>
                  {isActive && (
                    <div className="mt-3 space-y-2">
                      <div className="h-1.5 bg-gray-700 rounded-full overflow-hidden">
                        <div 
                          className="h-full bg-gradient-to-r from-orange-600 to-amber-600 transition-all duration-500 relative"
                          style={{ width: `${stageProgress}%` }}
                        >
                          <div className="absolute inset-0 bg-white/30 animate-shimmer" />
                        </div>
                      </div>
                      <p className="text-xs text-orange-400/70">
                        {Math.round(stageProgress)}% of this stage
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>

        <div className="mt-12 p-6 bg-gradient-to-br from-orange-500/10 to-amber-500/10 border border-orange-500/30 rounded-xl backdrop-blur-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="p-2 bg-orange-500/20 rounded-lg">
              <Brain className="w-5 h-5 text-orange-500 animate-pulse" />
            </div>
            <h4 className="text-white font-semibold">LLM Intelligence Active</h4>
          </div>
          <p className="text-sm text-gray-300 leading-relaxed mb-3">
            Using advanced AI models to understand context, extract semantic meaning,
            and make intelligent decisions about data transformation and quality enhancement.
          </p>
          <div className="flex flex-wrap gap-2 mt-4">
            <span className="px-2 py-1 bg-orange-500/20 text-orange-400 text-xs rounded-md border border-orange-500/30">
              Schema Detection
            </span>
            <span className="px-2 py-1 bg-orange-500/20 text-orange-400 text-xs rounded-md border border-orange-500/30">
              Value Cleaning
            </span>
            <span className="px-2 py-1 bg-orange-500/20 text-orange-400 text-xs rounded-md border border-orange-500/30">
              Format Normalization
            </span>
            <span className="px-2 py-1 bg-orange-500/20 text-orange-400 text-xs rounded-md border border-orange-500/30">
              Type Conversion
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}

