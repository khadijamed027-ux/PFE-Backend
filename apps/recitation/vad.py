"""
apps/recitation/vad.py
VAD intelligent — détecte voix/silence automatiquement
"""
import collections
import struct


class VADBuffer:
    """
    Détecte automatiquement début/fin de parole.
    Comme Tarteel — utilisateur parle, ça analyse !
    """

    def __init__(
        self,
        seuil_silence   = 0.008,
        silence_max_ms  = 600,
        min_audio_ms    = 300,
        sample_rate     = 16000,
    ):
        self.seuil_silence  = seuil_silence
        self.silence_max_ms = silence_max_ms
        self.min_audio_ms   = min_audio_ms
        self.sample_rate    = sample_rate

        # Buffer principal
        self.buffer          = b''
        self.silence_ms      = 0
        self.en_parole       = False
        self.buffer_parole   = b''

        # Taille frame 20ms
        self.frame_size = int(sample_rate * 0.02 * 2)

    def ajouter(self, audio: bytes):
        """
        Ajouter audio et retourner (audio_a_transcrire, etat)
        etat: 'parole', 'silence', 'pret'
        """
        self.buffer += audio

        audio_pret = None
        etat       = 'silence'

        while len(self.buffer) >= self.frame_size:
            frame = self.buffer[:self.frame_size]
            self.buffer = self.buffer[self.frame_size:]

            # Calculer énergie RMS
            rms = self._rms(frame)

            if rms > self.seuil_silence:
                # Voix détectée
                self.en_parole   = True
                self.silence_ms  = 0
                self.buffer_parole += frame
                etat = 'parole'
            else:
                # Silence
                if self.en_parole:
                    self.silence_ms += 20
                    self.buffer_parole += frame

                    # Silence trop long → fin de phrase
                    if self.silence_ms >= self.silence_max_ms:
                        duree_ms = len(self.buffer_parole) / 2 / self.sample_rate * 1000
                        if duree_ms >= self.min_audio_ms:
                            audio_pret         = self.buffer_parole
                            self.buffer_parole = b''
                            self.en_parole     = False
                            self.silence_ms    = 0
                            etat               = 'pret'
                        else:
                            self.buffer_parole = b''
                            self.en_parole     = False

        return audio_pret, etat

    def forcer_traitement(self):
        """Forcer traitement du buffer restant."""
        if self.buffer_parole:
            audio = self.buffer_parole
            self.buffer_parole = b''
            self.en_parole     = False
            return audio
        if self.buffer:
            audio       = self.buffer
            self.buffer = b''
            return audio
        return None

    def reset(self):
        self.buffer        = b''
        self.buffer_parole = b''
        self.en_parole     = False
        self.silence_ms    = 0

    @staticmethod
    def _rms(frame: bytes) -> float:
        """Calculer énergie RMS d'une frame PCM16."""
        if len(frame) < 2:
            return 0.0
        try:
            count  = len(frame) // 2
            shorts = struct.unpack(f'{count}h', frame[:count*2])
            rms    = (sum(s*s for s in shorts) / count) ** 0.5
            return rms / 32768.0
        except Exception:
            return 0.0