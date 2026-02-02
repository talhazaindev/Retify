import { Download, FileText, CheckCircle, AlertCircle, ArrowLeft, RotateCcw } from 'lucide-react'
import { useState, useEffect } from 'react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function DownloadView({ jobId, onBack, onReset }) {
  const [downloading, setDownloading] = useState(false)
  const [downloadSuccess, setDownloadSuccess] = useState(false)
  const [error, setError] = useState(null)
  const [fileInfo, setFileInfo] = useState(null)

  useEffect(() => {
    // Fetch job info to show file details
    if (jobId) {
      fetchJobInfo()
    }
  }, [jobId])

  const fetchJobInfo = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/api/jobs/${jobId}`)
      const job = response.data
      
      // Handle both metadata and job_metadata field names
      const metadata = job.metadata || job.job_metadata || {}
      
      if (metadata.processing_stats) {
        const stats = metadata.processing_stats
        setFileInfo({
          rows: stats.after?.total_rows || 0,
          columns: stats.after?.total_columns || 0,
          filename: job.filename || 'data.csv'
        })
      }
    } catch (err) {
      console.error('Failed to fetch job info:', err)
    }
  }

  const handleDownload = async () => {
    if (!jobId) {
      setError('No job ID available')
      return
    }

    setDownloading(true)
    setError(null)
    setDownloadSuccess(false)

    try {
      const response = await axios.get(
        `${API_BASE_URL}/api/download/${jobId}?format=csv`,
        {
          responseType: 'blob', // Important for file download
          timeout: 60000, // 60 second timeout for large files
        }
      )

      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement('a')
      link.href = url
      
      // Get filename from Content-Disposition header or use default
      const contentDisposition = response.headers['content-disposition']
      let filename = 'cleaned_data.csv'
      if (contentDisposition) {
        const filenameMatch = contentDisposition.match(/filename="?(.+)"?/i)
        if (filenameMatch) {
          filename = filenameMatch[1]
        }
      }
      
      link.setAttribute('download', filename)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)

      setDownloadSuccess(true)
      console.log('Download completed successfully', filename)
    } catch (err) {
      console.error('Download failed:', err)
      if (err.response?.status === 400) {
        setError('Processing not completed. Please wait for processing to finish.')
      } else if (err.response?.status === 404) {
        setError('Processed data not found. Please run processing first.')
      } else {
        setError(err.response?.data?.detail || 'Download failed. Please try again.')
      }
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-12 shadow-sm backdrop-blur-sm">
      <div className="max-w-3xl mx-auto">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-indigo-500/20 rounded-full mb-4">
            <Download className="w-8 h-8 text-indigo-400" />
          </div>
          <h1 className="text-3xl font-bold text-white mb-2">Download Cleaned Data</h1>
          <p className="text-gray-400">
            Download your processed and cleaned data in CSV format
          </p>
        </div>

        {/* File Info */}
        {fileInfo && (
          <div className="bg-gray-800/50 border border-gray-700 rounded-lg p-6 mb-6">
            <div className="flex items-center gap-3 mb-4">
              <FileText className="w-5 h-5 text-gray-400" />
              <h2 className="text-lg font-semibold text-white">File Information</h2>
            </div>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-gray-400">Original File:</span>
                <span className="text-white ml-2">{fileInfo.filename}</span>
              </div>
              <div>
                <span className="text-gray-400">Rows:</span>
                <span className="text-white ml-2">{fileInfo.rows.toLocaleString()}</span>
              </div>
              <div>
                <span className="text-gray-400">Columns:</span>
                <span className="text-white ml-2">{fileInfo.columns}</span>
              </div>
              <div>
                <span className="text-gray-400">Format:</span>
                <span className="text-white ml-2">CSV (UTF-8)</span>
              </div>
            </div>
          </div>
        )}

        {/* Success Message */}
        {downloadSuccess && (
          <div className="bg-green-500/10 border border-green-500/50 rounded-lg p-4 mb-6 flex items-center gap-3">
            <CheckCircle className="w-5 h-5 text-green-400 flex-shrink-0" />
            <div>
              <p className="text-green-400 font-semibold">Download Successful!</p>
              <p className="text-green-300 text-sm">Your cleaned CSV file has been downloaded.</p>
            </div>
          </div>
        )}

        {/* Error Message */}
        {error && (
          <div className="bg-red-500/10 border border-red-500/50 rounded-lg p-4 mb-6 flex items-center gap-3">
            <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0" />
            <div>
              <p className="text-red-400 font-semibold">Download Failed</p>
              <p className="text-red-300 text-sm">{error}</p>
            </div>
          </div>
        )}

        {/* Download Button */}
        <div className="flex flex-col items-center gap-4">
          <button
            onClick={handleDownload}
            disabled={downloading || !jobId}
            className="px-8 py-4 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold text-lg flex items-center gap-3 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {downloading ? (
              <>
                <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                Downloading...
              </>
            ) : (
              <>
                <Download className="w-5 h-5" />
                Download Cleaned CSV
              </>
            )}
          </button>
          
          <p className="text-sm text-gray-400 text-center">
            The downloaded file contains all transformations, fixes, and standardizations applied during processing.
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex justify-between items-center pt-8 mt-8 border-t border-gray-700">
          <button
            onClick={onBack}
            className="px-6 py-3 bg-gray-700 text-gray-300 rounded-lg hover:bg-gray-600 transition-colors font-semibold flex items-center gap-2"
          >
            <ArrowLeft className="w-5 h-5" />
            Back to Results
          </button>
          <button
            onClick={onReset}
            className="px-6 py-3 bg-gray-700 text-gray-300 rounded-lg hover:bg-gray-600 transition-colors font-semibold flex items-center gap-2"
          >
            <RotateCcw className="w-5 h-5" />
            Start New Session
          </button>
        </div>
      </div>
    </div>
  )
}
