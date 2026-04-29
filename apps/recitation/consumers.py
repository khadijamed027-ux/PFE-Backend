"""
WebSocket Consumers — Mahdara System
"""
import json
import base64
import asyncio
import time
import os
import uuid
import io
import wave
import tempfile
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .warsh_data import get_ayat_warsh, SOURATES_WARSH
from .comparaison_warsh import comparer_temps_reel
from .vad import VADBuffer


# ══════════════════════════════════════════════════════════════════════════════
# Paramètres sécurité
# ══════════════════════════════════════════════════════════════════════════════
MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10MB
RATE_LIMIT_MSG = 50                 # messages/seconde


# ══════════════════════════════════════════════════════════════════════════════
# 🎤 RecitationConsumer
# ══════════════════════════════════════════════════════════════════════════════

class RecitationConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user = self.scope.get('user')

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        self.session_id              = self.scope['url_route']['kwargs']['session_id']
        self.sourate                 = 'Al-Fatiha'
        self.numero_ayah             = 1
        self.transcription_complete  = ''
        self.mots_horodates_complets = []
        self.msg_count               = 0
        self.msg_reset_at            = time.time()

        # VAD
        self.vad = VADBuffer(
            seuil_silence=0.008,
            silence_max_ms=400,
            min_audio_ms=200,
        )

        # Stats
        self.stats = {
            'total_ayat':     0,
            'total_corrects': 0,
            'total_erreurs':  0,
            'scores':         [],
            'debut':          time.time(),
        }

        await self.accept()

        ayat = get_ayat_warsh(self.sourate)
        await self.send(text_data=json.dumps({
            'type':    'connected',
            'message': 'متصل ! ابدأ التلاوة 🎤',
            'sourate': self.sourate,
            'nom_ar':  SOURATES_WARSH[self.sourate]['nom_ar'],
            'ayah': {
                'numero':     1,
                'texte':      ayat[0] if ayat else '',
                'total_ayat': len(ayat),
            },
            'user': {
                'id':   self.user.id,
                'nom':  self.user.nom_complet,
                'role': self.user.role,
            },
        }, ensure_ascii=False))

    async def disconnect(self, close_code):
        reste = self.vad.forcer_traitement()
        if reste:
            await self._traiter_audio(reste)
        self.transcription_complete  = ''
        self.mots_horodates_complets = []

    async def receive(self, text_data=None, bytes_data=None):
        if not await self._check_rate_limit():
            return

        try:
            if bytes_data:
                if len(bytes_data) > MAX_AUDIO_SIZE:
                    await self.send(text_data=json.dumps({
                        'type':  'error',
                        'error': 'الصوت كبير جداً'
                    }))
                    return
                await self._recevoir_audio(bytes_data)

            elif text_data:
                data = json.loads(text_data)
                await self._commande(data)

        except Exception as e:
            await self.send(text_data=json.dumps({
                'type':  'error',
                'error': str(e)
            }, ensure_ascii=False))

    async def _recevoir_audio(self, chunk: bytes):
        audio_pret, etat = self.vad.ajouter(chunk)

        if etat == 'parole':
            await self.send(text_data=json.dumps({
                'type':   'vad_status',
                'parole': True,
                'msg':    '🎤 يتحدث...',
            }, ensure_ascii=False))
        elif etat == 'silence' and not self.vad.en_parole:
            await self.send(text_data=json.dumps({
                'type':   'vad_status',
                'parole': False,
                'msg':    '🔇 صمت',
            }, ensure_ascii=False))

        if audio_pret and len(audio_pret) > 0:
            await self._traiter_audio(audio_pret)

    async def _commande(self, data: dict):
        cmd = data.get('type', '')

        if cmd == 'audio_chunk':
            b64 = data.get('audio', '') or data.get('audio_base64', '')
            if b64:
                audio = base64.b64decode(b64)
                await self._recevoir_audio(audio)

        elif cmd == 'fin_chunk':
            reste = self.vad.forcer_traitement()
            if reste:
                await self._traiter_audio(reste)

        elif cmd == 'set_sourate':
            await self._set_sourate(data.get('sourate', 'Al-Fatiha'))

        elif cmd == 'set_ayah':
            await self._set_ayah(int(data.get('numero', 1)))

        elif cmd == 'resume':
            await self._envoyer_resume()

        elif cmd == 'ping':
            await self.send(text_data=json.dumps({'type': 'pong'}))

    async def _set_sourate(self, nom: str):
        if nom not in SOURATES_WARSH:
            await self.send(text_data=json.dumps({
                'type':      'error',
                'error':     f'السورة "{nom}" غير موجودة',
                'disponibles': list(SOURATES_WARSH.keys()),
            }, ensure_ascii=False))
            return

        self.sourate                 = nom
        self.numero_ayah             = 1
        self.transcription_complete  = ''
        self.mots_horodates_complets = []
        self.vad.reset()

        ayat = get_ayat_warsh(nom)
        await self.send(text_data=json.dumps({
            'type':    'sourate_ok',
            'sourate': nom,
            'nom_ar':  SOURATES_WARSH[nom]['nom_ar'],
            'ayah': {
                'numero':     1,
                'texte':      ayat[0] if ayat else '',
                'total_ayat': len(ayat),
            }
        }, ensure_ascii=False))

    async def _set_ayah(self, numero: int):
        self.numero_ayah             = numero
        self.transcription_complete  = ''
        self.mots_horodates_complets = []
        self.vad.reset()

        ayat = get_ayat_warsh(self.sourate)
        idx  = min(numero - 1, len(ayat) - 1)
        await self.send(text_data=json.dumps({
            'type': 'ayah_ok',
            'ayah': {
                'numero':     numero,
                'texte':      ayat[idx],
                'total_ayat': len(ayat),
            }
        }, ensure_ascii=False))

    async def _traiter_audio(self, audio_bytes: bytes):
        """Pipeline: Audio → Whisper → Warsh → Feedback"""

        # 1. Transcription
        transcription_chunk = await self._whisper_transcrire(audio_bytes)

        if not transcription_chunk.strip():
            return

        # 2. Accumulation ✅
        self.transcription_complete = (
            self.transcription_complete + ' ' + transcription_chunk
        ).strip()

        # 3. Warsh
        ayat      = get_ayat_warsh(self.sourate)
        idx       = min(self.numero_ayah - 1, len(ayat) - 1)
        texte_ref = ayat[idx] if ayat else ''

        # 4. Comparaison intelligente
        resultat = comparer_temps_reel(
            self.transcription_complete, texte_ref
        )

        self.stats['scores'].append(resultat['score'])
        self.stats['total_corrects'] += resultat['nb_corrects']
        self.stats['total_erreurs']  += resultat['nb_erreurs']

        # 5. Feedback immédiat
        await self.send(text_data=json.dumps({
            **resultat,
            'sourate':              self.sourate,
            'ayah_numero':          self.numero_ayah,
            'ayah_reference':       texte_ref,
            'transcription_chunk':  transcription_chunk,
            'transcription_totale': self.transcription_complete,
        }, ensure_ascii=False))

        # 6. Ayah complète → suivante
        if resultat.get('ayah_complete'):
            await self._sauvegarder(self.transcription_complete, resultat)
            self.stats['total_ayat'] += 1

            # Reset ✅
            self.transcription_complete  = ''
            self.mots_horodates_complets = []
            self.vad.reset()

            if self.numero_ayah < len(ayat):
                self.numero_ayah += 1
                await self.send(text_data=json.dumps({
                    'type':    'ayah_suivante',
                    'message': 'أحسنت ! انتقل للآية التالية 🌟',
                    'ayah': {
                        'numero':     self.numero_ayah,
                        'texte':      ayat[self.numero_ayah - 1],
                        'total_ayat': len(ayat),
                    }
                }, ensure_ascii=False))
            else:
                await self._envoyer_resume()
                await self.send(text_data=json.dumps({
                    'type':    'sourate_complete',
                    'message': f'مبروك ! أتممت سورة {SOURATES_WARSH[self.sourate]["nom_ar"]} 🎉',
                }, ensure_ascii=False))

    async def _whisper_transcrire(self, audio_bytes: bytes) -> str:
        """Faster-Whisper ou Whisper standard"""
        def _run():
            # WAV conversion
            wav = self._to_wav(audio_bytes)
            with tempfile.NamedTemporaryFile(
                suffix='.wav', delete=False
            ) as f:
                f.write(wav)
                tmp = f.name

            try:
                # Essayer faster-whisper
                try:
                    from faster_whisper import WhisperModel
                    if not hasattr(self, '_fw_model'):
                        self._fw_model = WhisperModel(
                            'small', device='cpu', compute_type='int8'
                        )
                    segments, _ = self._fw_model.transcribe(
                        tmp,
                        language='ar',
                        initial_prompt='بسم الله الرحمن الرحيم',
                        beam_size=3,
                        vad_filter=True,
                    )
                    return ' '.join(s.text for s in segments).strip()
                except Exception:
                    pass

                # Fallback whisper standard
                try:
                    import whisper
                    if not hasattr(self, '_ws_model'):
                        self._ws_model = whisper.load_model('small')
                    result = self._ws_model.transcribe(
                        tmp,
                        language='ar',
                        initial_prompt='بسم الله الرحمن الرحيم',
                    )
                    return result.get('text', '').strip()
                except Exception:
                    pass

                return ''
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)

        return await asyncio.get_event_loop().run_in_executor(None, _run)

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

    async def _envoyer_resume(self):
        scores = self.stats['scores']
        moy    = round(sum(scores) / len(scores), 1) if scores else 0
        duree  = round((time.time() - self.stats['debut']) / 60, 1)

        await self.send(text_data=json.dumps({
            'type':           'resume_session',
            'total_ayat':     self.stats['total_ayat'],
            'score_moyen':    moy,
            'total_corrects': self.stats['total_corrects'],
            'total_erreurs':  self.stats['total_erreurs'],
            'duree_minutes':  duree,
            'niveau': (
                'حافظ ممتاز 🌟'   if moy >= 90 else
                'جيد جداً ✅'      if moy >= 75 else
                'جيد 👍'           if moy >= 60 else
                'يحتاج تدريب ⚠️'
            ),
        }, ensure_ascii=False))

    async def _check_rate_limit(self) -> bool:
        now = time.time()
        if now - self.msg_reset_at > 1.0:
            self.msg_count    = 0
            self.msg_reset_at = now
        self.msg_count += 1
        if self.msg_count > RATE_LIMIT_MSG:
            await self.send(text_data=json.dumps({
                'type':  'rate_limit',
                'error': 'طلبات كثيرة !'
            }, ensure_ascii=False))
            return False
        return True

    @database_sync_to_async
    def _sauvegarder(self, transcription: str, resultat: dict):
        try:
            from apps.memorisation.models import Recitation, Session
            session = Session.objects.get(id=self.session_id)
            Recitation.objects.create(
                session=session,
                eleve=self.user,
                transcription=transcription,
                score_ia=resultat['score'],
                mots_corrects=resultat['nb_corrects'],
                fluidite=resultat['score'],
            )
        except Exception as e:
            print(f"[DB] خطأ: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# 📿 TasbihConsumer
# ══════════════════════════════════════════════════════════════════════════════

DHIKR_TEXTS = {
    'SUBHANALLAH':    {'ar': 'سُبْحَانَ اللَّهِ',               'objectif': 33},
    'ALHAMDULILLAH':  {'ar': 'الْحَمْدُ لِلَّهِ',               'objectif': 33},
    'ALLAHUAKBAR':    {'ar': 'اللَّهُ أَكْبَرُ',                 'objectif': 34},
    'ASTAGHFIRULLAH': {'ar': 'أَسْتَغْفِرُ اللَّهَ',             'objectif': 100},
    'SALAWAT':        {'ar': 'اللَّهُمَّ صَلِّ عَلَى مُحَمَّدٍ', 'objectif': 100},
    'HAWQALA':        {'ar': 'لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ', 'objectif': 33},
    'TAHLIL':         {'ar': 'لَا إِلَهَ إِلَّا اللَّهُ',        'objectif': 100},
}

ANTI_SPAM_MS = 0.1


class TasbihConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user = self.scope.get('user')

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        self.dhikr         = 'SUBHANALLAH'
        self.compte        = 0
        self.objectif      = 33
        self.total_session = 0
        self.dernier_tap   = 0.0

        await self.accept()
        await self._charger_depuis_db()

        await self.send(text_data=json.dumps({
            'type':      'connected',
            'message':   'المسبحة جاهزة 📿',
            'dhikr':     self.dhikr,
            'texte_ar':  DHIKR_TEXTS[self.dhikr]['ar'],
            'compte':    self.compte,
            'objectif':  self.objectif,
            'restant':   max(0, self.objectif - self.compte),
            'user':      self.user.nom_complet,
            'dhikr_list': [
                {'key': k, 'ar': v['ar'], 'objectif': v['objectif']}
                for k, v in DHIKR_TEXTS.items()
            ],
        }, ensure_ascii=False))

    async def disconnect(self, close_code):
        await self._sauvegarder_db()

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or '{}')
            cmd  = data.get('type', '')

            if cmd == 'tap':
                await self._tap(int(data.get('count', 1)))
            elif cmd == 'set_dhikr':
                await self._set_dhikr(data.get('dhikr', 'SUBHANALLAH'))
            elif cmd == 'reset':
                await self._reset()
            elif cmd == 'get_stats':
                await self._envoyer_stats()
            elif cmd == 'ping':
                await self.send(text_data=json.dumps({'type': 'pong'}))

        except Exception as e:
            await self.send(text_data=json.dumps({
                'type':  'error',
                'error': str(e)
            }, ensure_ascii=False))

    async def _tap(self, count: int = 1):
        now = time.time()
        if now - self.dernier_tap < ANTI_SPAM_MS:
            return
        self.dernier_tap = now

        self.compte        = min(self.compte + count, self.objectif * 10)
        self.total_session += count
        complete            = self.compte >= self.objectif

        response = {
            'type':          'tap_ok',
            'compte':        self.compte,
            'objectif':      self.objectif,
            'restant':       max(0, self.objectif - self.compte),
            'pourcentage':   round(min(self.compte / self.objectif * 100, 100), 1),
            'complete':      complete,
            'total_session': self.total_session,
            'texte_ar':      DHIKR_TEXTS[self.dhikr]['ar'],
        }

        if complete:
            response['message']    = f'مبروك ! أتممت {self.objectif} {DHIKR_TEXTS[self.dhikr]["ar"]} 🌙'
            response['son']        = 'complete'
            response['vibration']  = True
            await self._sauvegarder_db()
            self.compte             = 0
            response['auto_reset']  = True
            response['compte']      = 0
            response['restant']     = self.objectif
            response['pourcentage'] = 0
        else:
            restant = self.objectif - self.compte
            if restant <= 5:
                response['message'] = f'بقي {restant} فقط ! 💪'

        await self.send(text_data=json.dumps(response, ensure_ascii=False))

    async def _set_dhikr(self, dhikr: str):
        if dhikr not in DHIKR_TEXTS:
            await self.send(text_data=json.dumps({
                'type':  'error',
                'error': f'ذكر غير معروف: {dhikr}',
            }, ensure_ascii=False))
            return

        await self._sauvegarder_db()
        self.dhikr    = dhikr
        self.objectif = DHIKR_TEXTS[dhikr]['objectif']
        self.compte   = await self._charger_compte_db(dhikr)

        await self.send(text_data=json.dumps({
            'type':        'dhikr_ok',
            'dhikr':       dhikr,
            'texte_ar':    DHIKR_TEXTS[dhikr]['ar'],
            'objectif':    self.objectif,
            'compte':      self.compte,
            'restant':     max(0, self.objectif - self.compte),
            'pourcentage': round(min(self.compte / self.objectif * 100, 100), 1),
        }, ensure_ascii=False))

    async def _reset(self):
        self.compte = 0
        await self._sauvegarder_db()
        await self.send(text_data=json.dumps({
            'type':        'reset_ok',
            'message':     'تم إعادة تعيين المسبحة ✅',
            'compte':      0,
            'objectif':    self.objectif,
            'restant':     self.objectif,
            'pourcentage': 0,
        }, ensure_ascii=False))

    async def _envoyer_stats(self):
        stats = await self._charger_stats_db()
        await self.send(text_data=json.dumps({
            'type':             'stats',
            'session_actuelle': self.total_session,
            'dhikr_actuel':     self.dhikr,
            'texte_ar':         DHIKR_TEXTS[self.dhikr]['ar'],
            'stats_globales':   stats,
        }, ensure_ascii=False))

    @database_sync_to_async
    def _charger_depuis_db(self):
        try:
            from apps.memorisation.models import Tasbih
            t = Tasbih.objects.filter(
                utilisateur=self.user,
                type_dhikr=self.dhikr
            ).first()
            if t:
                self.compte   = t.compte
                self.objectif = t.objectif
        except Exception:
            pass

    @database_sync_to_async
    def _charger_compte_db(self, dhikr: str) -> int:
        try:
            from apps.memorisation.models import Tasbih
            t = Tasbih.objects.filter(
                utilisateur=self.user,
                type_dhikr=dhikr
            ).first()
            return t.compte if t else 0
        except Exception:
            return 0

    @database_sync_to_async
    def _sauvegarder_db(self):
        try:
            from apps.memorisation.models import Tasbih
            Tasbih.objects.update_or_create(
                utilisateur=self.user,
                type_dhikr=self.dhikr,
                defaults={
                    'compte':   self.compte,
                    'objectif': self.objectif,
                }
            )
        except Exception as e:
            print(f"[Tasbih DB] خطأ: {e}")

    @database_sync_to_async
    def _charger_stats_db(self) -> dict:
        try:
            from apps.memorisation.models import Tasbih
            return {
                t.type_dhikr: {
                    'texte_ar':    DHIKR_TEXTS.get(t.type_dhikr, {}).get('ar', ''),
                    'compte':      t.compte,
                    'objectif':    t.objectif,
                    'pourcentage': round(
                        min(t.compte / t.objectif * 100, 100), 1
                    ) if t.objectif > 0 else 0,
                }
                for t in Tasbih.objects.filter(utilisateur=self.user)
            }
        except Exception:
            return {}