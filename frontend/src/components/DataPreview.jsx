import { useState, useEffect } from 'react'
import { Download, FileJson, FileSpreadsheet, FileText, FileCsv, Eye, EyeOff, ChevronLeft, ChevronRight } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function DataPreview({ jobId, onBack }) {
  const [loading, setLoading] = useState(true)
  const [previewData, setPreviewData] = useState(null)
  const [error, setError] = useState(null)
  const [showBefore, setShowBefore] = useState(true)
  const [showAfter, setShowAfter] = useState(true)
  const [currentPage, setCurrentPage] = useState({ before: 1, after: 1 })
  const [pageSize] = useState(50)

  const fetchPreviewData = async () => {
    if (!jobId) {
      setError('No job ID provided')
      setLoading(false)
      return
    }
    
    try {
      setLoading(true)
      setError(null)
      const response = await axios.get(`${API_BASE_URL}/api/jobs/${jobId}/preview`)
      setPreviewData(response.data)
    } catch (err) {
      console.error('Failed to fetch preview data:', err)
      setError(err.response?.data?.detail || 'Failed to load preview data')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (jobId) {
      fetchPreviewData()
    } else {
      setLoading(false)
      setError('No job ID provided')
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId])

  const exportData = async (format, dataType) => {
    if (!previewData) return

    const data = dataType === 'before' ? previewData.before.data : previewData.after.data
    const columns = dataType === 'before' ? previewData.before.columns : previewData.after.columns
    const filename = `${previewData.filename.replace(/\.[^/.]+$/, '')}_${dataType}.${format}`

    try {
      if (format === 'json') {
        const jsonStr = JSON.stringify(data, null, 2)
        const blob = new Blob([jsonStr], { type: 'application/json' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = filename
        a.click()
        URL.revokeObjectURL(url)
      } else if (format === 'csv') {
        // Convert to CSV
        const headers = columns.join(',')
        const rows = data.map(row => 
          columns.map(col => {
            const value = row[col]
            if (value === null || value === undefined) return ''
            // Escape quotes and wrap in quotes if contains comma, quote, or newline
            const str = String(value)
            if (str.includes(',') || str.includes('"') || str.includes('\n')) {
              return `"${str.replace(/"/g, '""')}"`
            }
            return str
          }).join(',')
        )
        const csvContent = [headers, ...rows].join('\n')
        const blob = new Blob([csvContent], { type: 'text/csv' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = filename
        a.click()
        URL.revokeObjectURL(url)
      } else if (format === 'xlsx') {
        // For Excel, we'll use a simple CSV approach or a library
        // For now, we'll create a CSV with .xlsx extension (basic approach)
        // In production, you'd use a library like xlsx
        const headers = columns.join('\t')
        const rows = data.map(row => 
          columns.map(col => {
            const value = row[col]
            return value === null || value === undefined ? '' : String(value)
          }).join('\t')
        )
        const excelContent = [headers, ...rows].join('\n')
        const blob = new Blob([excelContent], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = filename
        a.click()
        URL.revokeObjectURL(url)
      } else if (format === 'txt') {
        // Plain text format
        const lines = [
          `Data Export: ${dataType.toUpperCase()}`,
          `Filename: ${previewData.filename}`,
          `Rows: ${data.length}`,
          `Columns: ${columns.join(', ')}`,
          '',
          '='.repeat(80),
          '',
          ...data.map((row, idx) => {
            const rowLines = [`Row ${idx + 1}:`]
            columns.forEach(col => {
              rowLines.push(`  ${col}: ${row[col] ?? '(null)'}`)
            })
            return rowLines.join('\n')
          })
        ]
        const txtContent = lines.join('\n')
        const blob = new Blob([txtContent], { type: 'text/plain' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = filename
        a.click()
        URL.revokeObjectURL(url)
      }
    } catch (err) {
      console.error('Export failed:', err)
      alert(`Failed to export ${format.toUpperCase()} file: ${err.message}`)
    }
  }

  const getPaginatedData = (data, page) => {
    const start = (page - 1) * pageSize
    const end = start + pageSize
    return data.slice(start, end)
  }

  const getTotalPages = (data) => {
    return Math.ceil(data.length / pageSize)
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-orange-500 mx-auto mb-4"></div>
          <p className="text-gray-400">Loading preview data...</p>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-900/20 border border-red-700/50 rounded-xl p-6 text-center">
        <p className="text-red-400 mb-4">{error}</p>
        <button
          onClick={fetchPreviewData}
          className="px-6 py-2 bg-orange-600 hover:bg-orange-700 rounded-lg text-white font-medium transition-colors"
        >
          Retry
        </button>
      </div>
    )
  }

  if (!previewData) {
    return (
      <div className="text-center text-gray-400 py-12">
        <p>No preview data available</p>
      </div>
    )
  }

  const beforePages = getTotalPages(previewData.before.data)
  const afterPages = getTotalPages(previewData.after.data)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white mb-2">Data Preview</h2>
          <p className="text-gray-400">Compare before and after processing</p>
        </div>
        <button
          onClick={onBack}
          className="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-lg text-white transition-colors flex items-center gap-2"
        >
          <ChevronLeft className="w-4 h-4" />
          Back
        </button>
      </div>

      {/* Toggle Buttons */}
      <div className="flex gap-4">
        <button
          onClick={() => setShowBefore(!showBefore)}
          className={`px-4 py-2 rounded-lg font-medium transition-colors flex items-center gap-2 ${
            showBefore
              ? 'bg-orange-600 text-white'
              : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
          }`}
        >
          {showBefore ? <Eye className="w-4 h-4" /> : <EyeOff className="w-4 h-4" />}
          Before ({previewData.before.row_count} rows)
        </button>
        <button
          onClick={() => setShowAfter(!showAfter)}
          className={`px-4 py-2 rounded-lg font-medium transition-colors flex items-center gap-2 ${
            showAfter
              ? 'bg-emerald-600 text-white'
              : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
          }`}
        >
          {showAfter ? <Eye className="w-4 h-4" /> : <EyeOff className="w-4 h-4" />}
          After ({previewData.after.row_count} rows)
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Before Data */}
        {showBefore && (
          <div className="bg-gray-900/50 border border-gray-700/50 rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-semibold text-white flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-red-500"></span>
                Before Processing
              </h3>
              <div className="flex gap-2">
                <div className="relative group">
                  <button className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 rounded-lg text-white text-sm flex items-center gap-2 transition-colors">
                    <Download className="w-4 h-4" />
                    Export
                  </button>
                  <div className="absolute right-0 top-full mt-2 bg-gray-800 border border-gray-700 rounded-lg shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all z-10 min-w-[160px]">
                    <button
                      onClick={() => exportData('json', 'before')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileJson className="w-4 h-4" />
                      JSON
                    </button>
                    <button
                      onClick={() => exportData('csv', 'before')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileCsv className="w-4 h-4" />
                      CSV
                    </button>
                    <button
                      onClick={() => exportData('xlsx', 'before')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileSpreadsheet className="w-4 h-4" />
                      Excel
                    </button>
                    <button
                      onClick={() => exportData('txt', 'before')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileText className="w-4 h-4" />
                      TXT
                    </button>
                  </div>
                </div>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-700">
                    {previewData.before.columns.map((col) => (
                      <th key={col} className="text-left py-2 px-3 text-gray-400 font-medium">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {getPaginatedData(previewData.before.data, currentPage.before).map((row, idx) => (
                    <tr key={idx} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                      {previewData.before.columns.map((col) => (
                        <td key={col} className="py-2 px-3 text-gray-300">
                          {row[col] !== null && row[col] !== undefined ? String(row[col]) : (
                            <span className="text-gray-500 italic">null</span>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {beforePages > 1 && (
              <div className="flex items-center justify-between mt-4 pt-4 border-t border-gray-700">
                <button
                  onClick={() => setCurrentPage({ ...currentPage, before: Math.max(1, currentPage.before - 1) })}
                  disabled={currentPage.before === 1}
                  className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 rounded-lg text-white text-sm disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1"
                >
                  <ChevronLeft className="w-4 h-4" />
                  Previous
                </button>
                <span className="text-gray-400 text-sm">
                  Page {currentPage.before} of {beforePages}
                </span>
                <button
                  onClick={() => setCurrentPage({ ...currentPage, before: Math.min(beforePages, currentPage.before + 1) })}
                  disabled={currentPage.before === beforePages}
                  className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 rounded-lg text-white text-sm disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1"
                >
                  Next
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>
        )}

        {/* After Data */}
        {showAfter && (
          <div className="bg-gray-900/50 border border-gray-700/50 rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-semibold text-white flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-emerald-500"></span>
                After Processing
              </h3>
              <div className="flex gap-2">
                <div className="relative group">
                  <button className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 rounded-lg text-white text-sm flex items-center gap-2 transition-colors">
                    <Download className="w-4 h-4" />
                    Export
                  </button>
                  <div className="absolute right-0 top-full mt-2 bg-gray-800 border border-gray-700 rounded-lg shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all z-10 min-w-[160px]">
                    <button
                      onClick={() => exportData('json', 'after')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileJson className="w-4 h-4" />
                      JSON
                    </button>
                    <button
                      onClick={() => exportData('csv', 'after')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileCsv className="w-4 h-4" />
                      CSV
                    </button>
                    <button
                      onClick={() => exportData('xlsx', 'after')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileSpreadsheet className="w-4 h-4" />
                      Excel
                    </button>
                    <button
                      onClick={() => exportData('txt', 'after')}
                      className="w-full px-4 py-2 text-left hover:bg-gray-700 flex items-center gap-2 text-sm text-gray-300"
                    >
                      <FileText className="w-4 h-4" />
                      TXT
                    </button>
                  </div>
                </div>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-700">
                    {previewData.after.columns.map((col) => (
                      <th key={col} className="text-left py-2 px-3 text-gray-400 font-medium">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {getPaginatedData(previewData.after.data, currentPage.after).map((row, idx) => (
                    <tr key={idx} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                      {previewData.after.columns.map((col) => (
                        <td key={col} className="py-2 px-3 text-gray-300">
                          {row[col] !== null && row[col] !== undefined ? String(row[col]) : (
                            <span className="text-gray-500 italic">null</span>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {afterPages > 1 && (
              <div className="flex items-center justify-between mt-4 pt-4 border-t border-gray-700">
                <button
                  onClick={() => setCurrentPage({ ...currentPage, after: Math.max(1, currentPage.after - 1) })}
                  disabled={currentPage.after === 1}
                  className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 rounded-lg text-white text-sm disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1"
                >
                  <ChevronLeft className="w-4 h-4" />
                  Previous
                </button>
                <span className="text-gray-400 text-sm">
                  Page {currentPage.after} of {afterPages}
                </span>
                <button
                  onClick={() => setCurrentPage({ ...currentPage, after: Math.min(afterPages, currentPage.after + 1) })}
                  disabled={currentPage.after === afterPages}
                  className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 rounded-lg text-white text-sm disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1"
                >
                  Next
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

