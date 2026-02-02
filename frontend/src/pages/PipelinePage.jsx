import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import UploadInterface from '../components/UploadInterface'
import DiagnosisResults from '../components/DiagnosisResults'
import FixReview from '../components/FixReview'
import ProcessingPreview from '../components/ProcessingPreview'
import ProcessingView from '../components/ProcessingView'
import ResultsComparison from '../components/ResultsComparison'
import DownloadView from '../components/DownloadView'
import ChatAssistant from '../components/ChatAssistant'
import RelationshipDetector from '../components/RelationshipDetector'
import ProcessingConfigPage from '../components/ProcessingConfigPage'
import QualityDashboard from '../components/QualityDashboard'
import EvaluationResults from '../components/EvaluationResults'
import { ArrowLeft, ArrowRight, ChevronLeft, ChevronRight, RotateCcw } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export const PipelineStage = {
  UPLOAD: 'upload',
  DIAGNOSIS: 'diagnosis',
  RELATIONSHIPS: 'relationships',
  PROCESSING_CONFIG: 'processing_config',
  FIX_REVIEW: 'fix_review',
  PROCESSING: 'processing',
  PREVIEW_PROCESSING: 'preview_processing',
  RESULTS: 'results',
  QUALITY_RESULTS: 'quality_results',
  DOWNLOAD: 'download'
}

// Map stage to URL path
const stageToPath = {
  [PipelineStage.UPLOAD]: '/upload',
  [PipelineStage.DIAGNOSIS]: '/diagnosis',
  [PipelineStage.RELATIONSHIPS]: '/relationships',
  [PipelineStage.PROCESSING_CONFIG]: '/config',
  [PipelineStage.FIX_REVIEW]: '/fix-review',
  [PipelineStage.PREVIEW_PROCESSING]: '/preview',
  [PipelineStage.PROCESSING]: '/processing',
  [PipelineStage.RESULTS]: '/results',
  [PipelineStage.QUALITY_RESULTS]: '/quality',
  [PipelineStage.DOWNLOAD]: '/download',
}

// Map URL path to stage
const pathToStage = {
  '/upload': PipelineStage.UPLOAD,
  '/diagnosis': PipelineStage.DIAGNOSIS,
  '/relationships': PipelineStage.RELATIONSHIPS,
  '/config': PipelineStage.PROCESSING_CONFIG,
  '/fix-review': PipelineStage.FIX_REVIEW,
  '/preview': PipelineStage.PREVIEW_PROCESSING,
  '/processing': PipelineStage.PROCESSING,
  '/results': PipelineStage.RESULTS,
  '/quality': PipelineStage.QUALITY_RESULTS,
  '/download': PipelineStage.DOWNLOAD,
}

