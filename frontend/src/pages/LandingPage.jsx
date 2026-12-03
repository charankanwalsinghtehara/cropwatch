import { motion } from 'framer-motion'
import { ArrowRight, BellRing, Map, Microscope, Sprout } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { api } from '../api/client'

export default function LandingPage() {
  const [stats, setStats] = useState({ reports: 0, fields: 0, clusters: 0 })
  useEffect(() => {
    Promise.all([api.get('/api/reports/'), api.get('/api/fields/'), api.get('/api/clusters/detect/')])
      .then(([r, f, c]) => setStats({ reports: r.data.reports?.length || 0, fields: f.data.fields?.length || 0, clusters: c.data.clusters?.length || 0 }))
      .catch(() => {})
  }, [])
  return (
    <main className="landing">
      <nav className="landing-nav">
        <Link className="brand" to="/"><span className="brand-mark"><Sprout /></span><span><b>Crop</b>Watch</span></Link>
        <div className="nav-links"><a href="#features">Features</a><a href="#network">Network</a></div>
        <div className="landing-actions"><Link className="button ghost" to="/login">Sign in</Link><Link className="button primary" to="/signup">Join CropWatch <ArrowRight /></Link></div>
      </nav>
      <section className="hero" id="network">
        <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} className="hero-copy">
          <p className="eyebrow">COMMUNITY AGRICULTURAL INTELLIGENCE</p>
          <h1>One report.<br /><span>A community-wide early warning.</span></h1>
          <p className="lead">Document crop problems, map your land and identify nearby report patterns with an honest, evidence-led platform.</p>
          <div className="hero-buttons"><Link className="button primary large" to="/app/map">Explore intelligence map</Link><Link className="button ghost large" to="/signup">Create account</Link></div>
          <div className="trust"><span>Free browser tools</span><span>DEMO data is isolated</span><span>Privacy-aware fields</span></div>
        </motion.div>
        <motion.div initial={{ opacity: 0, scale: .96 }} animate={{ opacity: 1, scale: 1 }} className="hero-map">
          <div className="field-a field" /><div className="field-b field" /><div className="field-c field" />
          <i className="pin p1" /><i className="pin p2" /><i className="pin p3" />
          <div className="preview-alert"><BellRing /><div><small>POTENTIAL CLUSTER</small><b>Wheat · Yellow Rust</b></div><em>DEMO</em></div>
        </motion.div>
      </section>
      <section className="stats">
        <div><b>{stats.reports}</b><span>Submitted reports</span></div>
        <div><b>{stats.fields}</b><span>Registered fields</span></div>
        <div><b>{stats.clusters}</b><span>Potential clusters</span></div>
        <div><b>LIVE</b><span>In-app network</span></div>
      </section>
      <section className="features" id="features">
        <p className="eyebrow">FROM OBSERVATION TO ACTION</p>
        <h2>Built for the field</h2>
        <div className="feature-grid">
          <article><Sprout /><h3>Field-first reporting</h3><p>Capture evidence, GPS and field boundaries in one complete report.</p></article>
          <article><Map /><h3>Community map</h3><p>See nearby reports and awareness zones without presenting them as confirmed disease.</p></article>
          <article><Microscope /><h3>Honest crop evidence</h3><p>Local inference is enabled only when a genuine configured model is available.</p></article>
        </div>
      </section>
    </main>
  )
}
