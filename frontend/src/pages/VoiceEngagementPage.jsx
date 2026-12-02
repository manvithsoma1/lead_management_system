import { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Mic, MicOff, PhoneCall, PhoneOff, Send, Volume2, VolumeX } from 'lucide-react';
import { api } from '../services/api';
import { useSpeech } from '../hooks/useSpeech';
import { Badge } from '../components/Badge';

export function VoiceEngagementPage() {
  const [customers, setCustomers] = useState([]);
  const [customerId, setCustomerId] = useState('NEW');
  const [sessionId, setSessionId] = useState(() => `voice-${Date.now()}`);
  const [transcript, setTranscript] = useState([]);
  const [input, setInput] = useState('');
  const [summary, setSummary] = useState(null);
  const [summaries, setSummaries] = useState([]);
  const [busy, setBusy] = useState(false);

  // Web Call Demo State
  const [callActive, setCallActive] = useState(false);
  const [handsFree, setHandsFree] = useState(true);
  const [callSeconds, setCallSeconds] = useState(0);
  const [liveExtracted, setLiveExtracted] = useState({});

  // Outbound AI Phone Calling (Bolna AI + Exotel)
  const [callConfig, setCallConfig] = useState(null);
  const [calls, setCalls] = useState([]);
  const [activeCall, setActiveCall] = useState(null);
  const [demoPhone, setDemoPhone] = useState('');
  const [confirmCall, setConfirmCall] = useState(false);
  const [callError, setCallError] = useState('');
  const [callingBusy, setCallingBusy] = useState(false);

  const handsFreeRef = useRef(handsFree);
  const callActiveRef = useRef(callActive);
  useEffect(() => {
    handsFreeRef.current = handsFree;
  }, [handsFree]);
  useEffect(() => {
    callActiveRef.current = callActive;
  }, [callActive]);

  useEffect(() => {
    if (!callActive) return;
    const timer = setInterval(() => setCallSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [callActive]);

  const loadData = () => {
    api.listCustomers().then((c) => {
      setCustomers(c);
    });
    api.listVoiceSummaries().then(setSummaries);
    api.getCallingConfig().then((cfg) => {
      setCallConfig(cfg);
      if (!demoPhone && cfg.demo_allowed_phone_number && !cfg.demo_allowed_phone_number.startsWith('(')) {
        setDemoPhone(cfg.demo_allowed_phone_number);
      }
    });
    api.listOutboundCalls().then((list) => {
      setCalls(list);
      if (!activeCall && list.length > 0) setActiveCall(list[0]);
    });
  };

  useEffect(() => {
    loadData();
  }, []);

  const speechControlRef = useRef({ startListening: () => {}, speak: () => {}, stopSpeaking: () => {}, stopListening: () => {}, speechRecognitionSupported: false });

  const sendMessage = useCallback(
    async (text) => {
      const trimmed = (text || '').trim();
      if (!trimmed || !customerId || busy) return;
      setBusy(true);
      const nextHistory = [...transcript, { role: 'user', content: trimmed }];
      setTranscript(nextHistory);
      setInput('');
      try {
        const res = await api.voiceTurn({
          session_id: sessionId,
          customer_id: customerId === 'NEW' ? null : Number(customerId),
          user_message: trimmed,
          history: transcript,
        });
        if (res.customer_id && customerId === 'NEW') {
          setCustomerId(String(res.customer_id));
          api.listCustomers().then(setCustomers);
        }
        if (res.extracted_fields && Object.keys(res.extracted_fields).length > 0) {
          setLiveExtracted((prev) => ({ ...prev, ...res.extracted_fields }));
        }
        const updated = [...nextHistory, { role: 'assistant', content: res.assistant_reply }];
        setTranscript(updated);
        speechControlRef.current.speak(res.assistant_reply, () => {
          if (
            !res.should_end &&
            callActiveRef.current &&
            handsFreeRef.current &&
            speechControlRef.current.speechRecognitionSupported
          ) {
            speechControlRef.current.startListening();
          }
        });
      } finally {
        setBusy(false);
      }
    },
    [customerId, busy, transcript, sessionId]
  );

  const speech = useSpeech(sendMessage);
  speechControlRef.current = speech;

  const {
    speechRecognitionSupported,
    listening,
    speaking,
    micError,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  } = speech;

  const startWebCall = () => {
    const cust = customerId !== 'NEW' ? customers.find((c) => c.id === Number(customerId)) : null;
    const newSid = `voice-${Date.now()}`;
    setSessionId(newSid);
    setSummary(null);
    setLiveExtracted({});
    setCallSeconds(0);
    setCallActive(true);
    const greeting = cust
      ? `Hello ${cust.full_name}, I am the EV Sales Intelligence AI Assistant calling from the EV dealership. Are you interested in purchasing an electric vehicle, and which model interests you?`
      : `Hello! I am the EV Sales Intelligence AI Assistant calling from the EV dealership. May I know your full name, whether you are interested in an EV, and which model you prefer?`;
    setTranscript([{ role: 'assistant', content: greeting }]);
    speak(greeting, () => {
      if (handsFreeRef.current && speechRecognitionSupported) {
        startListening();
      }
    });
  };

  const completeSession = async () => {
    if (!customerId || customerId === 'NEW' || transcript.length === 0) return;
    setCallActive(false);
    stopSpeaking();
    stopListening();
    const res = await api.voiceComplete({
      session_id: sessionId,
      customer_id: Number(customerId),
      transcript,
    });
    setSummary(res);
    loadData();
  };

  const handleInitiateCall = async () => {
    if (!customerId || !confirmCall) return;
    setCallError('');
    setCallingBusy(true);
    try {
      const res = await api.initiateOutboundCall({
        customer_id: Number(customerId),
        recipient_phone: demoPhone.trim() || undefined,
        confirm_call: confirmCall,
      });
      setActiveCall(res.call);
      setConfirmCall(false);
      loadData();
    } catch (err) {
      setCallError(err.message);
    } finally {
      setCallingBusy(false);
    }
  };

  const handleSimulateWebhook = async (providerCallId) => {
    setCallError('');
    setCallingBusy(true);
    try {
      const res = await api.simulateCallComplete(providerCallId, {});
      setActiveCall(res.call);
      loadData();
    } catch (err) {
      setCallError(err.message);
    } finally {
      setCallingBusy(false);
    }
  };

  const selectedCustomer = customers.find((c) => c.id === Number(customerId));
  const formatTimer = (sec) => `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">AI Voice Engagement & Local Web Calling</h1>
        <p className="text-sm text-slate-500">
          Live browser Web Call (microphone + speaker with hands-free auto-listen & typed fallback) plus Bolna AI + Exotel outbound calling.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-slate-900">Web Call Controls</span>
            {callActive && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                Live {formatTimer(callSeconds)}
              </span>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Caller / Customer</label>
            <select
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm bg-white"
            >
              <option value="NEW">+ New Caller (Collect Name & Create CRM Lead)</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.customer_code} — {c.full_name}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={startWebCall}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700"
          >
            <PhoneCall className="w-4 h-4" /> {callActive ? 'Restart Web Call' : 'Start Live Web Call'}
          </button>

          <label className="flex items-center justify-between text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
            <span>Hands-free auto-listen after AI speaks</span>
            <input type="checkbox" checked={handsFree} onChange={(e) => setHandsFree(e.target.checked)} />
          </label>

          <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs space-y-1.5">
            <div className="flex justify-between">
              <span>Browser Speech Recognition:</span>
              <Badge value={speechRecognitionSupported ? 'AVAILABLE' : 'FALLBACK'} />
            </div>
            <div className="flex justify-between">
              <span>Microphone:</span>
              <Badge value={listening ? 'LISTENING' : 'IDLE'} />
            </div>
            <div className="flex justify-between">
              <span>Speaker:</span>
              <Badge value={speaking ? 'SPEAKING' : 'IDLE'} />
            </div>
          </div>

          {micError && <div className="p-2.5 bg-amber-50 border border-amber-200 text-amber-800 text-xs rounded-lg">{micError}</div>}

          <div className="flex gap-2">
            {speechRecognitionSupported && (
              <button
                onClick={listening ? stopListening : startListening}
                className={`flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium ${
                  listening ? 'bg-red-600 text-white' : 'bg-slate-900 text-white'
                }`}
              >
                {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                {listening ? 'Stop Mic' : 'Speak Now'}
              </button>
            )}
            <button
              onClick={stopSpeaking}
              className="px-3 py-2 border border-slate-200 rounded-lg text-slate-700 hover:bg-slate-100"
              title="Interrupt AI Speech"
            >
              {speaking ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
            </button>
          </div>

          <button
            onClick={completeSession}
            disabled={transcript.length === 0}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 border border-emerald-600 text-emerald-700 text-sm font-medium rounded-lg hover:bg-emerald-50 disabled:opacity-50"
          >
            <PhoneOff className="w-4 h-4" /> End Call & Save Summary to CRM
          </button>

          {Object.keys(liveExtracted).length > 0 && (
            <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg text-xs space-y-1">
              <div className="font-semibold text-blue-800">Live Extracted CRM Fields</div>
              <div className="text-slate-700">{JSON.stringify(liveExtracted)}</div>
            </div>
          )}

          {summary && (
            <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs space-y-1">
              <div className="font-semibold text-emerald-800">Saved to CRM (Priority: {summary.lead_priority})</div>
              <p className="text-slate-700">{summary.summary_text}</p>
            </div>
          )}
        </div>

        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-5 flex flex-col h-[540px]">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-slate-900">Live Call Transcript</h2>
            {listening && <span className="text-xs font-medium text-red-600 animate-pulse">Listening to your microphone...</span>}
            {speaking && <span className="text-xs font-medium text-blue-600">AI Assistant speaking...</span>}
          </div>
          <div className="flex-1 overflow-y-auto space-y-3 pr-1">
            {transcript.length === 0 ? (
              <p className="text-sm text-slate-500 text-center py-12">
                Click "Start Live Web Call" to begin a voice call in your browser, or type a message below.
              </p>
            ) : (
              transcript.map((m, i) => (
                <div
                  key={i}
                  className={`p-3 rounded-lg text-sm max-w-[85%] ${
                    m.role === 'user'
                      ? 'ml-auto bg-blue-600 text-white'
                      : 'mr-auto bg-slate-100 text-slate-900 border border-slate-200'
                  }`}
                >
                  <div className="text-[10px] uppercase opacity-75 mb-0.5">
                    {m.role === 'user' ? 'Customer' : 'EV Sales AI Assistant'}
                  </div>
                  {m.content}
                </div>
              ))
            )}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input);
            }}
            className="mt-3 pt-3 border-t border-slate-200 flex gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Typed fallback: e.g. 'I want Ather 450X, budget 1.4 lakh, buying in 7 days with EMI and test ride'"
              className="flex-1 border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-blue-500"
            />
            <button
              type="submit"
              disabled={busy || !input.trim()}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 inline-flex items-center gap-1.5"
            >
              <Send className="w-4 h-4" /> Send
            </button>
          </form>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <PhoneCall className="w-4 h-4 text-blue-600" />
            <h2 className="text-sm font-semibold text-slate-900">Outbound AI Phone Call (Bolna AI + Exotel Demo)</h2>
          </div>
          {callConfig && <Badge value={callConfig.mode} />}
        </div>

        {callError && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg">{callError}</div>}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="space-y-3 p-4 bg-slate-50 border border-slate-200 rounded-lg">
            <div className="text-xs text-slate-700">
              <strong>Selected Customer:</strong> {selectedCustomer ? `${selectedCustomer.full_name} (${selectedCustomer.customer_code})` : 'None'}
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Verified Demo Mobile (E.164)</label>
              <input
                value={demoPhone}
                onChange={(e) => setDemoPhone(e.target.value)}
                placeholder={selectedCustomer?.phone || '+919876543210'}
                className="w-full border border-slate-200 rounded-lg px-3 py-1.5 text-xs bg-white"
              />
            </div>
            <label className="flex items-start gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={confirmCall}
                onChange={(e) => setConfirmCall(e.target.checked)}
                className="mt-0.5"
              />
              <span>I manually confirm initiating one AI demo call to this verified number.</span>
            </label>
            <button
              onClick={handleInitiateCall}
              disabled={!confirmCall || callingBusy || !customerId}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 bg-blue-600 text-white text-xs font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50"
            >
              <PhoneCall className="w-3.5 h-3.5" /> {callingBusy ? 'Initiating...' : 'Initiate AI Call'}
            </button>
          </div>

          <div className="lg:col-span-2 p-4 border border-slate-200 rounded-lg space-y-2.5">
            <div className="flex items-center justify-between">
              <div className="text-xs font-semibold text-slate-900">Active / Latest Call Result</div>
              {activeCall && (
                <div className="flex items-center gap-1.5">
                  <Badge value={activeCall.status} />
                  <Badge value={activeCall.verification_status} />
                </div>
              )}
            </div>
            {activeCall ? (
              <div className="space-y-2 text-xs">
                <div className="text-slate-600">
                  <strong>Call ID:</strong> <span className="font-mono">{activeCall.provider_call_id}</span> ·{' '}
                  <strong>Phone:</strong> {activeCall.recipient_phone} ·{' '}
                  <strong>Duration:</strong> {activeCall.duration_seconds ?? '—'}s
                </div>
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                  <strong>Conversation Summary:</strong> {activeCall.summary}
                </div>
                {Object.keys(activeCall.extracted_data || {}).length > 0 && (
                  <div className="p-2.5 bg-blue-50 border border-blue-200 rounded">
                    <strong>Extracted Requirements:</strong> {JSON.stringify(activeCall.extracted_data)}
                  </div>
                )}
                {activeCall.mode === 'SIMULATED' && activeCall.status === 'QUEUED' && (
                  <button
                    onClick={() => handleSimulateWebhook(activeCall.provider_call_id)}
                    disabled={callingBusy}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 text-white text-xs font-medium rounded-lg hover:bg-emerald-700"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Simulate Call Completion Webhook & Verify CRM
                  </button>
                )}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No outbound AI calls initiated yet.</p>
            )}
          </div>
        </div>

        {calls.length > 0 && (
          <div className="overflow-x-auto border-t border-slate-200 pt-3">
            <div className="text-xs font-semibold text-slate-700 mb-2">Outbound Call History</div>
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="px-3 py-2">Customer</th>
                  <th className="px-3 py-2">Phone</th>
                  <th className="px-3 py-2">Mode</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Duration</th>
                  <th className="px-3 py-2">Verified</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {calls.map((c) => (
                  <tr key={c.id} onClick={() => setActiveCall(c)} className="hover:bg-slate-50 cursor-pointer">
                    <td className="px-3 py-2 font-medium text-slate-900">{c.customer_name}</td>
                    <td className="px-3 py-2 text-slate-600">{c.recipient_phone}</td>
                    <td className="px-3 py-2"><Badge value={c.mode} /></td>
                    <td className="px-3 py-2"><Badge value={c.status} /></td>
                    <td className="px-3 py-2 text-slate-600">{c.duration_seconds ?? '—'}s</td>
                    <td className="px-3 py-2"><Badge value={c.verification_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold text-slate-900">Saved Conversation Summaries</h2>
        <div className="space-y-2">
          {summaries.map((s) => (
            <div key={s.id} className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs">
              <div className="font-semibold text-slate-900">{s.customer_name}</div>
              <div className="text-slate-700 mt-0.5">{s.summary_text}</div>
              <div className="text-blue-700 mt-0.5">Next Best Action: {s.next_best_action}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
