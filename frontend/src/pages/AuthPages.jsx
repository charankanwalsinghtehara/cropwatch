import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, Eye, EyeOff, Sprout } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function AuthPages({ mode }) {
  const auth = useAuth()
  const navigate = useNavigate()
  const [step, setStep] = useState(1)
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    identifier: '', username: '', password: '', confirm_password: '',
    farmer_name: '', mobile_number: '', email: '', preferred_language: 'English',
    state: '', district: '', block: '', village: '',
  })

  function update(e) { setForm({ ...form, [e.target.name]: e.target.value }) }

  async function submit(e) {
    e.preventDefault()
    setError('')
    try {
      if (mode === 'login') await auth.login(form.identifier, form.password)
      else if (mode === 'signup') await auth.register(form)
      else { setError('Password reset requires a configured provider. No reset was sent.'); return }
      navigate('/app/dashboard')
    } catch (e) {
      setError(e.response?.data?.error || 'Request could not be completed')
    }
  }

  function PasswordField() {
    return <label>Password<div className="password-wrap"><input type={show ? 'text' : 'password'} name="password" value={form.password} onChange={update} minLength={8} required /><button type="button" onClick={() => setShow(!show)}>{show ? <EyeOff /> : <Eye />}</button></div></label>
  }

  return (
    <main className="auth-page">
      <Link className="brand auth-brand" to="/"><span className="brand-mark"><Sprout /></span><span><b>Crop</b>Watch</span></Link>
      <div className="auth-card">
        <Link className="back-link" to="/"><ArrowLeft /> Back</Link>
        {mode === 'forgot' ? <h1>Reset your password</h1> : <h1>{mode === 'signup' ? 'Create your farmer account' : 'Welcome back'}</h1>}
        {mode === 'signup' && <div className="steps">{[1,2,3].map(n => <span className={step >= n ? 'active' : ''} key={n}>0{n}</span>)}</div>}
        <form onSubmit={submit}>
          {mode === 'login' && <><label>Mobile number, Farmer ID or username<input name="identifier" value={form.identifier} onChange={update} required /></label><PasswordField /></>}
          {mode === 'forgot' && <label>Mobile number or Farmer ID<input name="identifier" value={form.identifier} onChange={update} required /></label>}
          {mode === 'signup' && <>
            {step === 1 && <div className="form-grid"><label>Farmer name *<input name="farmer_name" value={form.farmer_name} onChange={update} required /></label><label>Mobile number *<input name="mobile_number" value={form.mobile_number} onChange={update} required /></label><label>Email (optional)<input type="email" name="email" value={form.email} onChange={update} /></label><label>Language<select name="preferred_language" value={form.preferred_language} onChange={update}><option>English</option><option>Hindi</option><option>Punjabi</option></select></label></div>}
            {step === 2 && <div className="form-grid"><label>State<input name="state" value={form.state} onChange={update} /></label><label>District<input name="district" value={form.district} onChange={update} /></label><label>Block<input name="block" value={form.block} onChange={update} /></label><label>Village<input name="village" value={form.village} onChange={update} /></label></div>}
            {step === 3 && <><PasswordField /><label>Confirm password<div className="password-wrap"><input type={show ? 'text' : 'password'} name="confirm_password" value={form.confirm_password} onChange={update} required /><button type="button" onClick={() => setShow(!show)}>{show ? <EyeOff /> : <Eye />}</button></div></label></>}
          </>}
          {error && <p className="form-error">{error}</p>}
          {mode === 'signup' ? <div className="form-actions">{step > 1 && <button type="button" className="button ghost" onClick={() => setStep(step - 1)}>Back</button>} {step < 3 ? <button type="button" className="button primary" onClick={() => setStep(step + 1)}>Continue</button> : <button className="button primary" type="submit">Create account</button>}</div> : <button className="button primary full" type="submit">{mode === 'forgot' ? 'Request reset' : 'Continue'}</button>}
        </form>
        {mode !== 'signup' && <p className="auth-alt">{mode === 'forgot' ? <Link to="/login">Return to sign in</Link> : <>New to CropWatch? <Link to="/signup">Create an account</Link></>}</p>}
      </div>
    </main>
  )
}
