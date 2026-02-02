import { useState, useEffect } from 'react'
import { Eye, EyeOff, ChevronRight, ArrowRight, AlertCircle, Loader2, Code } from 'lucide-react'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function ProcessingPreview({ jobId, jobIds, onContinue, onBack }) {
  const [preview, setPreview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [expandedField, setExpandedField] = useState({}) // Track expanded field per file
  const [showJsonView, setShowJsonView] = useState({}) // Track JSON view per file

  useEffect(() => {
    fetchPreview()
  }, [jobId, jobIds])

  const fetchPreview = async () => {
    try {
      setLoading(true)
      setError(null)
      
      // Build URL with job_ids query parameter if multiple jobs provided
      let url = `${API_BASE_URL}/api/preview/${jobId}`
      if (jobIds && jobIds.length > 0) {
        const jobIdsParam = jobIds.join(',')
        url += `?job_ids=${jobIdsParam}`
      }
      
      const response = await fetch(url)
      if (!response.ok) {
        throw new Error('Failed to fetch preview')
      }
      const data = await response.json()
      setPreview(data)
      
      // Initialize expandedField and showJsonView for each file
      const initialExpanded = {}
      const initialJsonView = {}
      if (data.files) {
        data.files.forEach((file, index) => {
          initialExpanded[index] = null
          initialJsonView[index] = true
        })
      }
      setExpandedField(initialExpanded)
      setShowJsonView(initialJsonView)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center p-12">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-400" />
        <span className="ml-3 text-gray-300">Generating preview...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-4">
        <div className="flex items-center">
          <AlertCircle className="w-5 h-5 text-red-400 mr-2" />
          <span className="text-red-300">Error: {error}</span>
        </div>
      </div>
    )
  }

  if (!preview || !preview.files || preview.files.length === 0) {
    return (
      <div className="bg-yellow-500/10 border border-yellow-500/30 rounded-lg p-4">
        <p className="text-yellow-300">No preview data available</p>
      </div>
    )
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-3xl font-bold text-white mb-2">Preview Fields</h1>
        <p className="text-gray-300">
          Review field transformations and JSON schema structure for your dataset.
        </p>
        <p className="text-sm text-gray-400 mt-2">
          Showing preview for {preview.files.length} file{preview.files.length !== 1 ? 's' : ''}
        </p>
      </div>

      {/* Render preview for each file */}
      {preview.files.map((file, fileIndex) => {
        const jsonSchema = file.transformations_summary?.json_schema || null
        const fileExpandedField = expandedField[fileIndex] ?? null
        const fileShowJsonView = showJsonView[fileIndex] ?? true

        return (
          <div key={fileIndex} className="space-y-6">
            {/* File Header */}
            <div className="bg-gray-800/50 border border-gray-700 rounded-lg p-4">
              <h2 className="text-xl font-semibold text-white">{file.filename}</h2>
              <p className="text-sm text-gray-400">File Type: {file.file_type} • {file.row_count_before} rows • {file.column_count_before} columns</p>
      </div>

            {/* JSON Schema Display */}
            {jsonSchema && (
      <div className="bg-gray-900/80 border border-gray-800/50 rounded-lg shadow p-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-xl font-semibold text-white mb-2 flex items-center gap-2">
              <Code className="w-5 h-5 text-indigo-400" />
                      JSON Schema
            </h2>
                    <p className="text-sm text-gray-400">Complete JSON schema structure for dataset fields</p>
          </div>
          <button
                    onClick={() => setShowJsonView({...showJsonView, [fileIndex]: !fileShowJsonView})}
            className={`px-4 py-2 rounded-lg font-medium transition-colors flex items-center gap-2 ${
                      fileShowJsonView
                ? 'bg-indigo-600 text-white hover:bg-indigo-700'
                : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
            }`}
          >
                    {fileShowJsonView ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    {fileShowJsonView ? 'Hide Schema' : 'Show Schema'}
          </button>
            </div>

                {fileShowJsonView && (
                  <div className="mt-4">
                    <div className="bg-gray-950 border border-gray-700 rounded-lg p-4 overflow-auto max-h-[600px]">
                      <pre className="text-sm text-gray-300 font-mono">
                        {JSON.stringify(jsonSchema, null, 2)}
                      </pre>
                    </div>
                  </div>
                )}
          </div>
        )}

      {/* Field Transformations */}
      <div className="bg-gray-900/80 border border-gray-800/50 rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold text-white mb-4">Field Transformations</h2>
              <div className="space-y-3 max-h-[600px] overflow-y-auto pr-2">
                {file.fields.map((field, fieldIndex) => (
            <div
                    key={fieldIndex}
              className={`border rounded-lg p-4 transition-all ${
                      fileExpandedField === fieldIndex
                  ? 'border-indigo-500 shadow-md bg-gray-800/50'
                  : 'border-gray-700 hover:border-gray-600 bg-gray-800/30'
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-4 flex-1">
                  <div className="flex-1">
                    <div className="flex items-center space-x-2 mb-1">
                      <span className="font-medium text-white">{field.source_field}</span>
                      {field.canonical_field && field.canonical_field !== field.source_field && (
                        <>
                          <ArrowRight className="w-4 h-4 text-gray-400" />
                          <span className="font-semibold text-indigo-400">{field.canonical_field}</span>
                        </>
                      )}
                    </div>
                    <div className="flex items-center space-x-4 text-sm text-gray-400">
                      <span>Type: {field.data_type_before}</span>
                      {field.data_type_before !== field.data_type_after && (
                        <>
                          <ArrowRight className="w-3 h-3" />
                          <span className="text-indigo-400">{field.data_type_after}</span>
                        </>
                      )}
                      {field.transformation_applied && (
                        <span className="text-xs bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 px-2 py-1 rounded">
                          {field.transformation_applied}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
                <button
                        onClick={() => setExpandedField({...expandedField, [fileIndex]: fileExpandedField === fieldIndex ? null : fieldIndex})}
                  className="ml-4 text-gray-400 hover:text-gray-300"
                >
                        {fileExpandedField === fieldIndex ? (
                    <EyeOff className="w-5 h-5" />
                  ) : (
                    <Eye className="w-5 h-5" />
                  )}
                </button>
              </div>

              {/* Expanded Details */}
                    {fileExpandedField === fieldIndex && (
                <div className="mt-4 pt-4 border-t border-gray-700">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <h4 className="text-sm font-semibold text-red-400 mb-2">Before (Sample Values)</h4>
                      <div className="bg-red-500/10 border border-red-500/30 rounded p-3 space-y-1">
                        {field.sample_values_before.length > 0 ? (
                          field.sample_values_before.map((val, idx) => (
                            <div key={idx} className="text-sm font-mono text-gray-300">
                              {val !== null && val !== undefined ? String(val) : <span className="text-gray-500 italic">null</span>}
                            </div>
                          ))
                        ) : (
                          <span className="text-gray-500 italic text-sm">No values</span>
                        )}
                      </div>
                    </div>
                    <div>
                      <h4 className="text-sm font-semibold text-green-400 mb-2">After (Sample Values)</h4>
                      <div className="bg-green-500/10 border border-green-500/30 rounded p-3 space-y-1">
                        {field.sample_values_after.length > 0 ? (
                          field.sample_values_after.map((val, idx) => (
                            <div key={idx} className="text-sm font-mono text-gray-300">
                              {val !== null && val !== undefined ? String(val) : <span className="text-gray-500 italic">null</span>}
                            </div>
                          ))
                        ) : (
                          <span className="text-gray-500 italic text-sm">No values</span>
                        )}
                      </div>
                    </div>
                  </div>
                  {field.confidence && (
                    <div className="mt-3 text-sm text-gray-400">
                      <span className="font-medium">Confidence:</span> {(field.confidence * 100).toFixed(0)}%
                    </div>
                  )}
                        {field.relationships && field.relationships.length > 0 && (
                          <div className="mt-3">
                            <h5 className="text-sm font-semibold text-indigo-400 mb-2">Relationships:</h5>
                            <div className="space-y-1">
                              {field.relationships.map((rel, relIdx) => (
                                <div key={relIdx} className="text-xs bg-indigo-500/10 border border-indigo-500/30 rounded px-2 py-1 text-gray-300">
                                  <span className="font-medium">{rel.type === 'approved' ? '✓' : '○'}</span>
                                  {' '}
                                  {rel.target_field} 
                                  {rel.target_filename && ` (${rel.target_filename})`}
                                  {' '}
                                  <span className="text-indigo-400">({rel.relationship_type})</span>
                                  {' '}
                                  <span className="text-gray-500">{(rel.confidence * 100).toFixed(0)}%</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                </div>
              )}
            </div>
          ))}
        </div>
            </div>
          </div>
        )
      })}

      {/* Action Buttons */}
      <div className="flex justify-between items-center pt-6 border-t border-gray-700">
        <button
          onClick={onBack}
          className="px-6 py-3 bg-gray-700 text-gray-300 rounded-lg hover:bg-gray-600 transition-colors font-semibold"
        >
          Back
        </button>
        <button
          onClick={onContinue}
          className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold flex items-center gap-2"
        >
          Continue to Processing Stage
          <ChevronRight className="w-5 h-5" />
        </button>
      </div>
    </div>
  )
}

export default ProcessingPreview

