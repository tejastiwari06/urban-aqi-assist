import { Link } from 'react-router-dom'
import {
  Leaf, Shield, Bell, Map, BarChart2, Wifi, ChevronRight,
  Wind, Gauge, AlertTriangle, Check,
} from 'lucide-react'

const FEATURES = [
  {
    icon: Gauge,
    title: 'Real-Time AQI Monitoring',
    description:
      'Live air quality index from verified environmental data providers. ' +
      'Always labeled with source, timestamp, and data freshness.',
  },
  {
    icon: Bell,
    title: 'Smart Email & SMS Alerts',
    description:
      'Proactive alerts when AQI crosses your configured threshold. ' +
      'No spam — cooldown periods, quiet hours, and escalation policies built in.',
  },
  {
    icon: Map,
    title: 'Pollution Map',
    description:
      'Interactive air quality map with real monitoring data. ' +
      'Clearly distinguishes station observations from model estimates.',
  },
  {
    icon: BarChart2,
    title: 'Analytics & Trends',
    description:
      'Historical air quality trends built from real stored measurements. ' +
      'No fabricated chart lines — empty states shown when data is insufficient.',
  },
  {
    icon: Wifi,
    title: 'Offline Support',
    description:
      'Access your last known AQI and health guidance even without internet. ' +
      'Offline data is clearly labeled with its original timestamp.',
  },
  {
    icon: Shield,
    title: 'Privacy & Security',
    description:
      'Argon2id password hashing, dual OTP verification, and minimal location retention. ' +
      'Your data is yours.',
  },
]

const STEPS = [
  { step: '1', title: 'Create your account', desc: 'Register with email and mobile. Both are verified with separate OTPs.' },
  { step: '2', title: 'Set your location', desc: 'Allow GPS or manually search for your city. Your location is stored securely.' },
  { step: '3', title: 'Configure your threshold', desc: 'Choose the AQI level at which you want to be notified.' },
  { step: '4', title: 'Stay protected', desc: 'AIRGUARD monitors air quality server-side and alerts you when it matters.' },
]

