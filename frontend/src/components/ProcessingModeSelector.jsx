import { useState } from 'react'
import { FileText, Files, Database, ArrowRight } from 'lucide-react'

export default function ProcessingModeSelector({ 
  uploadedFiles = [], 
  onModeSelect 
}) {
  const [selectedMode, setSelectedMode] = useState(null)

  const modes = [
    {
      id: 'single',
      name: 'Single File Processing',
      description: 'Process each file individually with its own fixes',
      icon: <FileText className="w-8 h-8" />,
      color: 'from-blue-600 to-indigo-600',
      available: uploadedFiles.length > 0
    },
    {
      id: 'unified',
      name: 'Unified Dataset Processing',
      description: 'Merge multiple files into a single unified dataset',
      icon: <Files className="w-8 h-8" />,
      color: 'from-orange-600 to-amber-600',
      available: uploadedFiles.length > 1
    }
  ]

  const handleModeSelect = (modeId) => {
    setSelectedMode(modeId)
    if (onModeSelect) {
      onModeSelect(modeId)
    }
  }

  return (
    <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-8 shadow-sm backdrop-blur-sm">
      <div className="mb-6">
        <h3 className="text-2xl font-bold text-white mb-2">Select Processing Mode</h3>
        <p className="text-gray-400 text-sm">
          Choose how you want to process your {uploadedFiles.length} file{uploadedFiles.length !== 1 ? 's' : ''}
        </p>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        {modes.map((mode) => {
          const isSelected = selectedMode === mode.id
          const isDisabled = !mode.available

          return (
            <button
              key={mode.id}
              onClick={() => !isDisabled && handleModeSelect(mode.id)}
              disabled={isDisabled}
              className={`relative p-6 rounded-xl border-2 transition-all duration-300 text-left ${
                isSelected
                  ? `bg-gradient-to-br ${mode.color} border-transparent shadow-lg shadow-orange-500/30`
                  : isDisabled
                  ? 'bg-gray-800/30 border-gray-700/30 opacity-50 cursor-not-allowed'
                  : 'bg-gray-800/50 border-gray-700/50 hover:border-orange-500/50 hover:bg-gray-800/70'
              }`}
            >
              {isDisabled && (
                <div className="absolute top-2 right-2 px-2 py-1 bg-gray-900/80 text-gray-500 text-xs rounded border border-gray-700/50">
                  Requires {mode.id === 'unified' ? '2+' : '1+'} files
                </div>
              )}

              <div className={`inline-flex p-3 rounded-lg mb-4 ${
                isSelected ? 'bg-white/20' : 'bg-gray-700/50'
              }`}>
                <div className={isSelected ? 'text-white' : 'text-gray-400'}>
                  {mode.icon}
                </div>
              </div>

              <h4 className={`text-lg font-semibold mb-2 ${
                isSelected ? 'text-white' : 'text-white'
              }`}>
                {mode.name}
              </h4>

              <p className={`text-sm ${
                isSelected ? 'text-white/80' : 'text-gray-400'
              }`}>
                {mode.description}
              </p>

              {isSelected && (
                <div className="mt-4 flex items-center gap-2 text-white/90">
                  <span className="text-sm font-medium">Selected</span>
                  <ArrowRight className="w-4 h-4" />
                </div>
              )}
            </button>
          )
        })}
      </div>

      {selectedMode === 'unified' && (
        <div className="mt-6 p-4 bg-orange-500/10 border border-orange-500/30 rounded-xl">
          <div className="flex items-start gap-3">
            <Database className="w-5 h-5 text-orange-400 flex-shrink-0 mt-0.5" />
            <div className="text-sm text-orange-300/90">
              <p className="font-semibold mb-1">Unified Processing Benefits:</p>
              <ul className="list-disc list-inside space-y-1 text-orange-300/70">
                <li>Merges all files into a single dataset</li>
                <li>Resolves field conflicts automatically</li>
                <li>Handles cross-file duplicates</li>
                <li>Creates a unified schema</li>
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

