import { useState, useCallback, useRef } from 'react'
import axios from 'axios'
import { useDropzone } from 'react-dropzone'
import { Upload, Mic, MicOff, Shield, Zap, AlertTriangle, CheckCircle, XCircle, BarChart2, Activity, Info, Clock } from 'lucide-react'

const API_BASE = 'http://localhost:8000'

// ─────────────────────────────────────────────────────────────────────────────
// Sub-components
// ─────────────────────────────────────────────────────────────────────────────

/** Animated decorative wave bars */
function WaveBars({ count = 12, active = false }) {
  return (
    <div className="flex items-end gap-[3px] h-8">
      {Array.from({ length: count }).map((_, i) => (
        <span
          key={i}
          className="wave-bar"
          style={{
            height: `${Math.random() * 60 + 20}%`,
            animationDelay: `${(i * 0.1).toFixed(1)}s`,
            animationPlayState: active ? 'running' : 'paused',
            background: active ? '#6c63ff' : '#374151',
          }}
        />
      ))}
    </div>
  )
}

/** Circular confidence meter */
function ConfidenceMeter({ value, label, color }) {
  const radius = 54
  const circ   = 2 * Math.PI * radius
  const offset = circ - (value / 100) * circ

  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative w-32 h-32">
        <svg className="w-full h-full -rotate-90" viewBox="0 0 128 128">
          {/* Track */}
          <circle cx="64" cy="64" r={radius} fill="none"
            stroke="rgba(255,255,255,0.06)" strokeWidth="10" />
          {/* Progress */}
          <circle cx="64" cy="64" r={radius} fill="none"
            stroke={color} strokeWidth="10"
            strokeLinecap="round"
            strokeDasharray={circ}
            strokeDashoffset={offset}
            style={{ transition: 'stroke-dashoffset 1.2s ease' }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold text-white">{value}%</span>
          <span className="text-xs text-gray-400">confidence</span>
        </div>
      </div>
      <span className="text-sm text-gray-300 font-medium">{label}</span>
    </div>
  )
}