const AQI_SCALE = [
  { range: '0–50', label: 'Good', color: '#00e400' },
  { range: '51–100', label: 'Satisfactory', color: '#a8e05f' },
  { range: '101–200', label: 'Moderately Polluted', color: '#ffff00' },
  { range: '201–300', label: 'Poor', color: '#ff7e00' },
  { range: '301–400', label: 'Very Poor', color: '#8f3f97' },
  { range: '401–500', label: 'Severe', color: '#7e0023' },
]

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-navy-950 text-slate-100">
      {/* Header */}
      <header className="border-b border-white/[0.06] bg-navy-900/80 backdrop-blur-md sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-brand-500 rounded-lg flex items-center justify-center">
              <Leaf className="w-4 h-4 text-white" strokeWidth={2.5} />
            </div>
            <span className="text-lg font-bold">AIRGUARD</span>
          </div>
          <nav className="hidden md:flex items-center gap-6 text-sm text-slate-400">
            <a href="#features" className="hover:text-white transition-colors">Features</a>
            <a href="#how-it-works" className="hover:text-white transition-colors">How It Works</a>
            <a href="#aqi-scale" className="hover:text-white transition-colors">AQI Scale</a>
          </nav>
          <div className="flex items-center gap-3">
            <Link to="/auth/login" className="text-sm text-slate-400 hover:text-white transition-colors">
              Sign in
            </Link>
            <Link to="/auth/register" className="btn-primary text-sm py-2 px-4">
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden pt-20 pb-32 px-4">
        <div className="absolute inset-0 bg-gradient-radial from-brand-500/5 via-transparent to-transparent" />
        <div className="max-w-4xl mx-auto text-center relative">
          <div className="inline-flex items-center gap-2 bg-brand-500/10 border border-brand-500/20 rounded-full px-4 py-1.5 text-brand-400 text-sm font-medium mb-8">
            <Wind className="w-3.5 h-3.5" />
            Urban Air Quality Intelligence Platform
          </div>

          <h1 className="text-5xl md:text-7xl font-black tracking-tight mb-6">
            Your Personal{' '}
            <span className="text-gradient">Shield Against</span>
            {' '}Air Pollution
          </h1>

          <p className="text-xl text-slate-400 mb-10 max-w-2xl mx-auto leading-relaxed">
            Monitor real air quality data, receive proactive email and SMS alerts,
            and make better decisions about outdoor activities. AIRGUARD doesn't just
            report pollution — it helps you respond to it.
          </p>

          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link
              to="/auth/register"
              className="btn-primary text-base py-4 px-8 flex items-center justify-center gap-2"
            >
              Start Monitoring Free
              <ChevronRight className="w-5 h-5" />
            </Link>
            <Link
              to="/auth/login"
              className="btn-secondary text-base py-4 px-8"
            >
              Sign In
            </Link>
          </div>

          <div className="mt-10 flex items-center justify-center gap-6 text-sm text-slate-500">
            {['Live AQI Monitoring', 'Email & SMS Alerts', 'Offline Support', 'Privacy First'].map((f) => (
              <div key={f} className="flex items-center gap-1.5">
                <Check className="w-3.5 h-3.5 text-brand-500" />
                {f}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Data Transparency Note */}
      <section className="py-8 px-4 bg-amber-500/5 border-y border-amber-500/10">
        <div className="max-w-3xl mx-auto text-center">
          <p className="text-amber-400/80 text-sm">
            <AlertTriangle className="inline w-4 h-4 mr-1.5 align-middle" />
            <strong>Data Transparency:</strong> Every AQI value shown originates from a real external data provider.
            No values are fabricated or hardcoded. Source, timestamp, and freshness are always visible.
          </p>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="py-24 px-4">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-3xl md:text-4xl font-bold text-center mb-4">
            Everything You Need to Breathe Safer
          </h2>
          <p className="text-slate-400 text-center mb-16 max-w-2xl mx-auto">
            Built with real integrations, genuine data, and honest error states.
            No fake dashboards. No decorative buttons.
          </p>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map(({ icon: Icon, title, description }) => (
              <div key={title} className="glass-card p-6 hover:border-brand-500/20 transition-colors">
                <div className="w-10 h-10 bg-brand-500/10 rounded-xl flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5 text-brand-400" />
                </div>
                <h3 className="font-semibold text-white mb-2">{title}</h3>
                <p className="text-slate-400 text-sm leading-relaxed">{description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-24 px-4 bg-navy-900/50">
        <div className="max-w-4xl mx-auto">
          <h2 className="text-3xl md:text-4xl font-bold text-center mb-16">
            Up and Running in Minutes
          </h2>
          <div className="space-y-8">
            {STEPS.map(({ step, title, desc }) => (
              <div key={step} className="flex gap-6">
                <div className="flex-shrink-0 w-10 h-10 rounded-full bg-brand-500/10 border border-brand-500/30 flex items-center justify-center text-brand-400 font-bold">
                  {step}
                </div>
                <div>
                  <h3 className="font-semibold text-white mb-1">{title}</h3>
                  <p className="text-slate-400 text-sm">{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* AQI Scale */}
      <section id="aqi-scale" className="py-24 px-4">
        <div className="max-w-4xl mx-auto">
          <h2 className="text-3xl md:text-4xl font-bold text-center mb-4">
            Indian AQI Scale (CPCB)
          </h2>
          <p className="text-slate-400 text-center mb-12 text-sm">
            AIRGUARD uses the official Central Pollution Control Board (CPCB) AQI framework for India.
            Categories are applied only when data is from a compatible index system.
          </p>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            {AQI_SCALE.map(({ range, label, color }) => (
              <div
                key={label}
                className="glass-card p-4 flex items-start gap-3"
              >
                <div
                  className="w-3 h-3 rounded-full flex-shrink-0 mt-0.5"
                  style={{ backgroundColor: color }}
                  aria-hidden="true"
                />
                <div>
                  <div className="font-mono text-xs text-slate-500 mb-0.5">{range}</div>
                  <div className="font-medium text-sm" style={{ color }}>{label}</div>
                </div>
              </div>
            ))}
          </div>
          <p className="text-center text-xs text-slate-600 mt-6">
            Source: Central Pollution Control Board (CPCB), India
          </p>
        </div>
      </section>

      {/* CTA */}
      <section className="py-24 px-4 text-center">
        <div className="max-w-2xl mx-auto glass-card p-12 border-brand-500/10">
          <Leaf className="w-12 h-12 text-brand-400 mx-auto mb-4" />
          <h2 className="text-3xl font-bold mb-4">Start Breathing Smarter Today</h2>
          <p className="text-slate-400 mb-8">
            Join AIRGUARD and get real-time air quality monitoring, alerts, and health guidance for your city.
          </p>
          <Link to="/auth/register" className="btn-primary text-base py-4 px-10 inline-flex items-center gap-2">
            Create Free Account
            <ChevronRight className="w-5 h-5" />
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/[0.06] py-10 px-4 text-center text-slate-600 text-sm">
        <div className="flex items-center justify-center gap-2 mb-4">
          <div className="w-6 h-6 bg-brand-500 rounded-md flex items-center justify-center">
            <Leaf className="w-3 h-3 text-white" />
          </div>
          <span className="font-semibold text-slate-400">AIRGUARD</span>
        </div>
        <p>AQI data sourced from Google Air Quality API and Open-Meteo. Not medical advice.</p>
        <p className="mt-2">© {new Date().getFullYear()} AIRGUARD. All rights reserved.</p>
      </footer>
    </div>
  )
}
