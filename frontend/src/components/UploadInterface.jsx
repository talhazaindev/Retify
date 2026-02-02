import { useState } from 'react'
import {
  Upload,
  FileText,
  Image,
  Database,
  Table,
  File,
  Globe,
  X,
  Plus,
  CheckCircle,
  Loader2
} from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const platforms = [
  {
    id: 'csv',
    name: 'CSV Files',
    icon: <FileText className="w-6 h-6" />,
    formats: '.csv',
    color: 'from-green-500 to-emerald-500',
    fileOnly: true
  },
  {
    id: 'excel',
    name: 'Excel',
    icon: <Table className="w-6 h-6" />,
    formats: '.xls, .xlsx',
    color: 'from-emerald-500 to-teal-500',
    fileOnly: true
  },
  {
    id: 'pdf',
    name: 'PDF Documents',
    icon: <File className="w-6 h-6" />,
    formats: '.pdf',
    color: 'from-red-500 to-orange-500',
    fileOnly: true
  },
  {
    id: 'image',
    name: 'Images / Scans',
    icon: <Image className="w-6 h-6" />,
    formats: '.jpg, .png, .tiff',
    color: 'from-purple-500 to-pink-500',
    fileOnly: true
  },
  {
    id: 'json',
    name: 'JSON Files',
    icon: <FileText className="w-6 h-6" />,
    formats: '.json',
    color: 'from-yellow-500 to-amber-500',
    fileOnly: true
  },
  {
    id: 'sql',
    name: 'SQL Database',
    icon: <Database className="w-6 h-6" />,
    formats: 'File or Connection',
    color: 'from-blue-500 to-cyan-500',
    fileOnly: false
  },
  {
    id: 'api',
    name: 'API Endpoint',
    icon: <Globe className="w-6 h-6" />,
    formats: 'File or Connection',
    color: 'from-cyan-500 to-blue-500',
    fileOnly: false
  },
  {
    id: 'erp',
    name: 'ERP / CRM',
    icon: <Database className="w-6 h-6" />,
    formats: 'File or Connection',
    color: 'from-indigo-500 to-purple-500',
    fileOnly: false
  }
]