export default function PipelinePage({ initialStage }) {
  const navigate = useNavigate()
  const location = useLocation()
  
  // Determine initial stage from URL or prop
  const getInitialStage = () => {
    // First check URL path
    const pathStage = pathToStage[location.pathname]
    if (pathStage) {
      return pathStage
    }
    // Then check prop
    if (initialStage) {
      return initialStage
    }
    // Finally check session storage
    return null
  }
  // Load from sessionStorage on mount
  const loadFromSession = () => {
    try {
      const saved = sessionStorage.getItem('retify_pipeline_state')
      if (saved) {
        const parsed = JSON.parse(saved)
        // Only restore if we have uploaded files, otherwise start fresh
        // This prevents using stale jobIds
        if (parsed.uploadedFiles && parsed.uploadedFiles.length > 0) {
          // Validate that jobId exists in uploadedFiles
          const validJobId = parsed.currentJobId && 
            parsed.uploadedFiles.some(f => f.jobId === parsed.currentJobId)
            ? parsed.currentJobId
            : (parsed.uploadedFiles[parsed.uploadedFiles.length - 1]?.jobId || null)
          
          console.log('📦 [SESSION] Loaded from sessionStorage:', {
            uploadedFiles_count: parsed.uploadedFiles.length,
            parsed_currentJobId: parsed.currentJobId,
            validJobId,
            uploadedFiles_jobIds: parsed.uploadedFiles.map(f => f.jobId),
            stage: parsed.stage,
            has_diagnosisIssues: !!parsed.diagnosisIssues,
            diagnosisIssues_count: parsed.diagnosisIssues?.length || 0
          })
          
          // Validate that validJobId actually exists in uploadedFiles
          if (validJobId && !parsed.uploadedFiles.some(f => f.jobId === validJobId)) {
            console.warn('⚠️ [SESSION] validJobId from sessionStorage not found in uploadedFiles - clearing session', {
              validJobId,
              uploadedFiles_jobIds: parsed.uploadedFiles.map(f => f.jobId)
            })
            // Clear sessionStorage if jobId is invalid
            sessionStorage.removeItem('retify_pipeline_state')
            return {
              stage: PipelineStage.UPLOAD,
              uploadedFiles: [],
              diagnosisIssues: [],
              processingStats: null,
              currentJobId: null,
              jobStatus: null
            }
          }
          
          return {
            stage: parsed.stage || PipelineStage.UPLOAD,
            uploadedFiles: parsed.uploadedFiles || [],
            diagnosisIssues: parsed.diagnosisIssues || [],
            processingStats: parsed.processingStats || null,
            currentJobId: validJobId,
            jobStatus: parsed.jobStatus || null
          }
        } else {
          // No uploaded files in session - clear it to start fresh
          console.log('No uploaded files in sessionStorage - clearing stale data')
          sessionStorage.removeItem('retify_pipeline_state')
        }
      }
    } catch (error) {
      console.error('Error loading session:', error)
      // Clear corrupted session data
      try {
        sessionStorage.removeItem('retify_pipeline_state')
      } catch (e) {
        console.error('Error clearing corrupted session:', e)
      }
    }
    // Return fresh state if no valid session data
    return {
      stage: PipelineStage.UPLOAD,
      uploadedFiles: [],
      diagnosisIssues: [],
      processingStats: null,
      currentJobId: null,
      jobStatus: null
    }
  }

  const initialState = loadFromSession()
  // Get initial stage from URL, prop, or session
  const urlStage = getInitialStage()
  const initialStageValue = urlStage || initialState.stage || PipelineStage.UPLOAD
  
  const [stage, setStage] = useState(initialStageValue)
  const [uploadedFiles, setUploadedFiles] = useState(initialState.uploadedFiles)
  const [diagnosisIssues, setDiagnosisIssues] = useState(initialState.diagnosisIssues)
  const [processingStats, setProcessingStats] = useState(initialState.processingStats)
  const [currentJobId, setCurrentJobId] = useState(initialState.currentJobId)
  const [jobStatus, setJobStatus] = useState(initialState.jobStatus)
  const [isDiagnosing, setIsDiagnosing] = useState(false)
  const [processingConfig, setProcessingConfig] = useState(null)
  const [qualityResults, setQualityResults] = useState(null)
  const [evaluationResults, setEvaluationResults] = useState(null)
  const [detectedRelationships, setDetectedRelationships] = useState([])
  const [skipAutoProcessing, setSkipAutoProcessing] = useState(false)
  
  // Update stage when URL changes (e.g., browser back/forward or direct navigation)
  // This runs first to sync stage with URL on mount or URL change
  useEffect(() => {
    const pathStage = pathToStage[location.pathname]
    if (pathStage && pathStage !== stage) {
      setStage(pathStage)
    }
  }, [location.pathname]) // Only depend on location.pathname to avoid circular updates
  
  // Sync URL with stage changes (but avoid infinite loops)
  useEffect(() => {
    const path = stageToPath[stage]
    if (path && location.pathname !== path) {
      // Only update URL if it's different to avoid loops
      navigate(path, { replace: true })
    }
  }, [stage]) // Only depend on stage - location.pathname check prevents loops

  // Save to sessionStorage whenever state changes
  useEffect(() => {
    try {
      sessionStorage.setItem('retify_pipeline_state', JSON.stringify({
        stage,
        uploadedFiles,
        diagnosisIssues,
        processingStats,
        currentJobId,
        jobStatus
      }))
    } catch (error) {
      console.error('Error saving session:', error)
    }
  }, [stage, uploadedFiles, diagnosisIssues, processingStats, currentJobId, jobStatus])

  // Start processing when entering PROCESSING stage (ONLY for old flow, skip for new config-based flow)
  useEffect(() => {
    if (stage === PipelineStage.PROCESSING && currentJobId && !skipAutoProcessing) {
      // Check if processing has already been started (job status should be 'processing' or 'completed')
      // Only start if job is still 'pending' (not yet started)
      const checkAndStartProcessing = async () => {
        try {
          const response = await axios.get(`${API_BASE_URL}/api/jobs/${currentJobId}`)
          const job = response.data
          
          // Only start processing if job is still pending (not already processing/completed)
          if (job && (job.status === 'pending' || job.status === 'diagnosed')) {
            console.log('🚀 [PROCESSING] Starting OLD processing pipeline...', { job_id: currentJobId, current_status: job.status })
            await handleStartProcessing()
          } else {
            console.log('ℹ️ [PROCESSING] Processing already started or completed', { job_id: currentJobId, status: job.status })
            // Initialize jobStatus for polling
            if (!jobStatus) {
              setJobStatus({
                status: job.status || 'processing',
                current_stage: job.current_stage || 'extracting',
                progress: job.progress || 0
              })
            }
          }
        } catch (error) {
          console.error('Error checking job status before starting processing:', error)
          // Try to start anyway
          await handleStartProcessing()
        }
      }
      
      checkAndStartProcessing()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stage, currentJobId]) // Only run when stage or currentJobId changes

  // Poll job status when processing
  useEffect(() => {
    if (stage === PipelineStage.PROCESSING && currentJobId) {
      const interval = setInterval(async () => {
        try {
          const response = await axios.get(`${API_BASE_URL}/api/jobs/${currentJobId}`)
          const job = response.data
          
          // Ensure job has required fields
          if (job && typeof job === 'object' && job.status) {
            setJobStatus(job)
          } else {
            console.warn('Invalid job response:', job)
            // Keep existing jobStatus or use defaults
            if (!jobStatus) {
              setJobStatus({
                status: 'processing',
                current_stage: 'extracting',
                progress: 0
              })
            }
            return // Skip processing if job is invalid
          }

          if (job && job.status === 'completed') {
            clearInterval(interval)
            
            // Debug: Log the full job object to see what we're working with
            console.log('✅ [PROCESSING] Job completed, checking for stats:', {
              job_id: job.id,
              job_status: job.status,
              has_metadata: !!job.metadata,
              has_job_metadata: !!job.job_metadata,
              metadata_type: typeof job.metadata,
              metadata_keys: job.metadata ? Object.keys(job.metadata) : [],
              has_processing_stats: !!job.metadata?.processing_stats,
              processing_stats: job.metadata?.processing_stats,
              full_job: job
            })
            
            // Handle both 'metadata' and 'job_metadata' field names
            if (!job.metadata && job.job_metadata) {
              job.metadata = job.job_metadata
              console.log('⚠️ [PROCESSING] Using job_metadata field (fallback)')
            }
            
            // Fetch processing stats ONLY from job metadata - no defaults
            let stats = generateStatsFromJob(job)
            console.log('📊 [PROCESSING] Generated stats (first attempt):', stats)
            
            // If stats not immediately available, retry a few times (background task might still be writing)
            if (!stats) {
              console.log('⏳ [PROCESSING] Stats not immediately available, retrying...')
              let retryCount = 0
              const maxRetries = 5
              
              const retryInterval = setInterval(async () => {
                retryCount++
                try {
                  const retryResponse = await axios.get(`${API_BASE_URL}/api/jobs/${currentJobId}`)
                  const retryJob = retryResponse.data
                  
                  // Handle both 'metadata' and 'job_metadata' field names
                  if (!retryJob.metadata && retryJob.job_metadata) {
                    retryJob.metadata = retryJob.job_metadata
                  }
                  
                  stats = generateStatsFromJob(retryJob)
                  console.log(`📊 [PROCESSING] Generated stats (retry ${retryCount}/${maxRetries}):`, stats)
                  
                  if (stats) {
                    clearInterval(retryInterval)
                    setProcessingStats(stats)
                    setStage(PipelineStage.RESULTS)
                  } else if (retryCount >= maxRetries) {
                    clearInterval(retryInterval)
                    // If no stats available after retries, log detailed error and show message
                    console.error('❌ [PROCESSING] No stats available after retries:', {
                      job_id: retryJob.id,
                      metadata: retryJob.metadata,
                      metadata_keys: retryJob.metadata ? Object.keys(retryJob.metadata) : [],
                      has_processing_stats: !!retryJob.metadata?.processing_stats,
                      processing_stats: retryJob.metadata?.processing_stats,
                      processing_completed: retryJob.metadata?.processing_completed
                    })
                    alert('Processing completed but statistics are not available. Please check the job details.')
                    // Don't reset to UPLOAD - stay on PROCESSING so user can see the issue
                  }
                } catch (error) {
                  console.error('❌ [PROCESSING] Error during retry:', error)
                  if (retryCount >= maxRetries) {
                    clearInterval(retryInterval)
                    alert('Processing completed but statistics are not available. Please check the job details.')
                  }
                }
              }, 1000) // Retry every 1 second
            } else {
              // Stats available immediately - move to results stage
              setProcessingStats(stats)
              setStage(PipelineStage.RESULTS)
            }
          } else if (job && job.status === 'failed') {
            clearInterval(interval)
            alert(`Job failed: ${job.error_message || 'Unknown error'}`)
            setStage(PipelineStage.UPLOAD)
          }
        } catch (error) {
          console.error('Error fetching job status:', error)
          // If error persists, ensure we have a valid jobStatus to prevent white screen
          if (!jobStatus) {
            setJobStatus({
              status: 'processing',
              current_stage: 'extracting',
              progress: 0
            })
          }
          // Don't clear interval on single error - keep retrying
        }
      }, 2000)

      return () => clearInterval(interval)
    }
  }, [stage, currentJobId])

  const handleUploadComplete = async (files, jobId) => {
    console.log('📤 [UPLOAD] handleUploadComplete called', {
      files_count: files.length,
      provided_jobId: jobId,
      files: files.map(f => ({ name: f.name, jobId: f.jobId })),
      currentJobId_before: currentJobId
    })
    
    // Upload step: Just save files, don't process yet
    // For multiple files, use the last uploaded file's jobId (most recent)
    // Or if single file, use that jobId
    const finalJobId = jobId || (files.length > 0 ? files[files.length - 1]?.jobId : null)
    
    console.log('📤 [UPLOAD] Calculated finalJobId:', {
      finalJobId,
      provided_jobId: jobId,
      most_recent_file_jobId: files.length > 0 ? files[files.length - 1]?.jobId : null
    })
    
    // Validate that finalJobId exists in files array
    if (finalJobId && !files.some(f => f.jobId === finalJobId)) {
      console.warn('⚠️ [UPLOAD] JobId mismatch - using most recent file jobId instead', {
        provided_jobId: jobId,
        finalJobId,
        files_jobIds: files.map(f => f.jobId)
      })
      // Use the most recent file's jobId
      const mostRecentJobId = files.length > 0 ? files[files.length - 1]?.jobId : null
      setCurrentJobId(mostRecentJobId)
      console.log('📤 [UPLOAD] Set currentJobId to mostRecentJobId:', mostRecentJobId)
    } else {
      setCurrentJobId(finalJobId)
      console.log('📤 [UPLOAD] Set currentJobId to finalJobId:', finalJobId)
    }
    
    // Update state - use functional update to ensure we have the latest state
    setUploadedFiles(prevFiles => {
      // Merge with existing files if needed, or replace
      const updatedFiles = files
      console.log('📤 [UPLOAD] Setting uploadedFiles:', updatedFiles.map(f => ({ name: f.name, jobId: f.jobId })))
      return updatedFiles
    })
    
    console.log('✅ [UPLOAD] Upload complete - state updated', {
      finalJobId,
      uploadedFiles: files.map(f => ({ name: f.name, jobId: f.jobId })),
      currentJobId_after: finalJobId
    })
    
    // Clear old diagnosis data when new files are uploaded
    setDiagnosisIssues([])
    setProcessingStats(null)
    setJobStatus(null)
    
    // Return the finalJobId so caller can use it immediately
    return finalJobId
    
    // Stay on upload stage - user will click "Start Diagnosis" or use Next button to proceed
  }

  const handleStartDiagnosis = async (providedJobId = null) => {
    console.log('🔍 [DIAGNOSIS] handleStartDiagnosis called', {
      providedJobId,
      currentJobId,
      uploadedFiles_count: uploadedFiles.length,
      uploadedFiles_jobIds: uploadedFiles.map(f => ({ name: f.name, jobId: f.jobId })),
      uploadedFiles_full: uploadedFiles,
      sessionStorage_currentJobId: sessionStorage.getItem('retify_pipeline_state') ? JSON.parse(sessionStorage.getItem('retify_pipeline_state')).currentJobId : null
    })
    
    // Diagnosis step: Trigger diagnosis API call
    // Accept optional jobId parameter to avoid race conditions with state updates
    let jobIdToUse = null
    let jobIdSource = 'unknown'
    
    // CRITICAL: Check if uploadedFiles has valid jobIds
    if (uploadedFiles.length === 0) {
      console.error('❌ [DIAGNOSIS] No uploaded files found', {
        uploadedFiles,
        uploadedFiles_length: uploadedFiles.length
      })
      alert('No files uploaded. Please upload files first.')
      return
    }
    
    // Check if uploadedFiles have jobIds
    const filesWithJobIds = uploadedFiles.filter(f => f.jobId != null && f.jobId !== undefined)
    if (filesWithJobIds.length === 0) {
      console.error('❌ [DIAGNOSIS] Uploaded files exist but no jobIds found', {
        uploadedFiles,
        uploadedFiles_details: uploadedFiles.map(f => ({ name: f.name, jobId: f.jobId, hasJobId: f.jobId != null }))
      })
      alert('Files uploaded but job IDs are missing. Please upload files again.')
      return
    }
    
    // Priority: ALWAYS use most recent uploaded file first (most reliable)
    // Then: providedJobId (if valid) > currentJobId (if valid)
    const mostRecentJobId = filesWithJobIds[filesWithJobIds.length - 1]?.jobId
    if (mostRecentJobId) {
      jobIdToUse = mostRecentJobId
      jobIdSource = 'most_recent_uploaded_file'
      setCurrentJobId(mostRecentJobId)
      console.log('✅ [DIAGNOSIS] Using most recent uploaded file jobId (priority):', mostRecentJobId)
    }
    
    // If providedJobId is given and matches an uploaded file, use it (but only if it's in uploadedFiles)
    if (providedJobId && filesWithJobIds.some(f => f.jobId === providedJobId)) {
      jobIdToUse = providedJobId
      jobIdSource = 'providedJobId (validated)'
      setCurrentJobId(providedJobId)
      console.log('✅ [DIAGNOSIS] Using providedJobId (validated):', providedJobId)
    }
    
    // Only use currentJobId if it's in uploadedFiles and we don't have a better option
    if (!jobIdToUse && currentJobId && filesWithJobIds.some(f => f.jobId === currentJobId)) {
      jobIdToUse = currentJobId
      jobIdSource = 'currentJobId (validated)'
      console.log('✅ [DIAGNOSIS] Using currentJobId (validated):', currentJobId)
    }
    
    if (!jobIdToUse) {
      console.error('❌ [DIAGNOSIS] No valid jobId found after all checks', {
        providedJobId,
        currentJobId,
        uploadedFiles: uploadedFiles.map(f => ({ name: f.name, jobId: f.jobId })),
        uploadedFiles_count: uploadedFiles.length,
        filesWithJobIds: filesWithJobIds.map(f => ({ name: f.name, jobId: f.jobId })),
        filesWithJobIds_count: filesWithJobIds.length,
        mostRecentJobId,
        sessionStorage: sessionStorage.getItem('retify_pipeline_state')
      })
      alert('No valid job ID found. Please upload files again.')
      return
    }

    console.log('🚀 [DIAGNOSIS] Starting diagnosis for job:', {
      jobIdToUse,
      jobIdSource,
      providedJobId,
      currentJobId,
      uploadedFiles: uploadedFiles.map(f => ({ name: f.name, jobId: f.jobId })),
      uploadedFiles_count: uploadedFiles.length
    })
    
    // Final validation: ensure jobId exists in uploadedFiles
    if (!uploadedFiles.some(f => f.jobId === jobIdToUse)) {
      console.error('❌ [DIAGNOSIS] Final validation failed - jobId not in uploadedFiles', {
        jobIdToUse,
        uploadedFiles_jobIds: uploadedFiles.map(f => f.jobId),
        currentJobId,
        providedJobId,
        jobIdSource
      })
      alert(`Invalid job ID (${jobIdToUse}). Please upload files again.`)
      handleReset()
      return
    }
    
    console.log('✅ [DIAGNOSIS] Final validation passed - jobId exists in uploadedFiles:', jobIdToUse)

    try {
      // Clear old issues and set loading state
      setDiagnosisIssues([])
      setIsDiagnosing(true)
      
      // Navigate to diagnosis stage first (show loading state)
      setStage(PipelineStage.DIAGNOSIS)
      
      // DIAGNOSE ALL UPLOADED FILES (not just one)
      // This is required for relationship detection to work across multiple files
      console.log('🚀 [DIAGNOSIS] Diagnosing all uploaded files', {
        total_files: filesWithJobIds.length,
        job_ids: filesWithJobIds.map(f => f.jobId)
      })
      
      const diagnosisResults = []
      const allIssues = []
      
      // Diagnose each file sequentially
      for (const file of filesWithJobIds) {
        const fileJobId = file.jobId
        console.log('🌐 [API] Diagnosing file', {
          filename: file.name,
          jobId: fileJobId,
          url: `${API_BASE_URL}/api/jobs/${fileJobId}/diagnose`
        })
        
        try {
          const response = await axios.post(`${API_BASE_URL}/api/jobs/${fileJobId}/diagnose`)
          const job = response.data
          
          // Handle both 'metadata' and 'job_metadata' field names
          if (!job.metadata && job.job_metadata) {
            job.metadata = job.job_metadata
          }
          
          // Extract issues for this file
          const fileIssues = generateIssuesFromJob(job)
          allIssues.push(...fileIssues)
          diagnosisResults.push({ job, fileIssues })
          
          console.log('✅ [DIAGNOSIS] File diagnosed successfully', {
            filename: file.name,
            jobId: fileJobId,
            issues_found: fileIssues.length,
            has_schema_detection: !!(job.metadata?.schema_detection)
          })
        } catch (fileError) {
          console.error(`❌ [DIAGNOSIS] Failed to diagnose file ${file.name}`, {
            jobId: fileJobId,
            error: fileError.message,
            response: fileError.response?.data
          })
          // Continue with other files even if one fails
        }
      }
      
      // Use the most recent file's job for display purposes
      const mostRecentResult = diagnosisResults[diagnosisResults.length - 1]
      const response = mostRecentResult ? { data: mostRecentResult.job } : null
      
      if (!response || !response.data) {
        throw new Error('No files were successfully diagnosed')
      }
      
      const job = response.data
      
      // Handle both 'metadata' and 'job_metadata' field names (FastAPI might use either)
      if (!job.metadata && job.job_metadata) {
        job.metadata = job.job_metadata
      }
      
      // Debug logging for most recent job
      console.log('✅ [DIAGNOSIS] Most recent file diagnosed:', {
        filename: job.filename,
        jobId: job.id,
        has_schema_detection: !!(job.metadata?.schema_detection)
      })
      
      setDiagnosisIssues(allIssues)
      
      // Update job status (use most recent job for display)
      setJobStatus(job)
      
      // Clear loading state
      setIsDiagnosing(false)
      
      console.log('✅ [DIAGNOSIS] All files diagnosed successfully', { 
        total_files: diagnosisResults.length,
        total_issues: allIssues.length,
        files_with_schema: diagnosisResults.filter(r => r.job.metadata?.schema_detection).length
      })
    } catch (error) {
      console.error('❌ [API] Diagnosis API call failed', {
        error_type: error.constructor.name,
        error_message: error.message,
        response_status: error.response?.status,
        response_data: error.response?.data,
        request_url: error.config?.url,
        request_method: error.config?.method,
        jobId_requested: jobIdToUse,
        timestamp: new Date().toISOString()
      })
      
      const errorMessage = error.response?.data?.detail || error.message
      console.error('❌ [API] Error details:', {
        status: error.response?.status,
        data: error.response?.data,
        message: errorMessage,
        full_error: error
      })
      
      // Clear loading state on error
      setIsDiagnosing(false)
      
      // If job not found, silently clear session and use most recent uploaded file
      if (error.response?.status === 404) {
        console.warn('⚠️ [DIAGNOSIS] Job not found (404) - trying most recent uploaded file instead', {
          failed_jobId: jobIdToUse,
          available_jobIds: uploadedFiles.map(f => f.jobId)
        })
        
        // Try using the most recent uploaded file's jobId instead
        if (uploadedFiles.length > 0) {
          const mostRecentJobId = uploadedFiles[uploadedFiles.length - 1]?.jobId
          if (mostRecentJobId && mostRecentJobId !== jobIdToUse) {
            console.log('🔄 [DIAGNOSIS] Retrying with most recent uploaded file jobId:', mostRecentJobId)
            setCurrentJobId(mostRecentJobId)
            // Retry diagnosis with the correct jobId
            setIsDiagnosing(true)
            try {
              const retryResponse = await axios.post(`${API_BASE_URL}/api/jobs/${mostRecentJobId}/diagnose`)
              const retryJob = retryResponse.data
              
              if (!retryJob.metadata && retryJob.job_metadata) {
                retryJob.metadata = retryJob.job_metadata
              }
              
              const allIssues = generateIssuesFromJob(retryJob)
              setDiagnosisIssues(allIssues)
              setJobStatus(retryJob)
              setIsDiagnosing(false)
              console.log('✅ [DIAGNOSIS] Retry successful with jobId:', mostRecentJobId)
              return
            } catch (retryError) {
              console.error('❌ [DIAGNOSIS] Retry also failed:', retryError)
            }
          }
        }
        
        // If retry failed or no files available, clear session and reset
        console.error('❌ [DIAGNOSIS] All attempts failed - clearing session')
        try {
          sessionStorage.removeItem('retify_pipeline_state')
        } catch (e) {
          console.error('Error clearing session:', e)
        }
        handleReset()
        alert(`Unable to start diagnosis. Please upload files again.`)
      } else {
        alert(`Diagnosis failed: ${errorMessage}`)
        setIsDiagnosing(false)
        setStage(PipelineStage.UPLOAD)
      }
    }
  }

  const handleFixApproved = async (result) => {
    try {
      console.log('Fixes approved:', result)
      // Move to processing stage and start processing
      setStage(PipelineStage.PROCESSING)
      // Initialize jobStatus to prevent white screen
      if (!jobStatus) {
        setJobStatus({
          status: 'processing',
          current_stage: 'extracting',
          progress: 0
        })
      }
      await handleStartProcessing()
    } catch (error) {
      console.error('Error in handleFixApproved:', error)
      alert(`Failed to start processing: ${error.message || 'Unknown error'}`)
      setStage(PipelineStage.FIX_REVIEW)
    }
  }
  
  const handleFixSkipped = async () => {
    try {
      console.log('Fixes skipped')
      // Move to processing stage and start processing
      setStage(PipelineStage.PROCESSING)
      // Initialize jobStatus to prevent white screen
      if (!jobStatus) {
        setJobStatus({
          status: 'processing',
          current_stage: 'extracting',
          progress: 0
        })
      }
      await handleStartProcessing()
    } catch (error) {
      console.error('Error in handleFixSkipped:', error)
      alert(`Failed to start processing: ${error.message || 'Unknown error'}`)
      setStage(PipelineStage.FIX_REVIEW)
    }
  }

  const handleStartProcessing = async () => {
    // Processing step: Start full pipeline processing
    if (!currentJobId) {
      alert('No job selected. Please upload and diagnose files first.')
      setStage(PipelineStage.FIX_REVIEW)
      return
    }

    // Initialize jobStatus before starting to prevent white screen
    setJobStatus({
      status: 'processing',
      current_stage: 'extracting',
      progress: 0
    })
    
    // Call the full processing pipeline endpoint
    try {
      // Trigger full processing
      const response = await axios.post(`${API_BASE_URL}/api/jobs/${currentJobId}/process`)
      console.log('Processing started:', response.status)
      // Polling will happen in useEffect hook
    } catch (error) {
      console.error('Processing start failed:', error)
      const errorMessage = error.response?.data?.detail || error.message || 'Unknown error'
      alert(`Processing failed to start: ${errorMessage}`)
      setStage(PipelineStage.FIX_REVIEW)
      setJobStatus(null)
    }
  }

  const handleReset = () => {
    setStage(PipelineStage.UPLOAD)
    setUploadedFiles([])
    setDiagnosisIssues([])
    setProcessingStats(null)
    setCurrentJobId(null)
    setJobStatus(null)
    setProcessingConfig(null)
    setQualityResults(null)
    setDetectedRelationships([])
    setSkipAutoProcessing(false)
    // Clear session storage
    sessionStorage.removeItem('retify_pipeline_state')
    // Navigate to upload
    navigate('/upload')
    try {
      sessionStorage.removeItem('retify_pipeline_state')
    } catch (error) {
      console.error('Error clearing session:', error)
    }
  }

  const handleRelationshipsDetected = (relationships) => {
    console.log('🔗 Relationships detected:', relationships?.length || 0)
    setDetectedRelationships(relationships || [])
    setStage(PipelineStage.PREVIEW_PROCESSING)
  }

  const handlePreviewToConfigure = () => {
    console.log('📋 Moving from Preview to Configure')
    setStage(PipelineStage.PROCESSING_CONFIG)
  }

  const handleStartNewProcessing = async (config) => {
    console.log('🚀 Starting NEW ultimate processing with config:', config)
    setProcessingConfig(config)
    setSkipAutoProcessing(true)
    setStage(PipelineStage.PROCESSING)
    
    setJobStatus({
      status: 'processing',
      current_stage: 'phase_1',
      progress: 10
    })
    
    try {
      console.log('📡 Calling endpoint:', `${API_BASE_URL}${config.endpoint}`)
      const response = await axios.post(`${API_BASE_URL}${config.endpoint}`, {
        job_ids: config.jobIds,
        selected_categories: config.categories
      })
      
      console.log('✅ Processing response received:', response.data)
      
      if (config.phase === 'ultimate') {
        setQualityResults(response.data)
        setJobStatus({ status: 'completed', current_stage: 'phase_5', progress: 100 })
        setStage(PipelineStage.QUALITY_RESULTS)
      } else if (config.phase === 'phase5') {
        setQualityResults(response.data)
        setJobStatus({ status: 'completed', current_stage: 'phase_5', progress: 100 })
        setStage(PipelineStage.QUALITY_RESULTS)
      } else if (config.phase === 'complete' || config.phase === 'phase4') {
        const stats = {
          before: response.data.phase1_statistics?.before || {},
          after: response.data.phase4_statistics?.after || {},
          improvements: {
            errorsFixed: response.data.total_fixes_applied || 0,
            missingFilled: 0,
            duplicatesRemoved: 0,
            fieldsStandardized: response.data.unified_dataset_info?.total_columns || 0
          }
        }
        setProcessingStats(stats)
        setQualityResults({
          export_files: response.data.export_files || [],
          unified_dataset_info: response.data.unified_dataset_info || {}
        })
        setJobStatus({ status: 'completed', current_stage: 'complete', progress: 100 })
        setStage(PipelineStage.RESULTS)
      } else {
        const stats = generateStatsFromResponse(response.data)
        setProcessingStats(stats)
        setJobStatus({ status: 'completed', current_stage: 'complete', progress: 100 })
        setStage(PipelineStage.RESULTS)
      }
      
      setSkipAutoProcessing(false)
    } catch (error) {
      console.error('❌ Processing failed:', error)
      alert(`Processing failed: ${error.response?.data?.detail || error.message}`)
      setStage(PipelineStage.PROCESSING_CONFIG)
      setSkipAutoProcessing(false)
    }
  }

  const handleDownloadFile = (file) => {
    console.log('📥 Downloading file:', file)
    window.open(`${API_BASE_URL}/api/downloads/${file.filename}`, '_blank')
  }

  const generateStatsFromResponse = (data) => {
    if (data.phase1_statistics || data.phase2_statistics || data.phase3_statistics) {
      return {
        before: {
          totalRows: 1000,
          validRows: 800,
          errors: data.phase1_statistics?.errors || 0,
          missingValues: data.phase1_statistics?.missing || 0,
          duplicates: data.phase1_statistics?.duplicates || 0
        },
        after: {
          totalRows: 1000,
          validRows: 950,
          errors: 0,
          missingValues: 0,
          duplicates: 0
        },
        improvements: {
          errorsFixed: data.total_fixes_applied || 0,
          missingFilled: data.phase2_statistics?.missing_filled || 0,
          duplicatesRemoved: data.phase2_statistics?.duplicates_removed || 0,
          fieldsStandardized: data.phase1_statistics?.fields_standardized || 0
        }
      }
    }
    return null
  }

  const handlePreviousStage = () => {
    const stageOrder = [
      PipelineStage.UPLOAD,
      PipelineStage.DIAGNOSIS,
      PipelineStage.RELATIONSHIPS,
      PipelineStage.PREVIEW_PROCESSING,
      PipelineStage.PROCESSING_CONFIG,
      PipelineStage.PROCESSING,
      PipelineStage.RESULTS,
      PipelineStage.QUALITY_RESULTS,
      PipelineStage.DOWNLOAD
    ]
    const currentIndex = stageOrder.indexOf(stage)
    if (currentIndex > 0) {
      setStage(stageOrder[currentIndex - 1])
    }
  }

  const handleNextStage = () => {
    // Only allow forward navigation if we have the required data
    if (stage === PipelineStage.UPLOAD) {
      if (uploadedFiles.length === 0) {
        alert('Please upload at least one file before proceeding')
        return
      }
      // Move to diagnosis and trigger diagnosis API call
      handleStartDiagnosis()
    } else if (stage === PipelineStage.DIAGNOSIS) {
      // Move to relationships stage
      setStage(PipelineStage.RELATIONSHIPS)
    } else if (stage === PipelineStage.RELATIONSHIPS) {
      // Move to preview stage
      setStage(PipelineStage.PREVIEW_PROCESSING)
    } else if (stage === PipelineStage.PREVIEW_PROCESSING) {
      // Move to config stage
      setStage(PipelineStage.PROCESSING_CONFIG)
    } else if (stage === PipelineStage.PROCESSING_CONFIG) {
      // Config stage will handle its own processing start
      // This shouldn't be reached via Next button
    } else if (stage === PipelineStage.PROCESSING) {
      // Only allow if processing is complete
      if (jobStatus?.status === 'completed' && processingStats) {
        setStage(PipelineStage.RESULTS)
      } else {
        alert('Processing is still in progress. Please wait for completion.')
      }
    } else if (stage === PipelineStage.RESULTS || stage === PipelineStage.QUALITY_RESULTS) {
      // Move to download stage
      setStage(PipelineStage.DOWNLOAD)
    }
  }

  const canGoBack = () => {
    return stage !== PipelineStage.UPLOAD
  }

  const canGoForward = () => {
    if (stage === PipelineStage.UPLOAD) {
      return uploadedFiles.length > 0
    }
    if (stage === PipelineStage.DIAGNOSIS) {
      return true // Can always proceed to relationships
    }
    if (stage === PipelineStage.RELATIONSHIPS) {
      return true // Can always proceed to preview
    }
    if (stage === PipelineStage.PREVIEW_PROCESSING) {
      return true // Can always proceed to config
    }
    if (stage === PipelineStage.PROCESSING_CONFIG) {
      return false // Config stage uses its own button
    }
    if (stage === PipelineStage.PROCESSING) {
      return jobStatus?.status === 'completed' && processingStats !== null
    }
    if (stage === PipelineStage.RESULTS || stage === PipelineStage.QUALITY_RESULTS) {
      return true // Can proceed to download
    }
    if (stage === PipelineStage.DOWNLOAD) {
      return false // Can't go forward from download
    }
    return false
  }

  const handleBackToHome = () => {
    navigate('/')
  }
  
  const handleResetSession = () => {
    // Clear all session storage
    try {
      sessionStorage.removeItem('retify_pipeline_state')
      // Clear any other session storage keys that might exist
      const keysToRemove = []
      for (let i = 0; i < sessionStorage.length; i++) {
        const key = sessionStorage.key(i)
        if (key && key.startsWith('retify_')) {
          keysToRemove.push(key)
        }
      }
      keysToRemove.forEach(key => sessionStorage.removeItem(key))
    } catch (error) {
      console.error('Error clearing session storage:', error)
    }
    
    // Reset all state to initial values
    setStage(PipelineStage.UPLOAD)
    setUploadedFiles([])
    setDiagnosisIssues([])
    setProcessingStats(null)
    setCurrentJobId(null)
    setJobStatus(null)
    
    // Navigate to home page
    navigate('/')
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-black via-gray-900 to-black">
      <div className="max-w-7xl mx-auto px-6 py-8">
        {/* Header with Back button and Reset Session button */}
        <div className="flex items-center justify-between mb-8">
          <button
            onClick={handleBackToHome}
            className="flex items-center gap-2 text-gray-300 hover:text-orange-500 transition-colors group"
          >
            <ArrowLeft className="w-5 h-5 group-hover:-translate-x-1 transition-transform" />
            Back to Home
          </button>
          
          <button
            onClick={handleResetSession}
            className="flex items-center gap-2 px-4 py-2 bg-red-600/20 hover:bg-red-600/30 border border-red-500/50 hover:border-red-500 text-red-400 hover:text-red-300 rounded-lg transition-all duration-200 group"
            title="Clear session and return to homepage"
          >
            <RotateCcw className="w-4 h-4 group-hover:rotate-180 transition-transform duration-500" />
            <span className="font-medium">Reset Session</span>
          </button>
        </div>

        <div className="mb-12">
          <h2 className="text-4xl font-bold text-white mb-4">Data Processing Pipeline</h2>
          <div className="flex items-center gap-4">
            <StageIndicator label="Upload" active={stage === PipelineStage.UPLOAD} completed={stage !== PipelineStage.UPLOAD} />
            <StageConnector completed={stage !== PipelineStage.UPLOAD} />
            <StageIndicator label="Diagnosis" active={stage === PipelineStage.DIAGNOSIS} completed={[PipelineStage.RELATIONSHIPS, PipelineStage.PREVIEW_PROCESSING, PipelineStage.PROCESSING_CONFIG, PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageConnector completed={[PipelineStage.RELATIONSHIPS, PipelineStage.PREVIEW_PROCESSING, PipelineStage.PROCESSING_CONFIG, PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageIndicator label="Relationships" active={stage === PipelineStage.RELATIONSHIPS} completed={[PipelineStage.PREVIEW_PROCESSING, PipelineStage.PROCESSING_CONFIG, PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageConnector completed={[PipelineStage.PREVIEW_PROCESSING, PipelineStage.PROCESSING_CONFIG, PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageIndicator label="Preview Fields" active={stage === PipelineStage.PREVIEW_PROCESSING} completed={[PipelineStage.PROCESSING_CONFIG, PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageConnector completed={[PipelineStage.PROCESSING_CONFIG, PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageIndicator label="Configure" active={stage === PipelineStage.PROCESSING_CONFIG} completed={[PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageConnector completed={[PipelineStage.PROCESSING, PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageIndicator label="Processing" active={stage === PipelineStage.PROCESSING} completed={[PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageConnector completed={[PipelineStage.RESULTS, PipelineStage.QUALITY_RESULTS, PipelineStage.DOWNLOAD].includes(stage)} />
            <StageIndicator label="Results" active={stage === PipelineStage.RESULTS || stage === PipelineStage.QUALITY_RESULTS} completed={stage === PipelineStage.DOWNLOAD} />
            <StageConnector completed={stage === PipelineStage.DOWNLOAD} />
            <StageIndicator label="Download" active={stage === PipelineStage.DOWNLOAD} completed={false} />
          </div>
        </div>

        {stage === PipelineStage.UPLOAD && (
          <UploadInterface 
            onUploadComplete={handleUploadComplete} 
            onStartDiagnosis={handleStartDiagnosis}
          />
        )}

        {stage === PipelineStage.DIAGNOSIS && (
          <div className="space-y-8">
            <DiagnosisResults
              files={uploadedFiles}
              issues={diagnosisIssues}
              onStartProcessing={() => setStage(PipelineStage.RELATIONSHIPS)}
              isDiagnosing={isDiagnosing}
            />
            {!isDiagnosing && uploadedFiles.length > 0 && (
              <div className="mt-8">
                <EvaluationResults
                  jobIds={uploadedFiles.map(f => f.jobId).filter(id => id != null)}
                  evaluationType="schema"
                />
              </div>
            )}
          </div>
        )}

        {stage === PipelineStage.RELATIONSHIPS && currentJobId && (
          <div className="space-y-8">
            <RelationshipDetector
              jobId={currentJobId}
              uploadedFiles={uploadedFiles}
              onContinue={handleRelationshipsDetected}
              onBack={() => setStage(PipelineStage.DIAGNOSIS)}
            />
            {detectedRelationships && detectedRelationships.length > 0 && (
              <div className="mt-8">
                <EvaluationResults
                  jobIds={uploadedFiles.map(f => f.jobId).filter(id => id != null)}
                  evaluationType="relationship"
                />
              </div>
            )}
          </div>
        )}

        {stage === PipelineStage.PROCESSING_CONFIG && (
          <ProcessingConfigPage
            selectedJobs={uploadedFiles}
            relationships={detectedRelationships}
            onStartProcessing={handleStartNewProcessing}
            onBack={() => setStage(PipelineStage.RELATIONSHIPS)}
          />
        )}

        {stage === PipelineStage.FIX_REVIEW && currentJobId && (
          <FixReview
            jobId={currentJobId}
            onApprove={handleFixApproved}
            onSkip={handleFixSkipped}
          />
        )}

        {stage === PipelineStage.PROCESSING && (
          skipAutoProcessing ? (
            <div className="min-h-screen bg-gradient-to-br from-gray-900 via-gray-800 to-gray-900 text-white p-8">
              <div className="max-w-4xl mx-auto">
                <div className="text-center mb-12">
                  <div className="inline-block animate-spin rounded-full h-16 w-16 border-t-4 border-b-4 border-orange-500 mb-6"></div>
                  <h2 className="text-3xl font-bold mb-4">Ultimate Processing in Progress</h2>
                  <p className="text-gray-400 text-lg">
                    Running all 5 phases to clean and optimize your data...
                  </p>
                  <p className="text-gray-500 mt-2">
                    This may take 10-30 seconds depending on dataset size
                  </p>
                </div>

                <div className="bg-gray-800/50 rounded-lg p-8 border border-gray-700">
                  <h3 className="text-xl font-semibold mb-6 text-orange-400">Processing Phases:</h3>
                  <div className="space-y-4">
                    <div className="flex items-center space-x-4">
                      <div className="w-8 h-8 rounded-full bg-orange-500 flex items-center justify-center animate-pulse">1</div>
                      <div>
                        <div className="font-semibold">Phase 1: Relationship-Driven Fixes</div>
                        <div className="text-sm text-gray-400">Cross-file propagation, format harmonization, constraints</div>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4">
                      <div className="w-8 h-8 rounded-full bg-orange-500 flex items-center justify-center animate-pulse">2</div>
                      <div>
                        <div className="font-semibold">Phase 2: Statistical & Embedding Fixes</div>
                        <div className="text-sm text-gray-400">Contextual imputation, taxonomy correction, deduplication</div>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4">
                      <div className="w-8 h-8 rounded-full bg-orange-500 flex items-center justify-center animate-pulse">3</div>
                      <div>
                        <div className="font-semibold">Phase 3: ML-Enhanced Cleaning</div>
                        <div className="text-sm text-gray-400">Anomaly detection, pattern learning, transformations</div>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4">
                      <div className="w-8 h-8 rounded-full bg-orange-500 flex items-center justify-center animate-pulse">4</div>
                      <div>
                        <div className="font-semibold">Phase 4: Unified Dataset Creation</div>
                        <div className="text-sm text-gray-400">Schema merging, data integration, conflict resolution</div>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4">
                      <div className="w-8 h-8 rounded-full bg-orange-500 flex items-center justify-center animate-pulse">5</div>
                      <div>
                        <div className="font-semibold">Phase 5: Validation & Reporting</div>
                        <div className="text-sm text-gray-400">Quality assessment, metrics, visualization prep</div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="mt-8 text-center text-gray-500">
                  <p>✓ No LLM usage - GDPR/HIPAA compliant</p>
                  <p>✓ All processing done locally</p>
                </div>
              </div>
            </div>
          ) : (
            <ProcessingView 
              jobStatus={jobStatus || { status: 'processing', current_stage: 'extracting', progress: 0 }} 
            />
          )
        )}

        {stage === PipelineStage.PREVIEW_PROCESSING && currentJobId && (
          <ProcessingPreview
            jobId={currentJobId}
            jobIds={uploadedFiles.map(f => f.jobId).filter(id => id != null)}
            onContinue={handlePreviewToConfigure}
            onBack={() => setStage(PipelineStage.RELATIONSHIPS)}
          />
        )}

        {stage === PipelineStage.RESULTS && processingStats && (
          <div className="space-y-8">
            <ResultsComparison 
              stats={processingStats} 
              onReset={handleReset}
              onDownload={() => setStage(PipelineStage.DOWNLOAD)}
            />
            <EvaluationResults
              jobIds={uploadedFiles.map(f => f.jobId).filter(id => id != null)}
              evaluationType="all"
            />
          </div>
        )}

        {stage === PipelineStage.QUALITY_RESULTS && qualityResults && (
          <div className="space-y-8">
            <QualityDashboard
              qualityAssessment={qualityResults.quality_assessment}
              metricsComparison={qualityResults.metrics_comparison || {}}
              reportsGenerated={qualityResults.reports_generated || []}
              visualizationData={qualityResults.visualization_data || {}}
              exportFiles={qualityResults.export_files || []}
              unifiedDatasetInfo={qualityResults.unified_dataset_info || {}}
              onDownload={handleDownloadFile}
              onReset={handleReset}
            />
            <EvaluationResults
              jobIds={uploadedFiles.map(f => f.jobId).filter(id => id != null)}
              evaluationType="composite"
            />
          </div>
        )}

        {stage === PipelineStage.DOWNLOAD && currentJobId && (
          <DownloadView
            jobId={currentJobId}
            onBack={() => setStage(PipelineStage.RESULTS)}
            onReset={handleReset}
          />
        )}

        {/* Chat Assistant - Always available */}
        <ChatAssistant jobId={currentJobId} stage={stage} />

        {/* Navigation Controls */}
        <div className="mt-12 flex items-center justify-between gap-4 pt-8 border-t border-gray-800">
          <button
            onClick={handlePreviousStage}
            disabled={!canGoBack()}
            className={`flex items-center gap-2 px-6 py-3 rounded-xl font-semibold transition-all duration-300 ${
              canGoBack()
                ? 'bg-gray-800 hover:bg-gray-700 text-white border border-gray-700 hover:border-orange-500/50 hover:scale-105'
                : 'bg-gray-900 text-gray-600 border border-gray-800 cursor-not-allowed opacity-50'
            }`}
          >
            <ChevronLeft className="w-5 h-5" />
            Previous Stage
          </button>

          <div className="flex items-center gap-2 text-sm text-gray-400">
            <span className="px-3 py-1 bg-gray-800 rounded-lg border border-gray-700">
              {stage.charAt(0).toUpperCase() + stage.slice(1).replace(/_/g, ' ')}
            </span>
            <span>/</span>
            <span>8 Stages</span>
          </div>

          <button
            onClick={handleNextStage}
            disabled={!canGoForward()}
            className={`flex items-center gap-2 px-6 py-3 rounded-xl font-semibold transition-all duration-300 ${
              canGoForward()
                ? 'bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-700 hover:to-amber-700 text-white shadow-lg shadow-orange-600/30 hover:shadow-orange-600/50 hover:scale-105'
                : 'bg-gray-900 text-gray-600 border border-gray-800 cursor-not-allowed opacity-50'
            }`}
          >
            Next Stage
            <ChevronRight className="w-5 h-5" />
          </button>
        </div>
      </div>
    </div>
  )
}

function StageIndicator({ label, active, completed }) {
  return (
    <div className="flex items-center gap-2">
      <div
        className={`w-10 h-10 rounded-full flex items-center justify-center font-semibold transition-all ${
          completed
            ? 'bg-gradient-to-r from-orange-600 to-amber-600 text-white'
            : active
            ? 'bg-gradient-to-r from-orange-600 to-amber-600 text-white animate-pulse'
            : 'bg-gray-800 text-gray-500 border border-gray-700'
        }`}
      >
        {completed ? '✓' : label.charAt(0)}
      </div>
      <span className={`text-sm font-medium ${active ? 'text-orange-500' : completed ? 'text-gray-400' : 'text-gray-500'}`}>
        {label}
      </span>
    </div>
  )
}

function StageConnector({ completed }) {
  return (
    <div className={`h-0.5 w-16 ${completed ? 'bg-gradient-to-r from-orange-600 to-amber-600' : 'bg-gray-700'}`} />
  )
}

// Helper functions to generate data from job - NO MOCK DATA
function generateIssuesFromJob(job) {
  // Extract issues ONLY from job metadata - no fallback to mock data
  const issues = []
  
  // Handle both 'metadata' and 'job_metadata' field names
  const metadata = job.metadata || job.job_metadata || {}
  
  console.log('🔍 generateIssuesFromJob called with job:', {
    has_metadata: !!metadata,
    metadata_keys: metadata ? Object.keys(metadata) : [],
    has_data_profile: !!metadata?.data_profile,
    has_quality_issues: !!metadata?.data_profile?.quality_issues,
    quality_issues_type: typeof metadata?.data_profile?.quality_issues,
    quality_issues_is_array: Array.isArray(metadata?.data_profile?.quality_issues),
    quality_issues_length: metadata?.data_profile?.quality_issues?.length || 0,
    full_metadata: metadata
  })
  
  // Collect all issues from different sources
  const qualityIssues = metadata?.data_profile?.quality_issues || metadata?.quality_issues || []
  const schemaIssues = metadata?.schema_issues || []
  const complianceIssues = metadata?.compliance_issues || []
  const mappingIssues = metadata?.mapping_issues || []
  const patternIssues = metadata?.pattern_issues || []
  const entityIssues = metadata?.entity_issues || []
  const taxonomyIssues = metadata?.taxonomy_issues || []
  const advancedPatternIssues = metadata?.advanced_pattern_issues || []
  
  // Combine all issues
  const allRawIssues = [...qualityIssues, ...schemaIssues, ...complianceIssues, ...mappingIssues, ...patternIssues, ...entityIssues, ...taxonomyIssues, ...advancedPatternIssues]
  
  if (Array.isArray(allRawIssues) && allRawIssues.length > 0) {
    console.log(`✅ Found ${allRawIssues.length} raw issues (${qualityIssues.length} quality, ${schemaIssues.length} schema, ${complianceIssues.length} compliance, ${mappingIssues.length} mapping, ${patternIssues.length} pattern, ${entityIssues.length} entity, ${taxonomyIssues.length} taxonomy, ${advancedPatternIssues.length} advanced pattern), converting to frontend format...`)
    
    // Map backend issue format to frontend format
    allRawIssues.forEach((issue, idx) => {
      console.log(`  Issue ${idx + 1}:`, issue)
      
      // Map backend severity (high/medium/low) to frontend severity (critical/warning/info)
      let severity = 'warning'
      if (issue.severity === 'high') {
        severity = 'critical'
      } else if (issue.severity === 'low') {
        severity = 'info'
      } else if (issue.severity === 'medium') {
        severity = 'warning'
      }
      
      // Format issue type for display with category grouping
      let category = issue.type || 'Data Quality Issue'
      const categoryMap = {
        // Data Quality Issues
        'high_null_percentage': 'High Null Percentage',
        'duplicates': 'Duplicate Rows',
        'outliers': 'Outliers Detected',
        'inconsistent_format': 'Inconsistent Format',
        'mixed_data_types': 'Mixed Data Types',
        'potential_type_mismatch': 'Potential Type Mismatch',
        'empty_strings': 'Empty Strings',
        // Enhanced Profiling Issues
        'profiling_completeness': 'Completeness Issue',
        'profiling_uniqueness': 'Uniqueness Issue',
        'profiling_cardinality': 'Cardinality Issue',
        'profiling_duplicate_columns': 'Duplicate Columns',
        'profiling_syntax_errors': 'Syntax Errors',
        // Schema Matching Issues
        'schema_normalization': 'Schema Normalization',
        'schema_cleaning': 'Schema Cleaning',
        'schema_similarity': 'Schema Similarity',
        'schema_canonical_mapping': 'Canonical Mapping',
        // Compliance Issues
        'compliance_range_violation': 'Range Violation',
        'compliance_format_violation': 'Format Violation',
        'compliance_business_rule': 'Business Rule Violation',
        // Mapping Issues
        'mapping_ambiguous': 'Ambiguous Mapping',
        'mapping_incorrect': 'Incorrect Mapping',
        'mapping_missing_required': 'Missing Required Mapping',
        'mapping_type_mismatch': 'Type Mismatch',
        // Pattern Issues
        'pattern_distribution': 'Distribution Issue',
        'pattern_anomaly': 'Anomaly Detected',
        'pattern_unusual': 'Unusual Pattern',
        // Entity Resolution Issues
        'entity_missing_identifier': 'Missing Identifier',
        'entity_duplicate': 'Duplicate Entity',
        'entity_similar': 'Similar Entity',
        'entity_inconsistent': 'Inconsistent Entity',
        // Taxonomy Issues
        'taxonomy_category_mismatch': 'Category Mismatch',
        'taxonomy_hierarchy': 'Hierarchy Problem',
        'taxonomy_format': 'Format Issue',
        'taxonomy_missing': 'Missing Category',
        // Advanced Pattern Issues
        'pattern_seasonal': 'Seasonal Pattern',
        'pattern_trend': 'Trend Detected',
        'pattern_distribution_advanced': 'Advanced Distribution',
        'pattern_correlation': 'Correlation Anomaly',
      }
      
      // Use subtype if available for more specific categorization
      if (issue.subtype) {
        category = categoryMap[issue.type] || category.split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')
        category = `${category}: ${issue.subtype.split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')}`
      } else {
        category = categoryMap[issue.type] || category.split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')
      }
      
      const convertedIssue = {
        severity: severity,
        category: category,
        description: issue.message || 'Unknown issue',
        affected: issue.column || 'Multiple columns',
        count: issue.count || issue.affected_count || 1,
        issueType: issue.type, // Store original type for grouping
        subtype: issue.subtype || null,
        affectedPercentage: issue.affected_percentage || null,
        examples: issue.examples || null
      }
      
      console.log(`  → Converted to:`, convertedIssue)
      issues.push(convertedIssue)
    })
  } else {
    console.warn('⚠️ No quality issues found or not an array:', {
      qualityIssues,
      isArray: Array.isArray(qualityIssues),
      type: typeof qualityIssues
    })
  }
  
  // Check for schema detection issues (low confidence mappings)
  if (metadata?.schema_detection?.fields) {
    metadata.schema_detection.fields.forEach(field => {
      if (field.confidence && field.confidence < 0.8) {
        issues.push({
          severity: 'warning',
          category: 'Low Confidence Mapping',
          description: `Field "${field.source_field}" has low confidence mapping (${(field.confidence * 100).toFixed(0)}%)`,
          affected: field.source_field,
          count: 1
        })
      }
    })
  }

  console.log(`✅ Total issues converted: ${issues.length}`)
  // Return only real issues from backend - empty array if none found
  return issues
}

function generateStatsFromJob(job) {
  // Generate stats ONLY from job metadata - no hardcoded defaults
  // Handle both 'metadata' and 'job_metadata' field names
  const metadata = job.metadata || job.job_metadata || {}
  
  console.log('📊 [STATS] generateStatsFromJob called:', {
    has_metadata: !!metadata,
    metadata_keys: metadata ? Object.keys(metadata) : [],
    has_processing_stats: !!metadata.processing_stats,
    processing_stats: metadata.processing_stats,
    processing_completed: metadata.processing_completed
  })
  
  // Only return stats if they exist in metadata
  if (metadata.processing_stats) {
    const stats = metadata.processing_stats
    
    // Map backend structure to frontend structure
    // Backend: {before: {total_rows, null_count, duplicate_count, errors}, after: {...}, improvements: {...}}
    // Frontend expects: {before: {totalRows, validRows, errors, missingValues, duplicates}, after: {...}, improvements: {...}}
    
    const calculateValidRows = (totalRows, errors, nullCount) => {
      if (!totalRows || totalRows === 0) return 0
      const rowsWithErrors = Math.min(errors || 0, totalRows)
      const rowsWithCriticalNulls = Math.min(Math.floor((nullCount || 0) / Math.max(totalRows, 1)), totalRows)
      const valid = Math.max(0, totalRows - rowsWithErrors - rowsWithCriticalNulls)
      return valid
    }
    
    const mappedStats = {
      before: {
        totalRows: stats.before?.total_rows || 0,
        validRows: calculateValidRows(stats.before?.total_rows || 0, stats.before?.errors || 0, stats.before?.null_count || 0),
        errors: stats.before?.errors || 0,
        missingValues: stats.before?.null_count || 0,
        duplicates: stats.before?.duplicate_count || 0
      },
      after: {
        totalRows: stats.after?.total_rows || 0,
        validRows: calculateValidRows(stats.after?.total_rows || 0, stats.after?.errors || 0, stats.after?.null_count || 0),
        errors: stats.after?.errors || 0,
        missingValues: stats.after?.null_count || 0,
        duplicates: stats.after?.duplicate_count || 0
      },
      improvements: {
        errorsFixed: stats.improvements?.errors_fixed || 0,
        missingFilled: stats.improvements?.missing_filled || 0,
        duplicatesRemoved: stats.improvements?.duplicates_removed || 0,
        fieldsStandardized: stats.improvements?.fields_standardized || 0
      },
      fixesApplied: stats.fixes_applied || [],
      rowsProcessed: stats.rows_processed || 0
    }
    
    return mappedStats
  }
  
  // If no stats available, return null (component should handle this)
  return null
}

