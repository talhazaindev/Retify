import { useState } from 'react'
import { Upload, File, X, Database, Globe, Server, FileText, Image as ImageIcon, Sparkles } from 'lucide-react'
import axios from 'axios'

function UploadPage() {
  const [showSourceModal, setShowSourceModal] = useState(false) // Start with modal closed
  const [selectedSource, setSelectedSource] = useState(null)
  const [connectionMode, setConnectionMode] = useState(null) // 'file' or 'connection'
  const [files, setFiles] = useState([])
  const [uploading, setUploading] = useState(false)
  const [uploadStatus, setUploadStatus] = useState(null)
  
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
    headers: {},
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

  const dataSources = [
    {
      id: 'csv',
      name: 'CSV Files',
      icon: <FileText className="w-8 h-8" />,
      description: '.csv',
      color: 'emerald',
      fileOnly: true
    },
    {
      id: 'excel',
      name: 'Excel',
      icon: <FileText className="w-8 h-8" />,
      description: '.xls, .xlsx',
      color: 'emerald',
      fileOnly: true
    },
    {
      id: 'json',
      name: 'JSON Files',
      icon: <FileText className="w-8 h-8" />,
      description: '.json',
      color: 'amber',
      fileOnly: true
    },
    {
      id: 'pdf',
      name: 'PDF Documents',
      icon: <FileText className="w-8 h-8" />,
      description: '.pdf',
      color: 'red',
      fileOnly: true
    },
    {
      id: 'images',
      name: 'Images / Scans',
      icon: <ImageIcon className="w-8 h-8" />,
      description: '.jpg, .png, .tiff',
      color: 'purple',
      fileOnly: true
    },
    {
      id: 'sql',
      name: 'SQL Database',
      icon: <Database className="w-8 h-8" />,
      description: 'File or Connection',
      color: 'blue',
      fileOnly: false
    },
    {
      id: 'api',
      name: 'API Endpoint',
      icon: <Globe className="w-8 h-8" />,
      description: 'File or Connection',
      color: 'cyan',
      fileOnly: false
    },
    {
      id: 'erp',
      name: 'ERP / CRM',
      icon: <Server className="w-8 h-8" />,
      description: 'File or Connection',
      color: 'violet',
      fileOnly: false
    }
  ]

  const handleSourceSelect = (sourceId) => {
    const source = dataSources.find(s => s.id === sourceId)
    setSelectedSource(sourceId)
    
    if (source.fileOnly) {
      // File-only sources go directly to file upload
      setShowSourceModal(false)
      setConnectionMode('file')
    } else {
      // SQL, API, ERP need to choose file or connection
      setConnectionMode(null) // Will show choice modal
    }
  }

  const handleFileSelect = (e) => {
    const selectedFiles = Array.from(e.target.files)
    setFiles([...files, ...selectedFiles])
  }

  const removeFile = (index) => {
    setFiles(files.filter((_, i) => i !== index))
  }

  const handleFileUpload = async () => {
    if (files.length === 0) return

    setUploading(true)
    setUploadStatus(null)

    try {
      for (const file of files) {
        const formData = new FormData()
        formData.append('file', file)

        const response = await axios.post('/api/jobs/upload', formData, {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        })

        setUploadStatus({
          type: 'success',
          message: `File ${file.name} uploaded successfully! Job ID: ${response.data.id}`,
        })
      }

      setFiles([])
      setShowSourceModal(true)
      setSelectedSource(null)
    } catch (error) {
      setUploadStatus({
        type: 'error',
        message: error.response?.data?.detail || 'Upload failed',
      })
    } finally {
      setUploading(false)
    }
  }

  const handleSqlConnection = async () => {
    setUploading(true)
    try {
      const response = await axios.post('/api/jobs/connect-sql', sqlConfig)
      setUploadStatus({
        type: 'success',
        message: `SQL connection established! Job ID: ${response.data.id}`,
      })
      setShowSourceModal(true)
      setSelectedSource(null)
      setConnectionMode(null)
    } catch (error) {
      setUploadStatus({
        type: 'error',
        message: error.response?.data?.detail || 'SQL connection failed',
      })
    } finally {
      setUploading(false)
    }
  }

  const handleApiConnection = async () => {
    setUploading(true)
    try {
      const response = await axios.post('/api/jobs/connect-api', apiConfig)
      setUploadStatus({
        type: 'success',
        message: `API connection established! Job ID: ${response.data.id}`,
      })
      setShowSourceModal(true)
      setSelectedSource(null)
      setConnectionMode(null)
    } catch (error) {
      setUploadStatus({
        type: 'error',
        message: error.response?.data?.detail || 'API connection failed',
      })
    } finally {
      setUploading(false)
    }
  }

  const handleErpConnection = async () => {
    setUploading(true)
    try {
      const response = await axios.post('/api/jobs/connect-erp', erpConfig)
      setUploadStatus({
        type: 'success',
        message: `ERP connection established! Job ID: ${response.data.id}`,
      })
      setShowSourceModal(true)
      setSelectedSource(null)
      setConnectionMode(null)
    } catch (error) {
      setUploadStatus({
        type: 'error',
        message: error.response?.data?.detail || 'ERP connection failed',
      })
    } finally {
      setUploading(false)
    }
  }

  const getColorClasses = (color) => {
    const colors = {
      emerald: 'bg-emerald-100 text-emerald-600 border-emerald-200 hover:bg-emerald-50',
      amber: 'bg-amber-100 text-amber-600 border-amber-200 hover:bg-amber-50',
      red: 'bg-red-100 text-red-600 border-red-200 hover:bg-red-50',
      purple: 'bg-purple-100 text-purple-600 border-purple-200 hover:bg-purple-50',
      blue: 'bg-blue-100 text-blue-600 border-blue-200 hover:bg-blue-50',
      cyan: 'bg-cyan-100 text-cyan-600 border-cyan-200 hover:bg-cyan-50',
      violet: 'bg-violet-100 text-violet-600 border-violet-200 hover:bg-violet-50',
    }
    return colors[color] || colors.blue
  }

  // Connection Mode Choice Modal (for SQL, API, ERP)
  if (selectedSource && !connectionMode && !dataSources.find(s => s.id === selectedSource)?.fileOnly) {
    const source = dataSources.find(s => s.id === selectedSource)
    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
        <div className="bg-white rounded-2xl shadow-2xl p-8 max-w-md w-full mx-4">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-2xl font-bold text-gray-900">Choose Connection Method</h2>
            <button
              onClick={() => {
                setShowSourceModal(true)
                setSelectedSource(null)
              }}
              className="text-gray-400 hover:text-gray-600"
            >
              <X className="w-6 h-6" />
            </button>
          </div>

          <div className="space-y-4">
            <button
              onClick={() => setConnectionMode('file')}
              className="w-full p-6 border-2 border-gray-200 rounded-xl hover:border-indigo-500 hover:bg-indigo-50 transition-all text-left"
            >
              <div className="flex items-center space-x-4">
                <div className="w-12 h-12 bg-indigo-100 rounded-lg flex items-center justify-center text-indigo-600">
                  <Upload className="w-6 h-6" />
                </div>
                <div>
                  <h3 className="font-semibold text-gray-900">Upload File</h3>
                  <p className="text-sm text-gray-500">Upload SQL dump, API response, or ERP export file</p>
                </div>
              </div>
            </button>

            <button
              onClick={() => setConnectionMode('connection')}
              className="w-full p-6 border-2 border-gray-200 rounded-xl hover:border-indigo-500 hover:bg-indigo-50 transition-all text-left"
            >
              <div className="flex items-center space-x-4">
                <div className="w-12 h-12 bg-indigo-100 rounded-lg flex items-center justify-center text-indigo-600">
                  <Database className="w-6 h-6" />
                </div>
                <div>
                  <h3 className="font-semibold text-gray-900">Connect via Credentials</h3>
                  <p className="text-sm text-gray-500">Connect directly using connection details</p>
                </div>
              </div>
            </button>
          </div>
        </div>
      </div>
    )
  }

  // Source Selection Modal
  if (showSourceModal) {
    return (
      <div className="fixed inset-0 bg-gradient-to-br from-indigo-50 via-purple-50 to-pink-50 flex items-center justify-center z-50 p-4">
        <div className="bg-white rounded-2xl shadow-2xl p-8 max-w-5xl w-full max-h-[90vh] overflow-y-auto">
          <div className="flex items-center justify-between mb-8">
            <div>
              <h2 className="text-3xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
                Select Data Source
              </h2>
              <p className="text-gray-600 mt-2">Choose how you want to import your data</p>
            </div>
            <button
              onClick={() => setShowSourceModal(false)}
              className="text-gray-400 hover:text-gray-600 transition-colors"
            >
              <X className="w-6 h-6" />
            </button>
          </div>

          <div className="grid grid-cols-4 gap-4">
            {dataSources.map((source) => (
              <button
                key={source.id}
                onClick={() => handleSourceSelect(source.id)}
                className={`p-6 rounded-xl border-2 transition-all transform hover:scale-105 hover:shadow-lg ${getColorClasses(source.color)}`}
              >
                <div className="mb-3">
                  {source.icon}
                </div>
                <h3 className="font-semibold mb-1">{source.name}</h3>
                <p className="text-xs opacity-75">{source.description}</p>
              </button>
            ))}
          </div>
        </div>
      </div>
    )
  }

  // SQL Connection Form
  if (selectedSource === 'sql' && connectionMode === 'connection') {
    return (
      <div className="max-w-4xl">
        <div className="flex items-center justify-between mb-8">
          <h1 className="text-3xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
            SQL Database Connection
          </h1>
          <button
            onClick={() => {
              setShowSourceModal(true)
              setSelectedSource(null)
              setConnectionMode(null)
            }}
            className="text-gray-600 hover:text-gray-900"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        <div className="bg-white rounded-2xl shadow-xl p-8 border border-gray-100">
          <div className="space-y-6">
            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">
                Database Type
              </label>
              <select
                value={sqlConfig.db_type}
                onChange={(e) => setSqlConfig({...sqlConfig, db_type: e.target.value})}
                className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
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
                <label className="block text-sm font-semibold text-gray-700 mb-2">Host</label>
                <input
                  type="text"
                  value={sqlConfig.host}
                  onChange={(e) => setSqlConfig({...sqlConfig, host: e.target.value})}
                  placeholder="localhost"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">Port</label>
                <input
                  type="text"
                  value={sqlConfig.port}
                  onChange={(e) => setSqlConfig({...sqlConfig, port: e.target.value})}
                  placeholder="5432"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">Database Name</label>
              <input
                type="text"
                value={sqlConfig.database}
                onChange={(e) => setSqlConfig({...sqlConfig, database: e.target.value})}
                placeholder="database_name"
                className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">Username</label>
                <input
                  type="text"
                  value={sqlConfig.username}
                  onChange={(e) => setSqlConfig({...sqlConfig, username: e.target.value})}
                  placeholder="username"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">Password</label>
                <input
                  type="password"
                  value={sqlConfig.password}
                  onChange={(e) => setSqlConfig({...sqlConfig, password: e.target.value})}
                  placeholder="password"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
            </div>

            <button
              onClick={handleSqlConnection}
              disabled={uploading || !sqlConfig.host || !sqlConfig.database}
              className="w-full mt-6 px-6 py-4 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl font-semibold hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {uploading ? 'Connecting...' : 'Connect to Database'}
            </button>
          </div>
        </div>
      </div>
    )
  }

  // API Connection Form
  if (selectedSource === 'api' && connectionMode === 'connection') {
    return (
      <div className="max-w-4xl">
        <div className="flex items-center justify-between mb-8">
          <h1 className="text-3xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
            API Endpoint Connection
          </h1>
          <button
            onClick={() => {
              setShowSourceModal(true)
              setSelectedSource(null)
              setConnectionMode(null)
            }}
            className="text-gray-600 hover:text-gray-900"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        <div className="bg-white rounded-2xl shadow-xl p-8 border border-gray-100">
          <div className="space-y-6">
            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">API URL</label>
              <input
                type="url"
                value={apiConfig.url}
                onChange={(e) => setApiConfig({...apiConfig, url: e.target.value})}
                placeholder="https://api.example.com/data"
                className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
              />
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">HTTP Method</label>
              <select
                value={apiConfig.method}
                onChange={(e) => setApiConfig({...apiConfig, method: e.target.value})}
                className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
              >
                <option value="GET">GET</option>
                <option value="POST">POST</option>
                <option value="PUT">PUT</option>
                <option value="PATCH">PATCH</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">Authentication Type</label>
              <select
                value={apiConfig.auth_type}
                onChange={(e) => setApiConfig({...apiConfig, auth_type: e.target.value})}
                className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
              >
                <option value="none">None</option>
                <option value="api_key">API Key</option>
                <option value="bearer">Bearer Token</option>
                <option value="basic">Basic Auth</option>
              </select>
            </div>

            {apiConfig.auth_type === 'api_key' && (
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">API Key</label>
                <input
                  type="text"
                  value={apiConfig.api_key}
                  onChange={(e) => setApiConfig({...apiConfig, api_key: e.target.value})}
                  placeholder="your-api-key"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
            )}

            {apiConfig.auth_type === 'bearer' && (
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">Bearer Token</label>
                <input
                  type="password"
                  value={apiConfig.bearer_token}
                  onChange={(e) => setApiConfig({...apiConfig, bearer_token: e.target.value})}
                  placeholder="your-bearer-token"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
            )}

            <button
              onClick={handleApiConnection}
              disabled={uploading || !apiConfig.url}
              className="w-full mt-6 px-6 py-4 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl font-semibold hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {uploading ? 'Connecting...' : 'Connect to API'}
            </button>
          </div>
        </div>
      </div>
    )
  }

  // ERP Connection Form
  if (selectedSource === 'erp' && connectionMode === 'connection') {
    return (
      <div className="max-w-4xl">
        <div className="flex items-center justify-between mb-8">
          <h1 className="text-3xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
            ERP / CRM Connection
          </h1>
          <button
            onClick={() => {
              setShowSourceModal(true)
              setSelectedSource(null)
              setConnectionMode(null)
            }}
            className="text-gray-600 hover:text-gray-900"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        <div className="bg-white rounded-2xl shadow-xl p-8 border border-gray-100">
          <div className="space-y-6">
            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">ERP System</label>
              <select
                value={erpConfig.system}
                onChange={(e) => setErpConfig({...erpConfig, system: e.target.value})}
                className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
              >
                <option value="sap">SAP</option>
                <option value="oracle">Oracle ERP</option>
                <option value="salesforce">Salesforce</option>
                <option value="dynamics">Microsoft Dynamics</option>
                <option value="custom">Custom ERP</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">Connection String / Endpoint</label>
              <input
                type="text"
                value={erpConfig.connection_string}
                onChange={(e) => setErpConfig({...erpConfig, connection_string: e.target.value})}
                placeholder="https://erp.example.com/api or connection string"
                className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">Username</label>
                <input
                  type="text"
                  value={erpConfig.username}
                  onChange={(e) => setErpConfig({...erpConfig, username: e.target.value})}
                  placeholder="username"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">Password</label>
                <input
                  type="password"
                  value={erpConfig.password}
                  onChange={(e) => setErpConfig({...erpConfig, password: e.target.value})}
                  placeholder="password"
                  className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                />
              </div>
            </div>

            <button
              onClick={handleErpConnection}
              disabled={uploading || !erpConfig.connection_string}
              className="w-full mt-6 px-6 py-4 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl font-semibold hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {uploading ? 'Connecting...' : 'Connect to ERP System'}
            </button>
          </div>
        </div>
      </div>
    )
  }

  // Initial empty state - show upload button
  if (!selectedSource && !showSourceModal && files.length === 0 && !uploadStatus) {
    return (
      <div className="max-w-5xl">
        <div className="text-center py-20">
          <div className="mb-10">
            <div className="w-32 h-32 bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 rounded-3xl flex items-center justify-center mx-auto mb-8 shadow-2xl">
              <Sparkles className="w-16 h-16 text-white" />
            </div>
            <h1 className="text-5xl font-bold bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 bg-clip-text text-transparent mb-4">
              Upload Your Data
            </h1>
            <p className="text-xl text-gray-600 mb-2">Transform messy data into unified insights</p>
            <p className="text-gray-500">Choose from files, databases, APIs, or ERP systems</p>
          </div>
          
          <button
            onClick={() => setShowSourceModal(true)}
            className="px-12 py-6 bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 text-white rounded-2xl font-bold text-lg hover:from-indigo-700 hover:via-purple-700 hover:to-pink-700 transition-all shadow-2xl hover:shadow-3xl transform hover:scale-105"
          >
            <Upload className="w-6 h-6 inline-block mr-3" />
            Upload Files / Connect
          </button>
        </div>
      </div>
    )
  }

  // File Upload Interface (for all file-based sources)
  return (
    <div className="max-w-5xl">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-4xl font-bold bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 bg-clip-text text-transparent mb-2">
            Upload Data Files
          </h1>
          <p className="text-gray-600">Import your data files for processing and analysis</p>
        </div>
        <button
          onClick={() => {
            setShowSourceModal(true)
            setSelectedSource(null)
            setConnectionMode(null)
            setFiles([])
          }}
          className="px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl font-semibold hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg hover:shadow-xl"
        >
          Change Source
        </button>
      </div>

      {/* Upload Area */}
      <div className="bg-gradient-to-br from-white to-indigo-50 rounded-2xl shadow-xl p-12 mb-6 border-2 border-indigo-100">
        <div className="border-3 border-dashed border-indigo-300 rounded-2xl p-16 text-center hover:border-indigo-500 hover:bg-indigo-50/50 transition-all">
          <div className="w-24 h-24 bg-gradient-to-br from-indigo-500 to-purple-500 rounded-2xl flex items-center justify-center mx-auto mb-6 shadow-lg">
            <Upload className="w-12 h-12 text-white" />
          </div>
          <p className="text-2xl font-semibold text-gray-800 mb-3">
            Drag and drop files here
          </p>
          <p className="text-lg text-gray-600 mb-2">or</p>
          <p className="text-sm text-gray-500 mb-6">
            Supports CSV, Excel, PDF, JSON, SQL, Images, and more
          </p>
          <label className="inline-block px-8 py-4 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl cursor-pointer hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg hover:shadow-xl font-semibold text-lg">
            <Sparkles className="w-5 h-5 inline-block mr-2" />
            Select Files
            <input
              type="file"
              multiple
              className="hidden"
              onChange={handleFileSelect}
            />
          </label>
        </div>
      </div>

      {/* File List */}
      {files.length > 0 && (
        <div className="bg-white rounded-2xl shadow-xl p-8 mb-6 border border-gray-100">
          <h2 className="text-xl font-bold text-gray-900 mb-6">Selected Files</h2>
          <div className="space-y-3">
            {files.map((file, index) => (
              <div
                key={index}
                className="flex items-center justify-between p-4 bg-gradient-to-r from-gray-50 to-indigo-50 rounded-xl border border-gray-200 hover:border-indigo-300 transition-all"
              >
                <div className="flex items-center space-x-4">
                  <div className="w-12 h-12 bg-indigo-100 rounded-lg flex items-center justify-center">
                    <File className="w-6 h-6 text-indigo-600" />
                  </div>
                  <div>
                    <p className="font-semibold text-gray-900">{file.name}</p>
                    <p className="text-sm text-gray-500">
                      {(file.size / 1024 / 1024).toFixed(2)} MB
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => removeFile(index)}
                  className="text-red-500 hover:text-red-700 p-2 hover:bg-red-50 rounded-lg transition-all"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            ))}
          </div>
          <button
            onClick={handleFileUpload}
            disabled={uploading}
            className="mt-6 w-full px-6 py-4 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl font-semibold hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {uploading ? (
              <span className="flex items-center justify-center">
                <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Uploading...
              </span>
            ) : (
              'Upload Files'
            )}
          </button>
        </div>
      )}

      {/* Status Message */}
      {uploadStatus && (
        <div
          className={`p-6 rounded-xl shadow-lg ${
            uploadStatus.type === 'success'
              ? 'bg-gradient-to-r from-emerald-50 to-green-50 text-emerald-800 border-2 border-emerald-200'
              : 'bg-gradient-to-r from-red-50 to-pink-50 text-red-800 border-2 border-red-200'
          }`}
        >
          <div className="flex items-center space-x-3">
            {uploadStatus.type === 'success' ? (
              <svg className="w-6 h-6" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
              </svg>
            ) : (
              <svg className="w-6 h-6" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
              </svg>
            )}
            <p className="font-semibold">{uploadStatus.message}</p>
          </div>
        </div>
      )}

      {/* Empty State */}
      {files.length === 0 && !uploadStatus && (
        <div className="text-center py-12">
          <p className="text-gray-500">No files selected. Click "Select Files" or drag and drop files above.</p>
        </div>
      )}
    </div>
  )
}

export default UploadPage
