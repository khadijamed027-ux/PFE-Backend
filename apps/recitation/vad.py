"""
Voice Activity Detection — كشف الصوت
يمنع إرسال الصمت إلى Whisper
"""
import numpy as np
from typing import Tuple


def bytes_to_float32(audio_bytes: bytes) -> np.ndarray:
    audio = np.frombuffer(audio_bytes, dtype=np.int16)
    return audio.astype(np.float32) / 32768.0


def calculer_energie(audio_bytes: bytes) -> float:
    if not audio_bytes or len(audio_bytes) < 2:
        return 0.0
    try:
        audio = bytes_to_float32(audio_bytes)
        return float(np.sqrt(np.mean(audio ** 2)))
    except Exception:
        return 0.0


def est_silence(audio_bytes: bytes, seuil: float = 0.01) -> bool:
    if len(audio_bytes) < 100:
        return True
    return calculer_energie(audio_bytes) < seuil


def filtrer_silence(
    audio_bytes: bytes,
    taille_fenetre: int = 1600,
    seuil: float = 0.01
) -> Tuple[bytes, bool]:
    if len(audio_bytes) < taille_fenetre:
        return audio_bytes, not est_silence(audio_bytes, seuil)

    fenetres_avec_voix = []
    contient_voix      = False

    for i in range(0, len(audio_bytes), taille_fenetre):
        fenetre = audio_bytes[i:i + taille_fenetre]
        if not est_silence(fenetre, seuil):
            fenetres_avec_voix.append(fenetre)
            contient_voix = True

    if contient_voix:
        return b''.join(fenetres_avec_voix), True
    return b'', False


class VADBuffer:
    """مخزن ذكي مع كشف الصوت"""

    def __init__(
        self,
        seuil_silence:  float = 0.01,
        silence_max_ms: int   = 500,
        min_audio_ms:   int   = 300,
        sample_rate:    int   = 16000,
    ):
        self.seuil_silence = seuil_silence
        self.silence_max   = int(silence_max_ms * sample_rate / 1000) * 2
        self.min_audio     = int(min_audio_ms * sample_rate / 1000) * 2
        self.sample_rate   = sample_rate
        self.buffer_voix   = b''
        self.silence_count = 0
        self.en_parole     = False

    def ajouter(self, chunk: bytes) -> Tuple[bytes, str]:
        audio_filtre, a_voix = filtrer_silence(
            chunk, seuil=self.seuil_silence
        )

        if a_voix:
            self.en_parole     = True
            self.silence_count = 0
            self.buffer_voix  += audio_filtre
            return None, 'parole'

        elif self.en_parole:
            self.silence_count += len(chunk)

            if self.silence_count >= self.silence_max:
                if len(self.buffer_voix) >= self.min_audio:
                    audio_final      = self.buffer_voix
                    self.buffer_voix = b''
                    self.en_parole   = False
                    self.silence_count = 0
                    return audio_final, 'prêt'
                else:
                    self.buffer_voix   = b''
                    self.en_parole     = False
                    self.silence_count = 0
            return None, 'parole'

        return None, 'silence'

    def forcer_traitement(self) -> bytes:
        if len(self.buffer_voix) >= self.min_audio:
            audio            = self.buffer_voix
            self.buffer_voix = b''
            self.en_parole   = False
            return audio
        return None

    def reset(self):
        self.buffer_voix   = b''
        self.silence_count = 0
        self.en_parole     = False