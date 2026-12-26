"""The program that speaks (Web VO2). ``speaker.py`` starts it; it is never imported by KYRON.

It reads one sentence in JSON on every line and answers with the length and the sound: 24,000 samples a second, 16 bits. The first
answer, of length 0, says that it is ready. eSpeak NG turns the words into sounds, and KittenTTS 0.8 speaks them on the processor.
"""

import ctypes
import json
import re
import struct
import sys
from pathlib import Path

VOICE = "expr-voice-3-m"  # Bruno, the Owner's choice (VO-9)
TAIL = 5000  # samples of silence at the end that the voice always adds
# the signs in the order in which the voice has learnt them (KittenTTS, Apache 2.0)
PAD = "$"
PUNCTUATION = ';:,.!?¡¿—…"«»"" '
LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
SOUNDS = "ɑɐɒæɓʙβɔɕçɗɖðʤəɘɚɛɜɝɞɟʄɡɠɢʛɦɧħɥʜɨɪʝɭɬɫɮʟɱɯɰŋɳɲɴøɵɸθœɶʘɹɺɾɻʀʁɽʂʃʈʧʉʊʋⱱʌɣɤʍχʎʏʑʐʒʔʡʕʢǀǁǂǃˈˌːˑʼʴʰʱʲʷˠˤ˞↓↑→↗↘'̩'ᵻ"


class Voice:
    """The loaded voice."""

    def __init__(self, parts: Path, model: Path) -> None:
        """Load everything; ``parts`` holds the packages and ``model`` the voice."""
        sys.path.insert(0, str(parts))
        import espeakng_loader
        import numpy
        import onnxruntime

        self._numpy = numpy
        self._numbers = {sign: number for number, sign in enumerate((PAD, *PUNCTUATION, *LETTERS, *SOUNDS))}
        self._espeak = ctypes.CDLL(espeakng_loader.get_library_path())
        self._espeak.espeak_TextToPhonemes.argtypes = (ctypes.POINTER(ctypes.c_char_p), ctypes.c_int, ctypes.c_int)
        self._espeak.espeak_TextToPhonemes.restype = ctypes.c_char_p
        data = Path(espeakng_loader.get_data_path())
        if self._espeak.espeak_Initialize(1, 0, str(data.parent).encode(), 0) <= 0 or self._espeak.espeak_SetVoiceByName(b"en-us"):
            raise RuntimeError("no pronunciation")
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 6
        onnxruntime.set_default_logger_severity(3)
        self._model = onnxruntime.InferenceSession(str(model / "kitten_tts_mini_v0_8.onnx"), options, providers=["CPUExecutionProvider"])
        self._style = numpy.load(model / "voices.npz")[VOICE]

    def speak(self, sentence: str) -> bytes:
        """Return the sound of ``sentence``."""
        signs = [self._numbers[sign] for sign in self._sounds(sentence) if sign in self._numbers]
        if not any(sign.isalnum() for sign in sentence) or not signs:
            return b""
        at, numpy = min(len(sentence), self._style.shape[0] - 1), self._numpy
        sound = self._model.run(None, {
            "input_ids": numpy.array([[0, *signs, 10, 0]], dtype=numpy.int64), "style": self._style[at:at + 1],
            "speed": numpy.array([1.0], dtype=numpy.float32)})[0].reshape(-1)[:-TAIL]
        return (numpy.clip(sound, -1, 1) * 32767).astype("<i2").tobytes()

    def _sounds(self, sentence: str) -> str:
        """Return the speech sounds; eSpeak leaves out punctuation, so it is kept here."""
        found = ""
        for piece in re.findall(r"[^,.!?;:]+|[,.!?;:]", sentence):
            if piece in ",.!?;:":
                found = found.rstrip() + piece + " "
                continue
            rest = ctypes.c_char_p(piece.encode("utf-8"))
            while rest.value:
                found += (self._espeak.espeak_TextToPhonemes(ctypes.byref(rest), 1, 2) or b"").decode("utf-8").replace("_", "").strip() + " "
        return " ".join(re.findall(r"\w+|[^\w\s]", found))


def main() -> None:
    """Speak until KYRON closes the line."""
    answers = sys.stdout.buffer
    voice = Voice(Path(sys.argv[1]), Path(sys.argv[2]))
    answers.write(struct.pack("<I", 0))
    answers.flush()
    for line in sys.stdin.buffer:
        try:
            sound = voice.speak(json.loads(line))
        except Exception:  # noqa: BLE001 - one odd sentence must not end the voice
            sound = b""
        answers.write(struct.pack("<I", len(sound)) + sound)
        answers.flush()


if __name__ == "__main__":
    main()