export default function UploadInterface({ onUploadComplete, onStartDiagnosis }) {
  const [showPlatformSelect, setShowPlatformSelect] = useState(false)
  const [showConnectionMode, setShowConnectionMode] = useState(false)
  const [selectedPlatform, setSelectedPlatform] = useState(null)
  const [uploadedFiles, setUploadedFiles] = useState([])
  const [uploading, setUploading] = useState(false)
  const [connectionMode, setConnectionMode] = useState(null) // 'file' or 'connection'

  // Connection form states
  const [sqlConfig, setSqlConfig] = useState({
    host: '',
    port: '5432',
    database: '',
    username: '',
    password: '',
    db_type: 'postgresql'
  })
  const [apiConfig, setApiConfig] = useState({
    url: '',
    method: 'GET',
    auth_type: 'none',
    api_key: '',
    bearer_token: ''
  })
  const [erpConfig, setErpConfig] = useState({
    system: 'sap',
    connection_string: '',
    username: '',
    password: ''
  })

  const handlePlatformSelect = (platform) => {
    setSelectedPlatform(platform)
    if (platform.fileOnly) {
      // File-only sources go directly to file upload
      setShowPlatformSelect(false)
      setConnectionMode('file')
      // Trigger file input
      document.getElementById('file-input')?.click()
    } else {
      // SQL, API, ERP need to choose file or connection
      // Close platform select modal first, then show connection mode
      setShowPlatformSelect(false)
      // Use setTimeout to ensure the platform modal closes before showing connection modal
      setTimeout(() => {
        setShowConnectionMode(true)
      }, 100)
    }
  }

  const handleFileSelect = async (e) => {
    const files = Array.from(e.target.files)
    if (!files || files.length === 0) return

    setUploading(true)
    const newUploadedFiles = []
    const errors = []

    // Upload each file sequentially
    for (const file of files) {
      try {
        const formData = new FormData()
        formData.append('file', file)

        const response = await axios.post(`${API_BASE_URL}/api/jobs/upload`, formData, {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        })

        const job = response.data
        const uploadedFile = {
          id: job.id.toString(),
          name: file.name,
          type: selectedPlatform?.id || 'file',
          platform: selectedPlatform?.name || 'File',
          size: file.size,
          jobId: job.id
        }

        newUploadedFiles.push(uploadedFile)
      } catch (error) {
        console.error('Upload failed for file:', file.name, error)
        errors.push({ filename: file.name, error: error.response?.data?.detail || error.message })
      }
    }

    // Update uploaded files list
    if (newUploadedFiles.length > 0) {
      const updatedFiles = [...uploadedFiles, ...newUploadedFiles]
      setUploadedFiles(updatedFiles)
      
      // IMPORTANT: Notify parent component about uploaded files
      // This ensures parent state is updated with the jobIds
      if (onUploadComplete) {
        // Use the most recent file's jobId (last uploaded)
        const mostRecentJobId = newUploadedFiles[newUploadedFiles.length - 1]?.jobId
        console.log('📤 [UPLOAD] Calling onUploadComplete after file upload', {
          files_count: newUploadedFiles.length,
          all_files: updatedFiles.map(f => ({ name: f.name, jobId: f.jobId })),
          mostRecentJobId
        })
        onUploadComplete(updatedFiles, mostRecentJobId)
      }
    }

    // Show errors if any
    if (errors.length > 0) {
      const errorMessage = errors.map(e => `${e.filename}: ${e.error}`).join('\n')
      alert(`Some files failed to upload:\n${errorMessage}`)
    }

    setUploading(false)
    setShowPlatformSelect(false)
    setConnectionMode(null)
    
    // Reset file input to allow selecting the same files again
    e.target.value = ''
  }

  const handleSqlConnection = async () => {
    setUploading(true)
    try {
      // Show validation animation while connecting
      const response = await axios.post(`${API_BASE_URL}/api/jobs/connect-sql`, sqlConfig, {
        timeout: 30000 // 30 second timeout for connection
      })
      const job = response.data

      const uploadedFile = {
        id: job.id.toString(),
        name: `sql_${sqlConfig.database}`,
        type: 'sql',
        platform: 'SQL Database',
        size: 0,
        jobId: job.id
      }

      setUploadedFiles([...uploadedFiles, uploadedFile])
      setUploading(false)
      setShowConnectionMode(false)
      setShowPlatformSelect(false)
      setConnectionMode(null)
      setSelectedPlatform(null)
      
      // Redirect to next stage after successful connection
      if (onUploadComplete) {
        onUploadComplete([uploadedFile], job.id)
      }
    } catch (error) {
      console.error('SQL connection failed:', error)
      setUploading(false)
      alert(`SQL connection failed: ${error.response?.data?.detail || error.message || 'Connection timeout or invalid credentials'}`)
    }
  }

  const handleApiConnection = async () => {
    // Validate URL before connecting
    if (!apiConfig.url || apiConfig.url.trim().length < 4) {
      alert('Please enter a valid API URL')
      return
    }

    // Basic URL validation
    try {
      const url = new URL(apiConfig.url)
      if (!url.protocol || (!url.protocol.startsWith('http') && !url.protocol.startsWith('https'))) {
        alert('Please enter a valid HTTP or HTTPS URL')
        return
      }
    } catch (error) {
      alert('Please enter a valid URL (e.g., https://api.example.com/data)')
      return
    }

    setUploading(true)
    try {
      // Show validation animation while connecting
      const response = await axios.post(`${API_BASE_URL}/api/jobs/connect-api`, apiConfig, {
        timeout: 30000 // 30 second timeout for connection
      })
      const job = response.data

      const uploadedFile = {
        id: job.id.toString(),
        name: `api_${apiConfig.url.split('/').pop()}`,
        type: 'api',
        platform: 'API Endpoint',
        size: 0,
        jobId: job.id
      }

      setUploadedFiles([...uploadedFiles, uploadedFile])
      setUploading(false)
      setShowConnectionMode(false)
      setShowPlatformSelect(false)
      setConnectionMode(null)
      setSelectedPlatform(null)
      
      // Redirect to next stage after successful connection
      if (onUploadComplete) {
        onUploadComplete([uploadedFile], job.id)
      }
    } catch (error) {
      console.error('API connection failed:', error)
      setUploading(false)
      alert(`API connection failed: ${error.response?.data?.detail || error.message || 'Connection timeout or invalid credentials'}`)
    }
  }

  const handleErpConnection = async () => {
    setUploading(true)
    try {
      // Show validation animation while connecting
      const response = await axios.post(`${API_BASE_URL}/api/jobs/connect-erp`, erpConfig, {
        timeout: 30000 // 30 second timeout for connection
      })
      const job = response.data

      const uploadedFile = {
        id: job.id.toString(),
        name: `erp_${erpConfig.system}`,
        type: 'erp',
        platform: 'ERP / CRM',
        size: 0,
        jobId: job.id
      }

      setUploadedFiles([...uploadedFiles, uploadedFile])
      setUploading(false)
      setShowConnectionMode(false)
      setShowPlatformSelect(false)
      setConnectionMode(null)
      setSelectedPlatform(null)
      
      // Redirect to next stage after successful connection
      if (onUploadComplete) {
        onUploadComplete([uploadedFile], job.id)
      }
    } catch (error) {
      console.error('ERP connection failed:', error)
      setUploading(false)
      alert(`ERP connection failed: ${error.response?.data?.detail || error.message || 'Connection timeout or invalid credentials'}`)
    }
  }

  const handleRemoveFile = (id) => {
    setUploadedFiles(uploadedFiles.filter(f => f.id !== id))
  }

  const handleProcessFiles = async () => {
    console.log('🖱️ [UPLOAD] Start Diagnosis button clicked', {
      uploadedFiles_count: uploadedFiles.length,
      uploadedFiles: uploadedFiles.map(f => ({ name: f.name, jobId: f.jobId }))
    })
    
    if (uploadedFiles.length > 0) {
      // Use the LAST file's jobId (most recent upload) for multiple files
      // This ensures we're diagnosing the most recently uploaded file
      const jobId = uploadedFiles[uploadedFiles.length - 1].jobId
      
      console.log('🖱️ [UPLOAD] Selected jobId from most recent file:', {
        jobId,
        file_name: uploadedFiles[uploadedFiles.length - 1].name,
        all_uploadedFiles: uploadedFiles.map(f => ({ name: f.name, jobId: f.jobId }))
      })
      
      // Ensure files are saved in parent state with the correct jobId
      // Wait for state to update before proceeding
      let finalJobId = jobId
      if (onUploadComplete) {
        console.log('🖱️ [UPLOAD] Calling onUploadComplete with jobId:', jobId)
        const returnedJobId = await onUploadComplete(uploadedFiles, jobId)
        if (returnedJobId) {
          finalJobId = returnedJobId
          console.log('🖱️ [UPLOAD] onUploadComplete returned jobId:', returnedJobId)
        } else {
          console.warn('⚠️ [UPLOAD] onUploadComplete did not return jobId, using original:', jobId)
        }
        // Small delay to ensure React state has updated
        console.log('🖱️ [UPLOAD] Waiting 150ms for state update...')
        await new Promise(resolve => setTimeout(resolve, 150))
      }
      
      // Trigger diagnosis if handler is provided
      // Pass jobId directly to avoid race condition with state
      if (onStartDiagnosis) {
        console.log('🖱️ [UPLOAD] Calling onStartDiagnosis with finalJobId:', finalJobId)
        // Pass jobId as parameter - handler should accept it
        await onStartDiagnosis(finalJobId)
      } else {
        console.error('❌ [UPLOAD] onStartDiagnosis handler not provided')
      }
    } else {
      console.error('❌ [UPLOAD] No files uploaded, cannot start diagnosis')
      alert('Please upload at least one file before starting diagnosis.')
    }
  }

  return (
    <div className="space-y-8">
      <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-8 shadow-sm backdrop-blur-sm">
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 px-4 py-2 bg-orange-500/20 border border-orange-500/50 rounded-full mb-4">
            <Upload className="w-4 h-4 text-orange-500" />
            <span className="text-orange-400 text-sm font-medium">Universal Data Ingestion</span>
          </div>
          <h3 className="text-2xl font-bold text-white mb-2">Upload Your Data</h3>
              <p className="text-gray-300">
            Support for CSV, Excel, PDF, Images, JSON, SQL, APIs, and ERP systems. You can upload multiple files at once.
          </p>
        </div>

        <button
          onClick={() => setShowPlatformSelect(true)}
          disabled={uploading}
          className="w-full py-8 border-2 border-dashed border-gray-700 rounded-xl hover:border-orange-500 hover:bg-orange-500/10 transition-all group disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <div className="flex flex-col items-center gap-3">
            {uploading ? (
              <Loader2 className="w-12 h-12 text-orange-500 animate-spin" />
            ) : (
              <Plus className="w-12 h-12 text-gray-500 group-hover:text-orange-500 transition-colors" />
            )}
            <div>
              <p className="text-lg font-semibold text-gray-200 group-hover:text-orange-500 transition-colors">
                {uploading ? 'Uploading...' : 'Add Dataset'}
              </p>
              <p className="text-sm text-gray-400">Click to select data source</p>
            </div>
          </div>
        </button>

        <input
          id="file-input"
          type="file"
          multiple
          className="hidden"
          onChange={handleFileSelect}
        />

        {uploadedFiles.length > 0 && (
          <div className="mt-8 space-y-3">
            <h4 className="text-sm font-semibold text-gray-400 uppercase tracking-wide">
              Uploaded Files ({uploadedFiles.length})
            </h4>
            {uploadedFiles.map(file => (
              <div
                key={file.id}
                className="flex items-center gap-4 bg-gray-800/50 border border-gray-700 rounded-lg p-4 group"
              >
                <CheckCircle className="w-5 h-5 text-green-500 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-white font-medium truncate">{file.name}</p>
                  <p className="text-sm text-gray-400">
                    {file.platform} • {file.size > 0 ? `${(file.size / 1024 / 1024).toFixed(2)} MB` : 'Connected'}
                  </p>
                </div>
                <button
                  onClick={() => handleRemoveFile(file.id)}
                  className="p-2 text-gray-400 hover:text-red-500 hover:bg-red-900/30 rounded-lg transition-all opacity-0 group-hover:opacity-100"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            ))}
          </div>
        )}

        {uploadedFiles.length > 0 && (
          <button
            onClick={handleProcessFiles}
            className="w-full mt-8 px-6 py-4 bg-gradient-to-r from-orange-600 to-amber-600 rounded-xl font-semibold text-white shadow-lg shadow-orange-600/40 hover:shadow-orange-600/60 transition-all duration-300 hover:scale-105"
          >
            Start Diagnosis
          </button>
        )}
      </div>

      {/* Connection Mode Selection Modal */}
      {showConnectionMode && selectedPlatform && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-6 animate-fade-in">
          <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-md w-full animate-slide-up shadow-2xl">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-2xl font-bold text-white">Choose Connection Method</h3>
              <button
                onClick={() => {
                  setShowConnectionMode(false)
                  setSelectedPlatform(null)
                }}
                className="p-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-all"
              >
                <X className="w-6 h-6" />
              </button>
            </div>

            <div className="space-y-4">
              <button
                onClick={() => {
                  setConnectionMode('file')
                  setShowConnectionMode(false)
                  document.getElementById('file-input')?.click()
                }}
                className="w-full p-6 border-2 border-gray-700 rounded-xl hover:border-orange-500 hover:bg-orange-500/10 transition-all text-left"
              >
                <div className="flex items-center space-x-4">
                  <div className="w-12 h-12 bg-orange-500/20 rounded-lg flex items-center justify-center text-orange-500">
                    <Upload className="w-6 h-6" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-white">Upload File(s)</h3>
                    <p className="text-sm text-gray-400">Upload one or multiple files (SQL dump, API response, or ERP export)</p>
                  </div>
                </div>
              </button>

              <button
                onClick={() => {
                  setConnectionMode('connection')
                  setShowConnectionMode(false)
                }}
                className="w-full p-6 border-2 border-gray-700 rounded-xl hover:border-orange-500 hover:bg-orange-500/10 transition-all text-left"
              >
                <div className="flex items-center space-x-4">
                  <div className="w-12 h-12 bg-orange-500/20 rounded-lg flex items-center justify-center text-orange-500">
                    <Database className="w-6 h-6" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-white">Connect via Credentials</h3>
                    <p className="text-sm text-gray-400">Connect directly using connection details</p>
                  </div>
                </div>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* SQL Connection Form */}
      {connectionMode === 'connection' && selectedPlatform?.id === 'sql' && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[60] flex items-center justify-center p-6 animate-fade-in">
          <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-2xl w-full max-h-[90vh] overflow-y-auto animate-slide-up shadow-2xl">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-2xl font-bold text-white">SQL Database Connection</h3>
              <button
                onClick={() => {
                  setConnectionMode(null)
                  setSelectedPlatform(null)
                }}
                className="p-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-all"
              >
                <X className="w-6 h-6" />
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">Database Type</label>
                <select
                  value={sqlConfig.db_type}
                  onChange={(e) => setSqlConfig({...sqlConfig, db_type: e.target.value})}
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-cyan-500 focus:border-cyan-500"
                >
                  <option value="postgresql">PostgreSQL</option>
                  <option value="mysql">MySQL</option>
                  <option value="sqlserver">SQL Server</option>
                  <option value="oracle">Oracle</option>
                  <option value="sqlite">SQLite</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">Host</label>
                  <input
                    type="text"
                    value={sqlConfig.host}
                    onChange={(e) => setSqlConfig({...sqlConfig, host: e.target.value})}
                    placeholder="localhost"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">Port</label>
                  <input
                    type="text"
                    value={sqlConfig.port}
                    onChange={(e) => setSqlConfig({...sqlConfig, port: e.target.value})}
                    placeholder="5432"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-semibold text-gray-200 mb-2">Database Name</label>
                <input
                  type="text"
                  value={sqlConfig.database}
                  onChange={(e) => setSqlConfig({...sqlConfig, database: e.target.value})}
                  placeholder="database_name"
                  className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">Username</label>
                  <input
                    type="text"
                    value={sqlConfig.username}
                    onChange={(e) => setSqlConfig({...sqlConfig, username: e.target.value})}
                    placeholder="username"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">Password</label>
                  <input
                    type="password"
                    value={sqlConfig.password}
                    onChange={(e) => setSqlConfig({...sqlConfig, password: e.target.value})}
                    placeholder="password"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
              </div>

              <button
                onClick={handleSqlConnection}
                disabled={uploading || !sqlConfig.host || !sqlConfig.database}
                className="w-full mt-6 px-6 py-4 bg-gradient-to-r from-orange-600 to-amber-600 text-white rounded-xl font-semibold hover:from-orange-700 hover:to-amber-700 transition-all shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
              >
                {uploading ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    <span>Validating Connection...</span>
                  </>
                ) : (
                  <>
                    <Database className="w-5 h-5" />
                    <span>Connect to Database</span>
                  </>
                )}
              </button>
              
              {uploading && (
                <div className="mt-4 p-4 bg-orange-500/10 border border-orange-500/30 rounded-xl">
                  <div className="flex items-center gap-3">
                    <Loader2 className="w-5 h-5 text-orange-500 animate-spin" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-white">Verifying credentials...</p>
                      <p className="text-xs text-gray-400 mt-1">Testing connection to {sqlConfig.host}:{sqlConfig.port}</p>
                    </div>
                  </div>
                  <div className="mt-3 h-1 bg-gray-800 rounded-full overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-orange-600 to-amber-600 animate-progress" />
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* API Connection Form */}
      {connectionMode === 'connection' && selectedPlatform?.id === 'api' && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[60] flex items-center justify-center p-6 animate-fade-in">
          <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-2xl w-full max-h-[90vh] overflow-y-auto animate-slide-up shadow-2xl">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-2xl font-bold text-white">API Endpoint Connection</h3>
              <button
                onClick={() => {
                  setConnectionMode(null)
                  setSelectedPlatform(null)
                }}
                className="p-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-all"
              >
                <X className="w-6 h-6" />
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-semibold text-gray-200 mb-2">API URL</label>
                <input
                  type="url"
                  value={apiConfig.url}
                  onChange={(e) => setApiConfig({...apiConfig, url: e.target.value})}
                  placeholder="https://api.example.com/data"
                  className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                />
              </div>

              <div>
                <label className="block text-sm font-semibold text-gray-200 mb-2">HTTP Method</label>
                <select
                  value={apiConfig.method}
                  onChange={(e) => setApiConfig({...apiConfig, method: e.target.value})}
                  className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                >
                  <option value="GET">GET</option>
                  <option value="POST">POST</option>
                  <option value="PUT">PUT</option>
                  <option value="PATCH">PATCH</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-semibold text-gray-200 mb-2">Authentication Type</label>
                <select
                  value={apiConfig.auth_type}
                  onChange={(e) => setApiConfig({...apiConfig, auth_type: e.target.value})}
                  className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                >
                  <option value="none">None</option>
                  <option value="api_key">API Key</option>
                  <option value="bearer">Bearer Token</option>
                  <option value="basic">Basic Auth</option>
                </select>
              </div>

              {apiConfig.auth_type === 'api_key' && (
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">API Key</label>
                  <input
                    type="text"
                    value={apiConfig.api_key}
                    onChange={(e) => setApiConfig({...apiConfig, api_key: e.target.value})}
                    placeholder="your-api-key"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
              )}

              {apiConfig.auth_type === 'bearer' && (
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">Bearer Token</label>
                  <input
                    type="password"
                    value={apiConfig.bearer_token}
                    onChange={(e) => setApiConfig({...apiConfig, bearer_token: e.target.value})}
                    placeholder="your-bearer-token"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
              )}

              <button
                onClick={handleApiConnection}
                disabled={uploading || !apiConfig.url}
                className="w-full mt-6 px-6 py-4 bg-gradient-to-r from-orange-600 to-amber-600 text-white rounded-xl font-semibold hover:from-orange-700 hover:to-amber-700 transition-all shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
              >
                {uploading ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    <span>Validating Connection...</span>
                  </>
                ) : (
                  <>
                    <Globe className="w-5 h-5" />
                    <span>Connect to API</span>
                  </>
                )}
              </button>
              
              {uploading && (
                <div className="mt-4 p-4 bg-orange-500/10 border border-orange-500/30 rounded-xl">
                  <div className="flex items-center gap-3">
                    <Loader2 className="w-5 h-5 text-orange-500 animate-spin" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-white">Verifying API endpoint...</p>
                      <p className="text-xs text-gray-400 mt-1">Testing connection to {apiConfig.url}</p>
                    </div>
                  </div>
                  <div className="mt-3 h-1 bg-gray-800 rounded-full overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-orange-600 to-amber-600 animate-progress" />
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ERP Connection Form */}
      {connectionMode === 'connection' && selectedPlatform?.id === 'erp' && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[60] flex items-center justify-center p-6 animate-fade-in">
          <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-2xl w-full max-h-[90vh] overflow-y-auto animate-slide-up shadow-2xl">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-2xl font-bold text-white">ERP / CRM Connection</h3>
              <button
                onClick={() => {
                  setConnectionMode(null)
                  setSelectedPlatform(null)
                }}
                className="p-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-all"
              >
                <X className="w-6 h-6" />
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-semibold text-gray-200 mb-2">ERP System</label>
                <select
                  value={erpConfig.system}
                  onChange={(e) => setErpConfig({...erpConfig, system: e.target.value})}
                  className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                >
                  <option value="sap">SAP</option>
                  <option value="oracle">Oracle ERP</option>
                  <option value="salesforce">Salesforce</option>
                  <option value="dynamics">Microsoft Dynamics</option>
                  <option value="custom">Custom ERP</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-semibold text-gray-200 mb-2">Connection String / Endpoint</label>
                <input
                  type="text"
                  value={erpConfig.connection_string}
                  onChange={(e) => setErpConfig({...erpConfig, connection_string: e.target.value})}
                  placeholder="https://erp.example.com/api or connection string"
                  className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">Username</label>
                  <input
                    type="text"
                    value={erpConfig.username}
                    onChange={(e) => setErpConfig({...erpConfig, username: e.target.value})}
                    placeholder="username"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-semibold text-gray-200 mb-2">Password</label>
                  <input
                    type="password"
                    value={erpConfig.password}
                    onChange={(e) => setErpConfig({...erpConfig, password: e.target.value})}
                    placeholder="password"
                    className="w-full px-4 py-3 border-2 border-gray-700 bg-gray-800 text-white rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                  />
                </div>
              </div>

              <button
                onClick={handleErpConnection}
                disabled={uploading || !erpConfig.connection_string}
                className="w-full mt-6 px-6 py-4 bg-gradient-to-r from-orange-600 to-amber-600 text-white rounded-xl font-semibold hover:from-orange-700 hover:to-amber-700 transition-all shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
              >
                {uploading ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    <span>Validating Connection...</span>
                  </>
                ) : (
                  <>
                    <Database className="w-5 h-5" />
                    <span>Connect to ERP System</span>
                  </>
                )}
              </button>
              
              {uploading && (
                <div className="mt-4 p-4 bg-orange-500/10 border border-orange-500/30 rounded-xl">
                  <div className="flex items-center gap-3">
                    <Loader2 className="w-5 h-5 text-orange-500 animate-spin" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-white">Verifying ERP connection...</p>
                      <p className="text-xs text-gray-400 mt-1">Testing connection to {erpConfig.system.toUpperCase()} system</p>
                    </div>
                  </div>
                  <div className="mt-3 h-1 bg-gray-800 rounded-full overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-orange-600 to-amber-600 animate-progress" />
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Platform Selection Modal */}
      {showPlatformSelect && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-6 animate-fade-in">
          <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-4xl w-full max-h-[90vh] overflow-y-auto animate-slide-up shadow-2xl">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-2xl font-bold text-white">Select Data Source</h3>
              <button
                onClick={() => setShowPlatformSelect(false)}
                className="p-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-all"
              >
                <X className="w-6 h-6" />
              </button>
            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {platforms.map(platform => (
                <button
                  key={platform.id}
                  onClick={() => handlePlatformSelect(platform)}
                  className="group relative p-6 bg-gray-800/50 border border-gray-700 rounded-xl hover:border-orange-500/50 hover:shadow-md transition-all hover:scale-105"
                >
                  <div
                    className={`inline-flex p-3 bg-gradient-to-br ${platform.color} rounded-lg mb-3 group-hover:scale-110 transition-transform`}
                  >
                    <div className="text-white">{platform.icon}</div>
                  </div>
                  <h4 className="text-white font-semibold mb-1">{platform.name}</h4>
                  <p className="text-sm text-gray-400">{platform.formats}</p>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

