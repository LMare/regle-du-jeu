#!/usr/bin/env python3
"""Serveur Piper pour scripts/tts.ts : garde les voix chargées entre deux phrases.

Lancer `piper` pour chaque morceau recharge le modèle ONNX à chaque fois (l'essentiel du temps).
Ici, une requête JSON par ligne sur stdin, une réponse JSON par ligne sur stdout :
  → {"id": 1, "model": "/…/fr_FR-siwis-medium.onnx", "text": "…", "out": "/tmp/x.wav",
     "length_scale": 1.08, "sentence_silence": 0.25, "speaker": null}
  ← {"id": 1, "ok": true}            ou   {"id": 1, "error": "…"}
Threads ONNX par processus : PIPER_THREADS (défaut : laissé à onnxruntime).
"""
import json, os, sys, wave

import onnxruntime
try:
    from piper_tts import PiperVoice, SynthesisConfig
except ImportError:                    # piper-tts < 1.9 : paquet « piper »
    from piper import PiperVoice, SynthesisConfig

THREADS = int(os.environ.get('PIPER_THREADS', '0'))
voices = {}

def voice(model):
    if model not in voices:
        v = PiperVoice.load(model)
        if THREADS:
            opts = onnxruntime.SessionOptions()
            opts.intra_op_num_threads = THREADS
            opts.inter_op_num_threads = 1
            v.session = onnxruntime.InferenceSession(model, sess_options=opts, providers=['CPUExecutionProvider'])
        voices[model] = v
    return voices[model]

def main():
    out = sys.stdout
    sys.stdout = sys.stderr            # rien d'autre que les réponses sur le vrai stdout
    for line in sys.stdin:
        if not line.strip(): continue
        req = json.loads(line)
        try:
            v = voice(req['model'])
            cfg = SynthesisConfig(length_scale=req.get('length_scale'), speaker_id=req.get('speaker'),
                                  sentence_silence=req.get('sentence_silence', 0.0))
            with wave.open(req['out'], 'wb') as w:
                v.synthesize_wav(req['text'], w, syn_config=cfg)
            res = {'id': req['id'], 'ok': True}
        except Exception as e:  # la requête échoue, le serveur continue
            res = {'id': req['id'], 'error': f'{type(e).__name__}: {e}'}
        out.write(json.dumps(res) + '\n'); out.flush()

if __name__ == '__main__':
    main()
