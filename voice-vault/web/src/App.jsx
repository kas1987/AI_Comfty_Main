import { useEffect, useRef, useState } from 'react'
import WaveSurfer from 'wavesurfer.js'
import Plotly from 'plotly.js-basic-dist-min'

const COLORS = ['#d4a574', '#8fb3a3', '#d08c8c', '#9aa7c2', '#c2b48a', '#b9a0c4']

function fmt(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return Number(value).toFixed(digits)
}

function pitchPoints(contour, duration) {
  if (!contour?.length || !duration) return ''
  const lows = contour.map((point) => point.f0)
  const min = Math.min(...lows)
  const max = Math.max(...lows)
  const pad = Math.max((max - min) * 0.2, 8)
  const low = min - pad
  const high = max + pad
  return contour
    .map((point) => {
      const x = (point.t / duration) * 100
      const y = 100 - ((point.f0 - low) / (high - low)) * 100
      return `${x.toFixed(2)},${y.toFixed(2)}`
    })
    .join(' ')
}

export default function App() {
  const [characters, setCharacters] = useState([])
  const [slug, setSlug] = useState('kira')
  const [registers, setRegisters] = useState([])
  const [clips, setClips] = useState([])
  const [selected, setSelected] = useState(null)
  const [detail, setDetail] = useState(null)
  const [showPitch, setShowPitch] = useState(false)
  const [bandId, setBandId] = useState('')
  const [error, setError] = useState('')
  const waveRef = useRef(null)
  const plotRef = useRef(null)

  async function loadClips(nextSlug, prefer, bandOverride) {
    const [regRes, clipRes] = await Promise.all([
      fetch(`/api/registers?slug=${nextSlug}`),
      fetch(`/api/clips?slug=${nextSlug}`),
    ])
    const regs = await regRes.json()
    const rows = await clipRes.json()
    setRegisters(regs)
    setClips(rows)
    setBandId((current) => {
      if (bandOverride && regs.some((row) => row.register_id === bandOverride)) return bandOverride
      if (current && regs.some((row) => row.register_id === current)) return current
      const clip = rows.find((row) => row.sha256 === prefer) || rows.find((row) => row.register_id) || rows[0]
      return clip?.register_id || regs[0]?.register_id || ''
    })
    setSelected((current) => {
      if (prefer && rows.some((row) => row.sha256 === prefer)) return prefer
      if (current && rows.some((row) => row.sha256 === current)) return current
      return rows[0]?.sha256 || null
    })
  }

  useEffect(() => {
    fetch('/api/characters')
      .then((response) => response.json())
      .then((rows) => {
        setCharacters(rows)
        if (rows.length && !rows.some((row) => row.slug === 'kira')) setSlug(rows[0].slug)
      })
      .catch(() => setError('Ledger API is not running on 127.0.0.1:8794'))
  }, [])

  useEffect(() => {
    loadClips(slug).catch(() => setError('Ledger API is not running on 127.0.0.1:8794'))
  }, [slug])

  useEffect(() => {
    if (!selected) {
      setDetail(null)
      return undefined
    }
    let cancel = false
    fetch(`/api/clips/${selected}`)
      .then((response) => response.json())
      .then((row) => {
        if (!cancel) setDetail(row)
      })
    return () => {
      cancel = true
    }
  }, [selected])

  useEffect(() => {
    function onKey(event) {
      if (event.target.matches('input, textarea, select')) return
      if (event.key === 'p' || event.key === 'P') setShowPitch((value) => !value)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    const node = plotRef.current
    if (!node) return undefined
    const band = registers.find((row) => row.register_id === bandId)
    const groups = new Map()
    clips.forEach((clip) => {
      if (clip.f0_hz == null || clip.spectral_centroid == null) return
      const key = clip.register_label || 'unassigned'
      if (!groups.has(key)) groups.set(key, { x: [], y: [], text: [], customdata: [] })
      const bucket = groups.get(key)
      bucket.x.push(clip.spectral_centroid)
      bucket.y.push(clip.f0_hz)
      bucket.text.push(clip.filename)
      bucket.customdata.push(clip.sha256)
    })
    const traces = [...groups.entries()].map(([name, bucket], index) => ({
      type: 'scatter',
      mode: 'markers',
      name,
      x: bucket.x,
      y: bucket.y,
      text: bucket.text,
      customdata: bucket.customdata,
      marker: { color: COLORS[index % COLORS.length], size: 10 },
      hovertemplate: '%{text}<br>F0 %{y:.1f} Hz<br>centroid %{x:.0f} Hz<extra></extra>',
    }))
    const shapes = band
      ? [{
          type: 'rect',
          xref: 'paper',
          x0: 0,
          x1: 1,
          y0: band.f0_min_hz,
          y1: band.f0_max_hz,
          fillcolor: 'rgba(212,165,116,0.14)',
          line: { width: 0 },
        }]
      : []
    Plotly.react(node, traces, {
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: '#171713',
      font: { color: '#e8e4dc', family: 'Segoe UI, sans-serif', size: 12 },
      margin: { l: 52, r: 12, t: 12, b: 44 },
      xaxis: { title: 'Spectral centroid (Hz)', gridcolor: '#2c2c26', zeroline: false },
      yaxis: { title: 'Median F0 (Hz)', gridcolor: '#2c2c26', zeroline: false },
      legend: { bgcolor: 'rgba(0,0,0,0)', orientation: 'h' },
      shapes,
      height: 280,
    }, { displayModeBar: false, responsive: true })
    const onClick = (event) => {
      const sha = event.points?.[0]?.customdata
      if (sha) setSelected(sha)
    }
    node.on('plotly_click', onClick)
    return () => {
      node.removeListener?.('plotly_click', onClick)
      Plotly.purge(node)
    }
  }, [clips, registers, bandId])

  useEffect(() => {
    if (!waveRef.current || !selected) return undefined
    const surfer = WaveSurfer.create({
      container: waveRef.current,
      url: `/api/clips/${selected}/audio`,
      height: 72,
      waveColor: '#8a8478',
      progressColor: '#d4a574',
      cursorColor: '#e8e4dc',
      barWidth: 2,
      barGap: 1,
      normalize: true,
    })
    return () => surfer.destroy()
  }, [selected])

  async function onUpload(event) {
    const file = event.target.files?.[0]
    if (!file) return
    const body = new FormData()
    body.set('slug', slug)
    body.set('file', file)
    const response = await fetch('/api/intake', { method: 'POST', body })
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}))
      setError(payload.detail || 'Intake failed')
      return
    }
    const clip = await response.json()
    setError('')
    await loadClips(slug, clip.sha256)
    event.target.value = ''
  }

  async function onAssign(registerId) {
    if (!selected) return
    const response = await fetch(`/api/clips/${selected}/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ register_id: registerId || null }),
    })
    if (!response.ok) return
    await loadClips(slug, selected, registerId || undefined)
  }

  const active = clips.find((clip) => clip.sha256 === selected) || null
  const contour = pitchPoints(detail?.f0_contour, detail?.duration_s)

  return (
    <div className="app">
      <aside className="rail">
        <p className="mark">Voice Vault</p>
        {characters.map((character) => (
          <button
            key={character.slug}
            className={character.slug === slug ? 'slug on' : 'slug'}
            onClick={() => setSlug(character.slug)}
            type="button"
          >
            {character.display_name}
          </button>
        ))}
      </aside>
      <main>
        <header>
          <div>
            <h1>{characters.find((row) => row.slug === slug)?.display_name || slug}</h1>
            <p className="note">
              CPU ledger. XTTS stays on 127.0.0.1:8793. Qwen3-TTS stays on the Comfy audio session.
              Press P to toggle the pitch contour.
            </p>
          </div>
          <label className="add">
            Add clip
            <input type="file" accept="audio/wav,audio/flac,audio/ogg,.wav,.flac,.ogg" onChange={onUpload} />
          </label>
        </header>
        {error ? <p className="error">{error}</p> : null}
        <section className="plot-wrap">
          <div className="plot-head">
            <span>F0 against brightness</span>
            <select value={bandId} onChange={(event) => setBandId(event.target.value)}>
              {registers.map((row) => (
                <option key={row.register_id} value={row.register_id}>
                  {row.label} {Math.round(row.f0_min_hz)}–{Math.round(row.f0_max_hz)} Hz
                </option>
              ))}
            </select>
          </div>
          <div ref={plotRef} />
        </section>
        <section className="stage">
          <div className="wave-box">
            <div ref={waveRef} />
            {showPitch && contour ? (
              <svg className="pitch" viewBox="0 0 100 100" preserveAspectRatio="none">
                <polyline points={contour} />
              </svg>
            ) : null}
          </div>
          {active ? (
            <div className="hud">
              <strong>{active.filename}</strong>
              <span className={active.status}>{active.status === 'drift' ? 'outside register' : active.status.replace('_', ' ')}</span>
              <dl>
                <div><dt>F0</dt><dd>{fmt(active.f0_hz, 1)} Hz</dd></div>
                <div><dt>RMS</dt><dd>{fmt(active.active_rms_dbfs, 1)} dBFS</dd></div>
                <div><dt>SNR</dt><dd>{fmt(active.snr_db, 1)} dB</dd></div>
                <div><dt>LUFS</dt><dd>{fmt(active.lufs, 1)}</dd></div>
                <div><dt>Peak</dt><dd>{fmt(active.peak_dbfs, 1)} dBFS</dd></div>
              </dl>
              <select
                value={active.register_id || ''}
                onChange={(event) => onAssign(event.target.value)}
              >
                <option value="">Unassigned</option>
                {registers.map((row) => (
                  <option key={row.register_id} value={row.register_id}>{row.label}</option>
                ))}
              </select>
            </div>
          ) : <p className="empty">No clips for this character yet.</p>}
        </section>
        <ul className="cards">
          {clips.map((clip) => (
            <li key={clip.sha256}>
              <button
                type="button"
                className={clip.sha256 === selected ? 'card on' : 'card'}
                onClick={() => setSelected(clip.sha256)}
              >
                <span className="name">{clip.filename}</span>
                <span className={clip.status}>{clip.status === 'drift' ? 'outside register' : clip.status.replace('_', ' ')}</span>
                <span>{fmt(clip.f0_hz, 0)} Hz</span>
                <span>{fmt(clip.active_rms_dbfs, 1)} dBFS</span>
              </button>
            </li>
          ))}
        </ul>
      </main>
    </div>
  )
}