/** Risk badge */
function RiskBadge({ risk }) {
  const map = {
    Low:    { color: 'text-emerald-400', bg: 'bg-emerald-400/10', border: 'border-emerald-400/30', icon: <CheckCircle size={14} /> },
    Medium: { color: 'text-amber-400',   bg: 'bg-amber-400/10',   border: 'border-amber-400/30',   icon: <AlertTriangle size={14} /> },
    High:   { color: 'text-red-400',     bg: 'bg-red-400/10',     border: 'border-red-400/30',     icon: <XCircle size={14} /> },
  }
  const s = map[risk] || map.Low
  return (
    <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-sm font-semibold border ${s.color} ${s.bg} ${s.border}`}>
      {s.icon} {risk} Risk
    </span>
  )
}

/** Feature detail row */
function FeatureRow({ label, value, unit = '' }) {
  return (
    <div className="flex justify-between items-center py-2 border-b border-white/5">
      <span className="text-gray-400 text-sm">{label}</span>
      <span className="text-white text-sm font-mono font-medium">
        {typeof value === 'number' ? value.toLocaleString(undefined, { maximumFractionDigits: 3 }) : value}
        {unit && <span className="text-gray-500 ml-1">{unit}</span>}
      </span>
    </div>
  )
}

/** Loading skeleton */
function Skeleton({ className = '' }) {
  return <div className={`shimmer rounded-lg ${className}`} />
}

/** Step indicator */
function Step({ num, label, active, done }) {
  return (
    <div className="flex items-center gap-2">
      <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all duration-500
        ${done  ? 'bg-brand-500 text-white'
                : active ? 'bg-brand-500/20 border border-brand-500 text-brand-400'
                         : 'bg-white/5 text-gray-500'}`}>
        {done ? '✓' : num}
      </div>
      <span className={`text-sm ${active || done ? 'text-gray-200' : 'text-gray-500'}`}>{label}</span>
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Main App
// ─────────────────────────────────────────────────────────────────────────────

export default function App() {
  const [file,          setFile]          = useState(null)
  const [fileId,        setFileId]        = useState(null)
  const [uploadInfo,    setUploadInfo]    = useState(null)
  const [result,        setResult]        = useState(null)
  const [phase,         setPhase]         = useState('idle')  // idle | uploading | analyzing | done | error
  const [error,         setError]         = useState(null)
  const [recording,     setRecording]     = useState(false)
  const [activeTab,     setActiveTab]     = useState('waveform')

  const mediaRecRef = useRef(null)
  const chunksRef   = useRef([])

  // ── Drop zone ────────────────────────────────────────────────────────────
  const onDrop = useCallback((acceptedFiles) => {
    if (acceptedFiles.length === 0) return
    setFile(acceptedFiles[0])
    setResult(null)
    setError(null)
    setPhase('idle')
    setFileId(null)
    setUploadInfo(null)
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'audio/wav':  ['.wav'],
      'audio/mpeg': ['.mp3'],
      'audio/ogg':  ['.ogg'],
      'audio/flac': ['.flac'],
      'audio/x-m4a':  ['.m4a'],
      'audio/webm': ['.webm'],
    },
    maxSize: 20 * 1024 * 1024,
    multiple: false,
    onDropRejected: (fileRejections) => {
      const msg = fileRejections[0]?.errors[0]?.message || 'File rejected'
      setError(msg)
    },
  })

  // ── Voice recording ──────────────────────────────────────────────────────
  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      chunksRef.current = []
      const rec = new MediaRecorder(stream, { mimeType: 'audio/webm' })
      rec.ondataavailable = (e) => chunksRef.current.push(e.data)
      rec.onstop = () => {
        const blob  = new Blob(chunksRef.current, { type: 'audio/webm' })
        const f     = new File([blob], 'recorded-voice.webm', { type: 'audio/webm' })
        setFile(f)
        setResult(null)
        setError(null)
        setPhase('idle')
        setFileId(null)
        setUploadInfo(null)
        stream.getTracks().forEach(t => t.stop())
      }
      mediaRecRef.current = rec
      rec.start()
      setRecording(true)
    } catch {
      setError('Microphone access denied. Please allow microphone permission.')
    }
  }

  const stopRecording = () => {
    if (mediaRecRef.current) {
      mediaRecRef.current.stop()
      setRecording(false)
    }
  }

  // ── Upload → Predict pipeline ────────────────────────────────────────────
  const runAnalysis = async () => {
    if (!file) return
    setError(null)
    setResult(null)

    try {
      // Step 1 — Upload
      setPhase('uploading')
      const formData = new FormData()
      formData.append('file', file)
      const upResp = await axios.post(`${API_BASE}/upload`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      const { file_id, filename, size_kb } = upResp.data
      setFileId(file_id)
      setUploadInfo({ filename, size_kb })

      // Step 2 — Analyze
      setPhase('analyzing')
      const predResp = await axios.post(
        `${API_BASE}/predict/${file_id}?filename=${encodeURIComponent(filename)}`
      )
      setResult(predResp.data)
      setPhase('done')
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Analysis failed'
      setError(msg)
      setPhase('error')
    }
  }

  const reset = () => {
    setFile(null)
    setFileId(null)
    setUploadInfo(null)
    setResult(null)
    setPhase('idle')
    setError(null)
  }

  // ── Derived UI state ─────────────────────────────────────────────────────
  const isReal   = result?.result === 'Real'
  const isBusy   = phase === 'uploading' || phase === 'analyzing'
  const resultColor = isReal ? '#10b981' : '#ef4444'
  const meterColor  = isReal ? '#10b981' : '#ef4444'

  return (
    <div className="min-h-screen bg-[#0a0a14] text-gray-100 font-sans">

      {/* ── Background blobs ─────────────────────────────────────────── */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none -z-10">
        <div className="absolute top-[-20%] left-[-10%] w-[600px] h-[600px] bg-brand-500/10 rounded-full blur-[120px]" />
        <div className="absolute bottom-[-10%] right-[-5%]  w-[500px] h-[500px] bg-blue-500/8  rounded-full blur-[100px]" />
        <div className="absolute top-[40%]  left-[50%]      w-[300px] h-[300px] bg-purple-500/6 rounded-full blur-[80px]" />
      </div>

      {/* ── Navbar ───────────────────────────────────────────────────── */}
      <nav className="sticky top-0 z-50 glass border-b border-white/5 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="relative w-9 h-9 rounded-xl bg-brand-500/20 border border-brand-500/40 flex items-center justify-center">
            <Shield size={18} className="text-brand-400" />
          </div>
          <div>
            <h1 className="text-base font-bold gradient-text leading-none">VoiceShield AI</h1>
            <p className="text-[10px] text-gray-500 leading-none mt-0.5">Deepfake Audio Detector</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span className="text-xs text-gray-400">Live</span>
        </div>
      </nav>

      <main className="max-w-5xl mx-auto px-4 py-10 space-y-8">

        {/* ── Hero ─────────────────────────────────────────────────── */}
        <div className="text-center space-y-4 fade-in-up">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full glass text-xs text-brand-400 border border-brand-500/20 mb-2">
            <Zap size={12} className="animate-pulse-slow" />
            Powered by Librosa + Signal Analysis
          </div>
          <h1 className="text-4xl md:text-5xl font-extrabold leading-tight">
            Detect{' '}
            <span className="gradient-text">Deepfake Audio</span>
            <br />in Seconds
          </h1>
          <p className="text-gray-400 text-base md:text-lg max-w-2xl mx-auto">
            Upload or record any audio clip and our AI analyzes pitch variation, MFCC patterns,
            spectral features, and more to determine if it's a real human or a synthetic voice.
          </p>
        </div>

        {/* ── Upload Card ───────────────────────────────────────────── */}
        <div className="glass p-6 md:p-8 space-y-6 fade-in-up" style={{ animationDelay: '0.1s' }}>

          {/* Step tracker */}
          <div className="flex items-center gap-4 text-xs">
            <Step num={1} label="Upload"  active={phase === 'idle'} done={phase !== 'idle'} />
            <div className="flex-1 h-px bg-white/10" />
            <Step num={2} label="Analyze" active={phase === 'uploading' || phase === 'analyzing'} done={phase === 'done'} />
            <div className="flex-1 h-px bg-white/10" />
            <Step num={3} label="Results" active={false} done={phase === 'done'} />
          </div>

          {/* Drop zone */}
          <div
            {...getRootProps()}
            className={`border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all duration-300
              ${isDragActive ? 'dropzone-active' : 'border-white/10 hover:border-brand-500/50 hover:bg-brand-500/5'}`}
          >
            <input {...getInputProps()} />
            <div className="flex flex-col items-center gap-4">
              <div className={`w-16 h-16 rounded-2xl flex items-center justify-center transition-all duration-300
                ${isDragActive ? 'bg-brand-500/30 border border-brand-500' : 'bg-white/5 border border-white/10'}`}>
                <Upload size={28} className={isDragActive ? 'text-brand-400' : 'text-gray-400'} />
              </div>
              {file ? (
                <div className="space-y-1">
                  <p className="text-white font-semibold">{file.name}</p>
                  <p className="text-gray-400 text-sm">{(file.size / 1024).toFixed(1)} KB</p>
                </div>
              ) : (
                <div className="space-y-1">
                  <p className="text-gray-200 font-semibold">
                    {isDragActive ? 'Drop it here!' : 'Drag & drop your audio'}
                  </p>
                  <p className="text-gray-500 text-sm">or click to browse — WAV, MP3, OGG, FLAC, M4A (max 20 MB)</p>
                </div>
              )}
            </div>
          </div>

          {/* Divider */}
          <div className="flex items-center gap-3">
            <div className="flex-1 h-px bg-white/10" />
            <span className="text-xs text-gray-500">or</span>
            <div className="flex-1 h-px bg-white/10" />
          </div>

          {/* Record button */}
          <div className="flex items-center justify-center">
            <button
              onClick={recording ? stopRecording : startRecording}
              className={`flex items-center gap-3 px-6 py-3 rounded-xl font-semibold text-sm transition-all duration-300
                ${recording
                  ? 'bg-red-500/20 border border-red-500/50 text-red-400 hover:bg-red-500/30'
                  : 'bg-white/5 border border-white/10 text-gray-300 hover:bg-white/10'}`}
            >
              {recording ? (
                <>
                  <MicOff size={18} className="animate-pulse" />
                  Stop Recording
                  <WaveBars count={8} active={true} />
                </>
              ) : (
                <>
                  <Mic size={18} />
                  Record Voice
                </>
              )}
            </button>
          </div>

          {/* Analyze button */}
          {file && !isBusy && phase !== 'done' && (
            <button
              onClick={runAnalysis}
              className="btn-glow w-full py-4 rounded-xl text-white font-bold text-base flex items-center justify-center gap-2"
            >
              <Activity size={20} />
              Analyze Audio
            </button>
          )}

          {/* Loading state */}
          {isBusy && (
            <div className="space-y-3">
              <div className="flex items-center justify-center gap-3 py-4">
                <div className="flex gap-1 items-end h-8">
                  {Array.from({ length: 14 }).map((_, i) => (
                    <span key={i} className="wave-bar" style={{
                      height: `${Math.random() * 70 + 20}%`,
                      animationDelay: `${(i * 0.08).toFixed(2)}s`,
                      animationPlayState: 'running',
                    }} />
                  ))}
                </div>
                <span className="text-gray-300 text-sm font-medium">
                  {phase === 'uploading' ? 'Uploading audio...' : 'Analyzing signal patterns...'}
                </span>
              </div>
              <div className="space-y-2">
                <Skeleton className="h-3 w-full" />
                <Skeleton className="h-3 w-4/5 mx-auto" />
              </div>
            </div>
          )}

          {/* Error */}
          {error && (
            <div className="flex items-start gap-3 p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400">
              <AlertTriangle size={18} className="mt-0.5 shrink-0" />
              <p className="text-sm">{error}</p>
            </div>
          )}

          {/* New analysis button after done */}
          {phase === 'done' && (
            <button
              onClick={reset}
              className="w-full py-3 rounded-xl border border-white/10 text-gray-400 text-sm hover:bg-white/5 transition"
            >
              ↩ Analyze Another File
            </button>
          )}
        </div>

        {/* ── Result Card ───────────────────────────────────────────── */}
        {result && (
          <div className="glass p-6 md:p-8 space-y-8 fade-in-up" id="results">

            {/* Result header */}
            <div className="flex flex-col md:flex-row items-center gap-6">
              {/* Big verdict */}
              <div className={`flex-1 flex flex-col items-center md:items-start gap-3`}>
                <div className={`inline-flex items-center gap-3 px-6 py-3 rounded-2xl font-black text-3xl
                  ${isReal
                    ? 'bg-emerald-500/10 border border-emerald-500/30 text-emerald-400'
                    : 'bg-red-500/10 border border-red-500/30 text-red-400'}`}>
                  {isReal ? <CheckCircle size={32} /> : <XCircle size={32} />}
                  {result.result} Voice
                </div>
                <p className="text-gray-400 text-sm max-w-xs text-center md:text-left">
                  {isReal
                    ? 'This audio shows natural human speech characteristics with organic pitch variation and vocal texture.'
                    : 'This audio displays synthetic patterns — unnatural pitch consistency and spectral artifacts typical of AI TTS systems.'}
                </p>
                <RiskBadge risk={result.risk} />
              </div>

              {/* Confidence meter */}
              <ConfidenceMeter
                value={result.confidence}
                label={result.result}
                color={meterColor}
              />
            </div>

            {/* Fake score bar */}
            <div className="space-y-2">
              <div className="flex justify-between text-xs text-gray-400">
                <span className="text-emerald-400 font-medium">← Real</span>
                <span className="font-medium">Detection Score: {(result.fake_score * 100).toFixed(1)}%</span>
                <span className="text-red-400 font-medium">Fake →</span>
              </div>
              <div className="relative h-3 bg-white/5 rounded-full overflow-hidden">
                <div
                  className="absolute inset-y-0 left-0 rounded-full transition-all duration-1000"
                  style={{
                    width: `${result.fake_score * 100}%`,
                    background: `linear-gradient(90deg, #10b981, #f59e0b, #ef4444)`,
                  }}
                />
                <div
                  className="absolute top-1/2 -translate-y-1/2 w-4 h-4 rounded-full border-2 border-white shadow-lg transition-all duration-1000"
                  style={{
                    left: `calc(${result.fake_score * 100}% - 8px)`,
                    background: resultColor,
                  }}
                />
              </div>
            </div>

            {/* Visualizations */}
            <div className="space-y-4">
              <div className="flex gap-2">
                {['waveform', 'spectrogram'].map(tab => (
                  <button
                    key={tab}
                    onClick={() => setActiveTab(tab)}
                    className={`px-4 py-2 rounded-lg text-sm font-medium capitalize transition-all duration-200
                      ${activeTab === tab
                        ? 'bg-brand-500/20 border border-brand-500/40 text-brand-400'
                        : 'bg-white/5 text-gray-400 hover:text-gray-200'}`}
                  >
                    {tab}
                  </button>
                ))}
              </div>

              <div className="rounded-xl overflow-hidden border border-white/5 bg-[#0f0f1a]">
                {activeTab === 'waveform' && result.waveform_path && (
                  <img
                    src={`${API_BASE}${result.waveform_path}`}
                    alt="Audio waveform"
                    className="w-full"
                  />
                )}
                {activeTab === 'spectrogram' && result.spectrogram_path && (
                  <img
                    src={`${API_BASE}${result.spectrogram_path}`}
                    alt="Mel spectrogram"
                    className="w-full"
                  />
                )}
              </div>
            </div>

            {/* Audio player */}
            {file && (
              <div className="space-y-2">
                <p className="text-xs text-gray-400 flex items-center gap-1.5"><Activity size={12} /> Audio Playback</p>
                <audio
                  controls
                  src={URL.createObjectURL(file)}
                  className="w-full rounded-xl"
                  style={{ accentColor: '#6c63ff' }}
                />
              </div>
            )}

            {/* Feature grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Signal features */}
              <div className="space-y-1">
                <h3 className="text-sm font-semibold text-gray-300 flex items-center gap-2 mb-3">
                  <BarChart2 size={14} className="text-brand-400" />
                  Extracted Features
                </h3>
                <FeatureRow label="Pitch Mean"       value={result.details?.pitch_mean}       unit="Hz" />
                <FeatureRow label="Pitch Std Dev"    value={result.details?.pitch_std}        unit="Hz" />
                <FeatureRow label="Pitch Range"      value={result.details?.pitch_range}      unit="Hz" />
                <FeatureRow label="MFCC Mean"        value={result.details?.mfcc_mean} />
                <FeatureRow label="MFCC Std Dev"     value={result.details?.mfcc_std} />
                <FeatureRow label="Spectral Centroid" value={result.details?.spectral_centroid} unit="Hz" />
                <FeatureRow label="Spectral Flatness" value={result.details?.spectral_flatness} />
                <FeatureRow label="ZCR Mean"         value={result.details?.zcr_mean} />
                <FeatureRow label="Harmonic Ratio"   value={result.details?.harmonic_ratio} />
                <FeatureRow label="Voiced Ratio"     value={result.details?.voiced_ratio} />
              </div>

              {/* Rule scores */}
              <div className="space-y-1">
                <h3 className="text-sm font-semibold text-gray-300 flex items-center gap-2 mb-3">
                  <Info size={14} className="text-brand-400" />
                  Detection Rules Score
                  <span className="text-[10px] text-gray-500">(0 = Real, 1 = Fake)</span>
                </h3>
                {result.rule_scores && Object.entries(result.rule_scores).map(([key, val]) => (
                  <div key={key} className="py-2 border-b border-white/5">
                    <div className="flex justify-between items-center mb-1">
                      <span className="text-gray-400 text-xs capitalize">{key.replace(/_/g, ' ')}</span>
                      <span className="text-xs font-mono text-white">{(val * 100).toFixed(0)}%</span>
                    </div>
                    <div className="h-1.5 bg-white/5 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all duration-1000"
                        style={{
                          width: `${val * 100}%`,
                          background: val > 0.6 ? '#ef4444' : val > 0.35 ? '#f59e0b' : '#10b981',
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ── How it works ─────────────────────────────────────────── */}
        {!result && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 fade-in-up" style={{ animationDelay: '0.2s' }}>
            {[
              { icon: <Upload size={20} />, title: 'Upload Audio', desc: 'Drop any WAV/MP3 file or record your voice directly in the browser.' },
              { icon: <Activity size={20} />, title: 'Signal Analysis', desc: 'We extract pitch, MFCC, spectral centroid, ZCR, and harmonic features.' },
              { icon: <Shield size={20} />, title: 'AI Verdict', desc: 'Get a Real / Fake result with confidence score and detailed explanation.' },
            ].map(card => (
              <div key={card.title} className="glass p-5 space-y-3 hover:border-brand-500/20 transition-all duration-300">
                <div className="w-10 h-10 rounded-xl bg-brand-500/15 flex items-center justify-center text-brand-400">
                  {card.icon}
                </div>
                <h3 className="font-semibold text-white">{card.title}</h3>
                <p className="text-gray-400 text-sm leading-relaxed">{card.desc}</p>
              </div>
            ))}
          </div>
        )}

        {/* ── Footer ───────────────────────────────────────────────── */}
        <footer className="text-center py-8 text-gray-600 text-xs space-y-1">
          <p>VoiceShield AI — Deepfake Audio Detector</p>
          <p>Powered by Librosa · FastAPI · React · Python</p>
        </footer>

      </main>
    </div>
  )
}
