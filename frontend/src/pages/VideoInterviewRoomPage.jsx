import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Camera,
  CameraOff,
  CheckCircle2,
  Loader2,
  Mic,
  MicOff,
  PhoneOff,
  ShieldCheck,
  Sparkles,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { humanizeLabel } from '../lib/format';
import { Alert, LoadingState } from '../components/ui';

function formatTimer(seconds) {
  const mins = String(Math.floor(seconds / 60)).padStart(2, '0');
  const secs = String(seconds % 60).padStart(2, '0');
  return `${mins}:${secs}`;
}

function getSpeechRecognitionCtor() {
  if (typeof window === 'undefined') return null;
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

export default function VideoInterviewRoomPage() {
  const { interviewId } = useParams();
  const navigate = useNavigate();

  const [interview, setInterview] = useState(null);
  const [phase, setPhase] = useState('loading'); // loading | lobby | live | finishing | done | error
  const [consentChecked, setConsentChecked] = useState(false);
  const [error, setError] = useState('');

  // Active conversational state
  const [currentQuestion, setCurrentQuestion] = useState(null);
  const [history, setHistory] = useState([]);
  const [transcript, setTranscript] = useState('');
  const [aiState, setAiState] = useState('idle'); // speaking | listening | thinking | idle
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [submittingTurn, setSubmittingTurn] = useState(false);

  // Media / recording state
  const [micMuted, setMicMuted] = useState(false);
  const [camOff, setCamOff] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [sttSupported, setSttSupported] = useState(true);
  const [uploadStatus, setUploadStatus] = useState('');

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const recognitionRef = useRef(null);
  const timerRef = useRef(null);
  const elapsedRef = useRef(0);
  const shouldListenRef = useRef(false);
  const finalizedTranscriptRef = useRef('');

  const stopSpeechSynthesis = useCallback(() => {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
  }, []);

  const stopRecognition = useCallback(() => {
    shouldListenRef.current = false;
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
      } catch {
        // ignore stop errors
      }
      recognitionRef.current = null;
    }
  }, []);

  const cleanupMedia = useCallback(() => {
    stopSpeechSynthesis();
    stopRecognition();
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      try {
        recorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setIsRecording(false);
  }, [stopRecognition, stopSpeechSynthesis]);

  useEffect(() => {
    setSttSupported(Boolean(getSpeechRecognitionCtor()));
    apiRequest(`/api/v1/interviews/my/${interviewId}`)
      .then((data) => {
        setInterview(data);
        if (data.status === 'COMPLETED') {
          setPhase('done');
        } else {
          setPhase('lobby');
        }
      })
      .catch((err) => {
        setError(err.message || 'Interview not found');
        setPhase('error');
      });

    return () => {
      cleanupMedia();
    };
  }, [interviewId, cleanupMedia]);

  // Attach live stream to video element whenever phase becomes live
  useEffect(() => {
    if (phase === 'live' && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [phase]);

  const startRecognition = useCallback(() => {
    const SpeechCtor = getSpeechRecognitionCtor();
    if (!SpeechCtor) {
      setSttSupported(false);
      return;
    }

    stopRecognition();
    shouldListenRef.current = true;

    const recognition = new SpeechCtor();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = 'en-US';

    recognition.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalizedTranscriptRef.current =
            `${finalizedTranscriptRef.current} ${chunk}`.trim();
        } else {
          interim += chunk;
        }
      }
      const combined = `${finalizedTranscriptRef.current} ${interim}`.trim();
      setTranscript(combined);
    };

    recognition.onerror = () => {
      // Keep editable transcript available even if browser STT hiccups
    };

    recognition.onend = () => {
      if (shouldListenRef.current) {
        try {
          recognition.start();
        } catch {
          // ignore rapid restart errors
        }
      }
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
      setAiState('listening');
    } catch {
      // ignore start race
    }
  }, [stopRecognition]);

  const speakQuestion = useCallback(
    (text) => {
      if (!voiceEnabled || typeof window === 'undefined' || !window.speechSynthesis) {
        startRecognition();
        return;
      }

      stopSpeechSynthesis();
      stopRecognition();
      setAiState('speaking');

      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = 1.0;
      utterance.pitch = 1.0;
      utterance.onend = () => {
        startRecognition();
      };
      utterance.onerror = () => {
        startRecognition();
      };
      window.speechSynthesis.speak(utterance);
    },
    [voiceEnabled, startRecognition, stopRecognition, stopSpeechSynthesis],
  );

  const startRecordingStream = (stream) => {
    chunksRef.current = [];
    const candidates = [
      'video/webm;codecs=vp9,opus',
      'video/webm;codecs=vp8,opus',
      'video/webm',
    ];
    const mimeType = candidates.find(
      (type) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(type),
    );
    const recorder = mimeType
      ? new MediaRecorder(stream, { mimeType })
      : new MediaRecorder(stream);

    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        chunksRef.current.push(event.data);
      }
    };

    recorder.start(1000);
    recorderRef.current = recorder;
    setIsRecording(true);
    elapsedRef.current = 0;
    setElapsedSeconds(0);
    timerRef.current = setInterval(() => {
      elapsedRef.current += 1;
      setElapsedSeconds(elapsedRef.current);
    }, 1000);
  };

  const handleJoinInterview = async () => {
    if (!consentChecked) return;
    setError('');

    try {
      // 1. Request camera + microphone permission
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' },
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      streamRef.current = stream;

      // 2. Notify backend that candidate granted recording consent & started
      const started = await apiRequest(`/api/v1/interviews/${interviewId}/start`, {
        method: 'POST',
        body: { recording_consent: true },
      });
      setInterview(started);

      const answered = (started.questions || []).filter((q) => q.candidate_answer);
      const nextQ =
        (started.questions || []).find((q) => !q.candidate_answer) ||
        started.questions?.[0];

      setHistory(answered);
      setCurrentQuestion(nextQ || null);
      finalizedTranscriptRef.current = '';
      setTranscript('');

      // 3. Start recording full interview video + audio
      startRecordingStream(stream);
      setPhase('live');

      // 4. AI speaks the first question aloud
      if (nextQ) {
        setTimeout(() => speakQuestion(nextQ.question_text), 400);
      }
    } catch (err) {
      cleanupMedia();
      setError(
        err?.name === 'NotAllowedError'
          ? 'Camera and microphone access was denied. Please allow permissions in your browser and try again.'
          : err.message || 'Unable to start video interview.',
      );
    }
  };

  const stopRecorderAndUpload = async () => {
    setUploadStatus('Uploading interview video recording...');
    const recorder = recorderRef.current;

    const blob = await new Promise((resolve) => {
      if (!recorder || recorder.state === 'inactive') {
        resolve(
          chunksRef.current.length
            ? new Blob(chunksRef.current, { type: 'video/webm' })
            : null,
        );
        return;
      }

      recorder.onstop = () => {
        resolve(
          chunksRef.current.length
            ? new Blob(chunksRef.current, { type: 'video/webm' })
            : null,
        );
      };
      recorder.stop();
    });

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setIsRecording(false);

    if (!blob || blob.size === 0) {
      setUploadStatus('Recording was empty; answers were still submitted.');
      return;
    }

    const formData = new FormData();
    formData.append('recording', blob, `interview-${interviewId}.webm`);
    formData.append('duration_seconds', String(elapsedRef.current));

    try {
      await apiRequest(`/api/v1/interviews/${interviewId}/recording`, {
        method: 'POST',
        body: formData,
      });
      setUploadStatus('Video recording uploaded securely for recruiter review.');
    } catch (err) {
      setUploadStatus(`Answers saved, but video upload failed: ${err.message}`);
    }
  };

  const handleSubmitTurn = async (endEarly = false) => {
    if (!currentQuestion) return;
    const answerText = transcript.trim();
    if (!endEarly && answerText.length < 2) {
      setError('Speak or type your answer before moving to the next question.');
      return;
    }

    setError('');
    setSubmittingTurn(true);
    stopSpeechSynthesis();
    stopRecognition();
    setAiState('thinking');

    try {
      const resp = await apiRequest(`/api/v1/interviews/${interviewId}/next-turn`, {
        method: 'POST',
        body: {
          question_id: currentQuestion.id,
          answer: answerText || '(Candidate ended interview early)',
          end_early: endEarly,
        },
      });

      setInterview(resp.interview);
      setHistory((resp.interview.questions || []).filter((q) => q.candidate_answer));
      finalizedTranscriptRef.current = '';
      setTranscript('');

      if (resp.done || !resp.next_question) {
        setPhase('finishing');
        await stopRecorderAndUpload();
        setPhase('done');
      } else {
        setCurrentQuestion(resp.next_question);
        speakQuestion(resp.next_question.question_text);
      }
    } catch (err) {
      setError(err.message || 'Could not process your answer.');
      setAiState('idle');
    } finally {
      setSubmittingTurn(false);
    }
  };

  const toggleMic = () => {
    const tracks = streamRef.current?.getAudioTracks() || [];
    const nextMuted = !micMuted;
    tracks.forEach((t) => {
      t.enabled = !nextMuted;
    });
    setMicMuted(nextMuted);
    if (nextMuted) {
      stopRecognition();
    } else if (phase === 'live') {
      startRecognition();
    }
  };

  const toggleCamera = () => {
    const tracks = streamRef.current?.getVideoTracks() || [];
    const nextOff = !camOff;
    tracks.forEach((t) => {
      t.enabled = !nextOff;
    });
    setCamOff(nextOff);
  };

  if (phase === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-white">
        <LoadingState label="Preparing AI video interview room..." />
      </div>
    );
  }

  if (phase === 'error') {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-950 px-4 text-white">
        <div className="w-full max-w-md space-y-4">
          <Alert type="error">{error}</Alert>
          <Link
            to="/portal"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-400"
          >
            <ArrowLeft className="h-4 w-4" /> Back to Candidate Portal
          </Link>
        </div>
      </div>
    );
  }

  if (phase === 'finishing') {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-slate-950 px-4 text-center text-white">
        <Loader2 className="h-10 w-10 animate-spin text-indigo-400" />
        <h2 className="text-xl font-bold">Wrapping up your interview...</h2>
        <p className="text-sm text-slate-400">
          {uploadStatus || 'Saving recording and generating recruiter report...'}
        </p>
      </div>
    );
  }

  if (phase === 'done') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4 text-white">
        <div className="w-full max-w-lg rounded-3xl border border-slate-800 bg-slate-900 p-8 text-center shadow-2xl">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-500/15 text-emerald-400">
            <CheckCircle2 className="h-8 w-8" />
          </div>
          <h1 className="text-2xl font-bold">Interview Completed</h1>
          <p className="mt-2 text-sm text-slate-300">
            Thank you for completing your AI screening interview for{' '}
            <span className="font-semibold text-white">{interview?.job_title}</span>.
          </p>
          {uploadStatus && (
            <p className="mt-4 rounded-xl bg-slate-800/80 px-4 py-2.5 text-xs text-slate-300">
              {uploadStatus}
            </p>
          )}
          <p className="mt-4 text-xs text-slate-400">
            The hiring team will review your recording and assessment report. Human
            recruiters always make the final hiring decision.
          </p>
          <button
            onClick={() => navigate('/portal')}
            className="mt-6 w-full rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-500"
          >
            Return to Candidate Portal
          </button>
        </div>
      </div>
    );
  }

  if (phase === 'lobby') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-10 text-white">
        <div className="w-full max-w-xl rounded-3xl border border-slate-800 bg-slate-900 p-8 shadow-2xl">
          <Link
            to="/portal"
            className="mb-6 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Portal
          </Link>

          <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-indigo-500/15 px-3 py-1 text-xs font-semibold text-indigo-300">
            <Sparkles className="h-3.5 w-3.5" />
            Adaptive AI Video Interview
          </div>

          <h1 className="text-2xl font-bold">{interview?.job_title}</h1>
          <p className="mt-1 text-sm text-slate-400">
            {interview?.organization_name} · Up to {interview?.max_questions} conversational questions
          </p>

          <div className="mt-6 space-y-2.5 rounded-2xl border border-slate-800 bg-slate-950/60 p-4 text-xs text-slate-300">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              Before you join
            </div>
            <ul className="list-inside list-disc space-y-1.5 text-slate-400">
              <li>Your camera and microphone will stay active and recorded during the call.</li>
              <li>The AI interviewer speaks each question aloud and adapts follow-ups to your answers.</li>
              <li>Live speech transcription works best in Chrome or Edge (you can also edit your transcript manually).</li>
              <li>Your recording is stored privately for the hiring team only.</li>
            </ul>
          </div>

          {error && <Alert type="error" className="mt-5">{error}</Alert>}

          <label className="mt-6 flex cursor-pointer items-start gap-3 rounded-xl border border-slate-700 bg-slate-800/50 p-4 text-xs text-slate-200">
            <input
              type="checkbox"
              checked={consentChecked}
              onChange={(e) => setConsentChecked(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-slate-600 text-indigo-600"
            />
            <span>
              I consent to having my camera, microphone, and interview recording captured
              and reviewed by the hiring team for this application.
            </span>
          </label>

          <button
            onClick={handleJoinInterview}
            disabled={!consentChecked}
            className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-600/25 transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Camera className="h-4 w-4" />
            Grant Camera & Start Interview
          </button>
        </div>
      </div>
    );
  }

  // LIVE VIDEO CALL STUDIO
  const turnNumber = history.length + 1;
  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-white">
      {/* Top call bar */}
      <header className="flex items-center justify-between border-b border-slate-800 px-5 py-3">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-xs font-extrabold">
            Z
          </div>
          <div>
            <div className="text-sm font-semibold">{interview?.job_title}</div>
            <div className="text-[11px] text-slate-400">
              {interview?.organization_name} · Question {Math.min(turnNumber, interview?.max_questions || turnNumber)} of{' '}
              {interview?.max_questions}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {isRecording && (
            <span className="inline-flex items-center gap-2 rounded-full bg-rose-500/20 px-3 py-1 text-xs font-semibold text-rose-300 ring-1 ring-rose-500/40">
              <span className="h-2 w-2 animate-pulse rounded-full bg-rose-500" />
              REC · {formatTimer(elapsedSeconds)}
            </span>
          )}
        </div>
      </header>

      {/* Main studio */}
      <div className="mx-auto grid w-full max-w-7xl flex-1 gap-4 p-4 lg:grid-cols-12">
        {/* Video stage */}
        <div className="flex flex-col gap-4 lg:col-span-8">
          <div className="grid flex-1 gap-4 sm:grid-cols-2">
            {/* AI Interviewer tile */}
            <div className="relative flex min-h-[260px] flex-col items-center justify-center overflow-hidden rounded-3xl border border-slate-800 bg-gradient-to-br from-slate-900 via-indigo-950/60 to-slate-900 p-6 text-center">
              <div
                className={`mb-5 flex h-24 w-24 items-center justify-center rounded-full bg-indigo-600/25 ring-2 transition ${
                  aiState === 'speaking'
                    ? 'scale-105 ring-indigo-400 shadow-[0_0_40px_rgba(99,102,241,0.5)]'
                    : aiState === 'thinking'
                      ? 'animate-pulse ring-amber-400'
                      : 'ring-emerald-400/60'
                }`}
              >
                <Sparkles className="h-10 w-10 text-indigo-300" />
              </div>
              <div className="text-sm font-bold text-white">ZABHRIX AI Interviewer</div>
              <div className="mt-1 text-xs font-medium text-indigo-300">
                {aiState === 'speaking'
                  ? 'Speaking question...'
                  : aiState === 'thinking'
                    ? 'Thinking of follow-up...'
                    : aiState === 'listening'
                      ? 'Listening to your answer...'
                      : 'Ready'}
              </div>
            </div>

            {/* Candidate camera tile */}
            <div className="relative min-h-[260px] overflow-hidden rounded-3xl border border-slate-800 bg-slate-900">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`h-full w-full scale-x-[-1] object-cover ${camOff ? 'opacity-0' : 'opacity-100'}`}
              />
              {camOff && (
                <div className="absolute inset-0 flex flex-col items-center justify-center text-slate-400">
                  <CameraOff className="mb-2 h-8 w-8" />
                  <span className="text-xs">Camera off</span>
                </div>
              )}
              <div className="absolute bottom-3 left-3 flex items-center gap-2 rounded-full bg-slate-950/75 px-3 py-1 text-xs font-medium backdrop-blur">
                {micMuted ? (
                  <MicOff className="h-3.5 w-3.5 text-rose-400" />
                ) : (
                  <Mic className="h-3.5 w-3.5 text-emerald-400" />
                )}
                You (Recorded)
              </div>
            </div>
          </div>

          {/* Current question subtitle banner */}
          <div className="rounded-2xl border border-indigo-500/30 bg-slate-900 p-5">
            <div className="mb-1.5 flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">
                Q{currentQuestion?.order_index} · {humanizeLabel(currentQuestion?.category)}
              </span>
              <button
                onClick={() =>
                  currentQuestion && speakQuestion(currentQuestion.question_text)
                }
                className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-700"
              >
                <Volume2 className="h-3.5 w-3.5" /> Replay voice
              </button>
            </div>
            <p className="text-base leading-relaxed font-medium text-white sm:text-lg">
              {currentQuestion?.question_text}
            </p>
          </div>

          {error && <Alert type="error">{error}</Alert>}
        </div>

        {/* Live transcript & history panel */}
        <div className="flex flex-col gap-4 rounded-3xl border border-slate-800 bg-slate-900 p-5 lg:col-span-4">
          <div className="flex-1 space-y-3 overflow-y-auto">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Your Live Answer Transcript
            </h2>
            {!sttSupported && (
              <p className="rounded-xl bg-amber-500/10 p-2.5 text-[11px] text-amber-300">
                Browser speech-to-text is unavailable here — video/audio is still
                recording. Type or paste your answer summary below to continue.
              </p>
            )}
            <textarea
              rows={6}
              value={transcript}
              onChange={(e) => {
                finalizedTranscriptRef.current = e.target.value;
                setTranscript(e.target.value);
              }}
              placeholder="Speak clearly into your mic — your words will appear here live (you can also edit)..."
              className="w-full rounded-2xl border border-slate-700 bg-slate-950 p-3.5 text-sm leading-relaxed text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
            <button
              onClick={() => handleSubmitTurn(false)}
              disabled={submittingTurn}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50"
            >
              {submittingTurn ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  AI is thinking...
                </>
              ) : turnNumber >= (interview?.max_questions || 5) ? (
                <>
                  Finish & Submit Interview
                  <CheckCircle2 className="h-4 w-4" />
                </>
              ) : (
                <>
                  Next Question
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>

            {history.length > 0 && (
              <div className="space-y-2 border-t border-slate-800 pt-4">
                <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Conversation History
                </h3>
                {history.map((item) => (
                  <div
                    key={item.id}
                    className="rounded-xl bg-slate-950/70 p-3 text-xs"
                  >
                    <div className="font-semibold text-indigo-300">
                      Q{item.order_index}: {item.question_text}
                    </div>
                    <div className="mt-1 text-slate-400">
                      {item.candidate_answer}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Bottom controls */}
      <footer className="flex flex-wrap items-center justify-center gap-3 border-t border-slate-800 bg-slate-900/90 px-4 py-4">
        <button
          onClick={toggleMic}
          className={`flex h-11 w-11 items-center justify-center rounded-full transition ${
            micMuted ? 'bg-rose-600 text-white' : 'bg-slate-800 text-white hover:bg-slate-700'
          }`}
          title={micMuted ? 'Unmute mic' : 'Mute mic'}
        >
          {micMuted ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
        </button>
        <button
          onClick={toggleCamera}
          className={`flex h-11 w-11 items-center justify-center rounded-full transition ${
            camOff ? 'bg-rose-600 text-white' : 'bg-slate-800 text-white hover:bg-slate-700'
          }`}
          title={camOff ? 'Turn camera on' : 'Turn camera off'}
        >
          {camOff ? <CameraOff className="h-5 w-5" /> : <Camera className="h-5 w-5" />}
        </button>
        <button
          onClick={() => {
            if (voiceEnabled) stopSpeechSynthesis();
            setVoiceEnabled((v) => !v);
          }}
          className={`flex h-11 w-11 items-center justify-center rounded-full transition ${
            !voiceEnabled
              ? 'bg-slate-700 text-slate-300'
              : 'bg-slate-800 text-white hover:bg-slate-700'
          }`}
          title={voiceEnabled ? 'Mute AI voice' : 'Unmute AI voice'}
        >
          {voiceEnabled ? (
            <Volume2 className="h-5 w-5" />
          ) : (
            <VolumeX className="h-5 w-5" />
          )}
        </button>
        <button
          onClick={() => handleSubmitTurn(true)}
          disabled={submittingTurn}
          className="inline-flex h-11 items-center gap-2 rounded-full bg-rose-600 px-5 text-sm font-semibold text-white transition hover:bg-rose-500 disabled:opacity-50"
        >
          <PhoneOff className="h-4 w-4" />
          End & Save Recording
        </button>
      </footer>
    </div>
  );
}
