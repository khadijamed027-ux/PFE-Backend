"""
Pool Whisper — gestion multi-utilisateurs
✅ Queue async
✅ Pas de crash avec plusieurs users
✅ Logs propres
"""
import asyncio
import logging
import time
import tempfile
import os
import io
import wave

logger = logging.getLogger('apps.recitation')

# Nombre max de workers Whisper parallèles
MAX_WORKERS = 2


class WhisperPool:
    """
    Pool de workers Whisper
    Gère la file d'attente pour multi-users
    """
    _instance  = None
    _semaphore = None
    _model     = None
    _lock      = asyncio.Lock()

    @classmethod
    async def get_instance(cls):
        async with cls._lock:
            if cls._instance is None:
                cls._instance  = cls()
                cls._semaphore = asyncio.Semaphore(MAX_WORKERS)
                await cls._instance._charger()
            return cls._instance

    async def _charger(self):
        """Charger faster-whisper ou whisper standard"""
        def _load():
            # Essayer faster-whisper d'abord
            try:
                from faster_whisper import WhisperModel
                logger.info("[Whisper] 🔄 Chargement faster-whisper...")
                model = WhisperModel(
                    'small',
                    device='cpu',
                    compute_type='int8',
                    num_workers=MAX_WORKERS,
                )
                logger.info("[Whisper] ✅ faster-whisper prêt !")
                return ('faster', model)
            except ImportError:
                pass

            # Fallback whisper standard
            try:
                import whisper
                logger.info("[Whisper] 🔄 Chargement whisper standard...")
                model = whisper.load_model('small')
                logger.info("[Whisper] ✅ whisper standard prêt !")
                return ('standard', model)
            except Exception as e:
                logger.error(f"[Whisper] ❌ Impossible de charger: {e}")
                return (None, None)

        loop = asyncio.get_event_loop()
        type_model, model = await loop.run_in_executor(None, _load)
        self._type_model = type_model
        self._model      = model

    async def transcrire(
        self,
        audio_bytes: bytes,
        langue:      str = 'ar',
        prompt:      str = 'بسم الله الرحمن الرحيم',
    ) -> dict:
        """
        Transcrire avec gestion de la queue
        ✅ Multi-users safe
        """
        if not audio_bytes:
            return self._resultat_vide()

        # ✅ Queue — attendre un slot libre
        async with self._semaphore:
            debut = time.time()
            try:
                resultat = await self._transcrire_interne(
                    audio_bytes, langue, prompt
                )
                duree = round((time.time() - debut) * 1000)
                logger.debug(
                    f"[Whisper] ✅ Transcription en {duree}ms: "
                    f"'{resultat.get('text', '')[:50]}'"
                )
                return resultat
            except Exception as e:
                logger.error(f"[Whisper] ❌ Erreur transcription: {e}")
                return self._resultat_vide()

    async def _transcrire_interne(
        self, audio_bytes: bytes, langue: str, prompt: str
    ) -> dict:
        def _run():
            if self._model is None:
                return self._resultat_vide()

            wav_bytes = self._to_wav(audio_bytes)
            with tempfile.NamedTemporaryFile(
                suffix='.wav', delete=False
            ) as f:
                f.write(wav_bytes)
                tmp = f.name

            try:
                if self._type_model == 'faster':
                    return self._transcrire_faster(tmp, langue, prompt)
                else:
                    return self._transcrire_standard(tmp, langue, prompt)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _run)

    def _transcrire_faster(
        self, tmp: str, langue: str, prompt: str
    ) -> dict:
        segments, info = self._model.transcribe(
            tmp,
            language=langue,
            initial_prompt=prompt,
            beam_size=3,
            temperature=0.0,
            vad_filter=True,
            vad_parameters={
                'min_silence_duration_ms': 300,
                'threshold':               0.5,
            },
            word_timestamps=True,
        )
        texte = ''
        mots  = []
        for seg in segments:
            texte += seg.text
            if hasattr(seg, 'words') and seg.words:
                for mot in seg.words:
                    mots.append({
                        'mot':   mot.word.strip(),
                        'debut': round(mot.start, 2),
                        'fin':   round(mot.end, 2),
                        'score': round(mot.probability, 2),
                    })
        return {
            'text':   texte.strip(),
            'mots':   mots,
            'langue': info.language,
        }

    def _transcrire_standard(
        self, tmp: str, langue: str, prompt: str
    ) -> dict:
        result = self._model.transcribe(
            tmp,
            language=langue,
            initial_prompt=prompt,
            word_timestamps=True,
            temperature=0.0,
        )
        mots = []
        for seg in result.get('segments', []):
            for mot in seg.get('words', []):
                mots.append({
                    'mot':   mot['word'].strip(),
                    'debut': round(mot['start'], 2),
                    'fin':   round(mot['end'], 2),
                    'score': round(mot.get('probability', 0.9), 2),
                })
        return {
            'text':   result.get('text', '').strip(),
            'mots':   mots,
            'langue': langue,
        }

    @staticmethod
    def _to_wav(audio_bytes: bytes) -> bytes:
        try:
            buf = io.BytesIO()
            with wave.open(buf, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(16000)
                wf.writeframes(audio_bytes)
            return buf.getvalue()
        except Exception:
            return audio_bytes

    @staticmethod
    def _resultat_vide() -> dict:
        return {'text': '', 'mots': [], 'langue': 'ar'}